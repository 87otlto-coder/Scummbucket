"""Render MI2 DOS AdLib audio with the optional headless ScummVM backend."""

import argparse
from array import array
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import wave

from .inspector import inspect_archive
from .music import resources


RATE = 48000


def render(game, renderer, output, *, seconds, sound=0, room=0, save=None, runtime_bin=None):
    """Render one archive sound or the music state of a saved room."""
    if bool(sound) == bool(room) or (room and not save):
        raise ValueError("Select a sound ID or provide a room ID with a save")
    if not 0 <= sound <= 255 or not 0 <= room <= 255 or not 1 <= seconds <= 600:
        raise ValueError("IDs must be 1–255 and duration must be 1–600 seconds")
    game, renderer, output = (Path(path).resolve() for path in (game, renderer, output))
    if not game.is_dir() or not renderer.is_file():
        raise ValueError("Supply a loose game directory and the MI2 audio renderer executable")
    if save is not None:
        save = Path(save).resolve()
        if not save.is_file():
            raise ValueError(f"Save does not exist: {save}")
    if not (game / "MONKEY2.000").is_file() or not (game / "MONKEY2.001").is_file():
        raise ValueError("Expected the MI2 DOS VGA MONKEY2 archive pair")
    archive, data = inspect_archive(game)
    if data is None:
        raise ValueError(f"Game archive inspection failed: {archive['diagnostics']}")
    if sound and not any(number == sound and end is not None
                         for number, _, _, end, _ in resources(archive, "DSOU")):
        raise ValueError(f"Sound {sound} is absent from the game archive")

    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    if runtime_bin:
        runtime_bin = Path(runtime_bin).resolve()
        if not runtime_bin.is_dir():
            raise ValueError(f"Runtime directory does not exist: {runtime_bin}")
        env["PATH"] = f"{runtime_bin}{os.pathsep}{env['PATH']}"
    output.mkdir(parents=True, exist_ok=False)
    saves = output / "saves"
    saves.mkdir()
    if save:
        shutil.copyfile(save, saves / "monkey2.s01")
    frames = round(seconds * RATE)
    (output / "mi2-audio.render").write_bytes(struct.pack("<HHHI", room, sound, archive["index"]["DSOU"]["slots"], frames))
    config = output / "scummvm.ini"
    config.write_text(
        f"[scummvm]\nautosave_period=0\nsavepath={saves}\n"
        "output_channels=2\nmusic_volume=255\nsfx_volume=0\n"
        "[monkey2]\ngameid=monkey2\nengineid=scumm\nplatform=pc\nlanguage=en\n"
        f"path={game}\nopl_driver=db\n", encoding="utf-8",
    )
    command = [
        str(renderer), f"--config={config}", f"--logfile={output / 'runtime.log'}",
        "--gfx-mode=surfacesdl", "--no-fullscreen", "--scaler=normal", "--scale-factor=1",
        "--no-aspect-ratio", "--no-filtering", "--stretch-mode=center",
        "--music-driver=adlib", "--output-rate=48000",
    ]
    if save:
        command.append("--save-slot=1")
    command.append("monkey2")
    log = output / "console.log"
    try:
        with log.open("xb") as stream:
            subprocess.run(command, cwd=output, env=env, stdout=stream,
                           stderr=subprocess.STDOUT, timeout=max(30, seconds), check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"ScummVM did not complete the render. Inspect {log}: {exc}") from exc

    trace = log.read_text(encoding="utf-8", errors="replace")
    started = re.search(r"MI2A start room=(\d+) requested_sound=(\d+)", trace)
    finished = re.search(r"MI2A complete frames=(\d+)", trace)
    if not started or not finished or int(finished[1]) != frames:
        raise ValueError(f"Renderer did not report the requested capture. Inspect {log}")
    actual_room, actual_sound = map(int, started.groups())
    if (room and actual_room != room) or actual_sound != sound:
        raise ValueError("Backend rendered a different job")
    pcm = (output / "audio.s16le").read_bytes()
    if len(pcm) != frames * 4:
        raise ValueError("Mixer output length differs from the completion trace")
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    peak = max(map(abs, samples))
    if not peak:
        raise ValueError("The selected sound or saved room music state rendered silence")
    filename = f"sound-{sound:03}.wav" if sound else f"room-{room:03}.wav"
    with wave.open(str(output / filename), "wb") as wav:
        wav.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)
    with wave.open(str(output / filename), "rb") as wav:
        if wav.readframes(frames) != pcm:
            raise ValueError("WAV round-trip failed")

    result = {
        "wav": filename, "mode": "sound" if sound else "saved-room",
        "engine_room": actual_room, "requested_sound": sound or None,
        "running_sound_ids_at_start": [int(i) for i in re.findall(r"MI2A active sound=(\d+)", trace)],
        "frames": frames, "sample_rate": RATE, "channels": 2, "sample_width_bytes": 2,
        "peak": peak, "clipped_samples": sum(value in (-32768, 32767) for value in samples),
        "pcm_sha256": sha256(pcm).hexdigest(),
        "archive_sources": archive["sources"],
        "save_sha256": sha256(save.read_bytes()).hexdigest() if save else None,
        "renderer_sha256": sha256(renderer.read_bytes()).hexdigest(),
        "jump_events": [line for line in trace.splitlines() if "MI2A jump" in line],
    }
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("renderer", type=Path)
    parser.add_argument("output", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--sound", type=int, default=0)
    mode.add_argument("--room", type=int, default=0)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--runtime-bin", type=Path)
    args = parser.parse_args()
    try:
        result = render(**vars(args))
    except (OSError, ValueError, wave.Error) as exc:
        parser.exit(1, f"MI2 audio render failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
