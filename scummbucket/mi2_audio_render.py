"""Render MI2 DOS audio with the optional headless ScummVM backend."""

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

from .asset_media import digest_file
from .archive_v4 import V4Archive
from .inspector import inspect_archive
from .music import inventory, resources


RATE = 48000


DRIVERS = {"adlib": (8, "ADL "), "mt32": (1024, "ROL "), "pcspk": (1, "SPK ")}
HARDWARE_NAMES = {
    "adlib": ("AdLib", "ADL "),
    "mt32": ("Roland MT-32", "ROL "),
    "pcspk": ("PC Speaker", "SPK "),
    "soundblaster": ("Sound Blaster", "SBL "),
}
MT32_ROMS = ("MT32_CONTROL.ROM", "MT32_PCM.ROM")


def render(game, renderer, output, *, seconds, sound=0, room=0, save=None,
           runtime_bin=None, hardware=None, rom_dir=None, trace_only=False, keep_raw=True, source_archive=None,
           allow_bounded_prefix=False):
    """Render one archive sound or the music state of a saved room."""
    if bool(sound) == bool(room) or (room and not save):
        raise ValueError("Select a sound ID or provide a room ID with a save")
    if trace_only and (not sound or save):
        raise ValueError("Trace-only mode requires a sound ID without a save")
    if not 0 <= sound <= 255 or not 0 <= room <= 255 or not 1 <= seconds <= 600:
        raise ValueError("IDs must be 1–255 and duration must be 1–600 seconds")
    game, renderer, output = (Path(path).resolve() for path in (game, renderer, output))
    if not game.is_dir() or not renderer.is_file():
        raise ValueError("Supply a loose game directory and the MI2 audio renderer executable")
    if save is not None:
        save = Path(save).resolve()
        if not save.is_file():
            raise ValueError(f"Save does not exist: {save}")
    v4 = V4Archive.open(game)
    target = "monkey" if v4 is not None else "monkey2"
    sounds = {}
    rendition_recovery = None
    if allow_bounded_prefix and (v4 is None or not sound or not hardware):
        raise ValueError("Bounded prefix recovery requires one explicit MI1 sound and hardware")
    if v4 is not None:
        sounds = {row["id"]: row for row in v4.entries if row["kind"] == "sound" and row["status"] == "located"}
        slots = sum(row["kind"] == "sound" for row in v4.entries)
        archive = {"sources": v4.sources}
        if source_archive is not None:
            original = V4Archive.open(source_archive)
            if original is None or original.raw != v4.raw:
                raise ValueError("Loose game files differ from the supplied MI1 source archive")
            archive["sources"] = original.sources
        if sound and sound not in sounds:
            raise ValueError(f"Sound {sound} is absent from the resolved v4 inventory")
        if sound and hardware:
            variants = v4.sound_renditions(sounds[sound], allow_bounded_prefix=allow_bounded_prefix)
            selected = next((row for row in variants if row["hardware"] == hardware), None)
            if selected is None:
                raise ValueError(f"Sound {sound} has no {hardware} rendition")
            rendition_recovery = selected.get("recovery")
    else:
        if source_archive is not None:
            raise ValueError("A separate source archive is supported for MI1 rendering")
        if not (game / "MONKEY2.000").is_file() or not (game / "MONKEY2.001").is_file():
            raise ValueError("Expected a supported loose DOS game archive")
        archive, data = inspect_archive(game)
        if data is None:
            raise ValueError(f"Game archive inspection failed: {archive['diagnostics']}")
        if sound and not any(number == sound and end is not None
                             for number, _, _, end, _ in resources(archive, "DSOU")):
            raise ValueError(f"Sound {sound} is absent from the game archive")
        slots = archive["index"]["DSOU"]["slots"]

    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    if runtime_bin:
        runtime_bin = Path(runtime_bin).resolve()
        if not runtime_bin.is_dir():
            raise ValueError(f"Runtime directory does not exist: {runtime_bin}")
        env["PATH"] = f"{runtime_bin}{os.pathsep}{env['PATH']}"
    driver = hardware or "adlib"
    driver_code, expected_tag = DRIVERS[driver]
    rom_hashes = {}
    if driver == "mt32":
        rom_dir = Path(rom_dir or game).resolve()
        if any(all((directory / name).is_file()
                   for name in ("CM32L_CONTROL.ROM", "CM32L_PCM.ROM"))
               for directory in {game, rom_dir}):
            raise ValueError("MT-32 rendering requires a search path without a CM-32L ROM pair")
        for filename in MT32_ROMS:
            path = rom_dir / filename
            if not path.is_file():
                raise ValueError(f"MT-32 synthesis requires {path}")
            rom_hashes[filename] = sha256(path.read_bytes()).hexdigest()

    output.mkdir(parents=True, exist_ok=False)
    saves = output / "saves"
    saves.mkdir()
    if save:
        shutil.copyfile(save, saves / f"{target}.s01")
    frames = round(seconds * RATE)
    job = (struct.pack("<HHHHI", room, sound, slots, driver_code, frames) if hardware or trace_only else
           struct.pack("<HHHI", room, sound, slots, frames))
    if trace_only:
        job += struct.pack("<H", 1)
    (output / ("mi1-audio.render" if v4 is not None else "mi2-audio.render")).write_bytes(job)
    config = output / "scummvm.ini"
    config.write_text(
        f"[scummvm]\nautosave_period=0\nsavepath={saves}\n"
        f"output_channels=2\nmusic_volume=255\nsfx_volume={255 if v4 is not None else 0}\n"
        f"[{target}]\ngameid={target}\nengineid=scumm\nplatform=pc\nlanguage=en\n"
        f"path={game}\nopl_driver=db\n"
        + (f"native_mt32=true\nextrapath={rom_dir}\n" if driver == "mt32" else ""),
        encoding="utf-8",
    )
    command = [
        str(renderer), f"--config={config}", f"--logfile={output / 'runtime.log'}",
        "--gfx-mode=surfacesdl", "--no-fullscreen", "--scaler=normal", "--scale-factor=1",
        "--no-aspect-ratio", "--no-filtering", "--stretch-mode=center",
        f"--music-driver={driver}", "--output-rate=48000",
    ]
    if save:
        command.append("--save-slot=1")
    command.append(target)
    log = output / "console.log"
    try:
        with log.open("xb") as stream:
            subprocess.run(command, cwd=output, env=env, stdout=stream,
                           stderr=subprocess.STDOUT, timeout=max(30, seconds), check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"ScummVM did not complete the render. Inspect {log}: {exc}") from exc

    trace = log.read_text(encoding="utf-8", errors="replace")
    if re.search(rf"MI2A start_failed sound={sound} stage=", trace):
        stages = re.findall(rf"MI2A start_(?:rejected|failed) sound={sound} stage=([a-z_]+)\b", trace)
        raise ValueError(f"Sound {sound} failed to start ({', '.join(stages)}). Inspect {log}")
    started = re.search(r"MI2A start room=(\d+) requested_sound=(\d+)", trace)
    finished = re.search(r"MI2A complete frames=(\d+)", trace)
    if not started or not finished or int(finished[1]) != frames:
        raise ValueError(f"Renderer did not report the requested capture. Inspect {log}")
    actual_room, actual_sound = map(int, started.groups())
    if (room and actual_room != room) or actual_sound != sound:
        raise ValueError("Backend rendered a different job")
    rendition = re.search(r"MI2A rendition sound=(\d+) tag=([0-9a-fA-F]{8})", trace)
    observed_tag = bytes.fromhex(rendition[2]).decode("ascii", errors="replace") if rendition else None
    if (hardware or trace_only) and sound and (
            not rendition or int(rendition[1]) != sound or observed_tag != expected_tag):
        raise ValueError(f"Expected native {expected_tag.strip()} rendition for sound {sound}, "
                         f"observed {observed_tag!r}. Inspect {log}")
    if trace_only:
        from .audio_runtime_audit import observed_boundaries

        signal = re.findall(r"MI2A signal_end frame_exclusive=(\d+) block_frames=(\d+)\b", trace)
        if len(signal) != 1 or (output / "audio.s16le").exists():
            raise ValueError("Renderer did not provide exclusive trace-only telemetry")
        signal_end, block = map(int, signal[0])
        if not 0 < signal_end <= frames or block != 128:
            raise ValueError("Trace-only signal bounds or mixer block size are invalid")
        boundaries = observed_boundaries(trace, sound, frames)
        stop = boundaries["observed_stop"]
        result = {"mode": "trace-only", "sound": sound, "hardware": driver,
                  "rendition_tag": observed_tag, "sample_rate": RATE, "capture_frames": frames,
                  "mixer_block_frames": block, "last_nonzero_pcm_frame": signal_end - 1,
                  "trailing_zero_pcm_frames": frames - signal_end,
                  "signal_span_frames_from_stop_block": max(0, signal_end - stop["frame"]) if stop else None,
                  "archive_sources": archive["sources"], "renderer_sha256": sha256(renderer.read_bytes()).hexdigest(),
                  **boundaries}
        if rendition_recovery is not None:
            result["rendition_recovery"] = rendition_recovery
        (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return result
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
        "hardware": driver, "rendition_tag": observed_tag, "rom_sha256": rom_hashes,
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
    if rendition_recovery is not None:
        result["rendition_recovery"] = rendition_recovery
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if not keep_raw:
        (output / "audio.s16le").unlink()
    return result


def audition_wav(path):
    """Describe the actual playable file and its format, independent of capture mode."""
    with wave.open(str(path), "rb") as wav:
        return {"sha256": digest_file(path), "frames": wav.getnframes(),
                "sample_rate": wav.getframerate(), "channels": wav.getnchannels(),
                "sample_width_bytes": wav.getsampwidth()}


def render_hardware(game, renderer, output, *, sound, seconds, runtime_bin=None, rom_dir=None):
    """Extract one sound and render every supported hardware tag it contains."""
    if not 1 <= sound <= 255 or not 1 <= seconds <= 600:
        raise ValueError("Sound ID must be 1-255 and duration must be 1-600 seconds")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    v4 = V4Archive.open(Path(game))
    if v4 is None:
        extracted = inventory(game, output / "resources", {sound})
        cue = next((row for row in extracted["sounds"] if row["id"] == sound), None)
    else:
        entry = next((row for row in v4.entries if row["kind"] == "sound"
                      and row["id"] == sound and row["status"] == "located"), None)
        cue = ({"room": entry.get("location"),
                "renditions": v4.sound_renditions(entry, allow_bounded_prefix=True)}
               if entry else None)
    if not cue or not cue.get("renditions"):
        raise ValueError(f"Sound {sound} has no extractable renditions")
    tags = {row["tag"]: row for row in cue["renditions"]}
    results = {}
    for driver, (_, tag) in DRIVERS.items():
        if tag not in tags:
            results[driver] = {"status": "absent_from_resource", "tag": tag}
            continue
        try:
            report = render(game, renderer, output / driver, sound=sound, seconds=seconds,
                            runtime_bin=runtime_bin, hardware=driver, rom_dir=rom_dir,
                            allow_bounded_prefix=bool(tags[tag].get("recovery")))
        except (ValueError, OSError, wave.Error) as exc:
            results[driver] = {"status": "failed", "tag": tag, "error": str(exc)}
        else:
            results[driver] = {"status": "rendered", "tag": tag,
                               "wav": f"{driver}/{report['wav']}",
                               "pcm_sha256": report["pcm_sha256"]}
    if tags.get("SBL ", {}).get("status") == "pcm_parsed":
        index = next(i for i, row in enumerate(cue["renditions"]) if row["tag"] == "SBL ")
        results["soundblaster"] = {"status": "decoded_native_audio", "tag": "SBL ",
                                   "wav": f"resources/{sound:03}_{index:02}.wav"}
    elif "SBL " in tags:
        results["soundblaster"] = {"status": tags["SBL "]["status"], "tag": "SBL "}
    else:
        results["soundblaster"] = {"status": "absent_from_resource", "tag": "SBL "}
    for variant in results.values():
        tag = variant["tag"]
        if tag in tags:
            variant["native_rendition_sha256"] = tags[tag]["sha256"]
        if "wav" in variant:
            variant["audition"] = audition_wav(output / variant["wav"])
    known_tags = {row["tag"] for row in results.values()}
    result = {"schema": "scummbucket-hardware-audition/1",
              "sound": sound, "archive_storage_room": cue["room"], "variants": results,
              "unhandled_tags": sorted(tags.keys() - known_tags)}
    (output / "hardware.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if any(row["status"] in ("failed", "unsupported_native_audio") for row in results.values()):
        raise ValueError(f"One or more hardware variants failed. See {output / 'hardware.json'}")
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
    parser.add_argument("--hardware", choices=DRIVERS)
    parser.add_argument("--rom-dir", type=Path)
    parser.add_argument("--all-hardware", action="store_true")
    parser.add_argument("--trace-only", action="store_true", help="Record timing and signal bounds without audio files")
    parser.add_argument("--source-archive", type=Path, help="Original MI1 archive for portable capture provenance")
    parser.add_argument("--allow-bounded-prefix", action="store_true",
                        help="Explicit MI1 recovery of complete leading hardware chunks in a malformed SO wrapper")
    args = parser.parse_args()
    try:
        params = vars(args)
        if params.pop("all_hardware"):
            if not args.sound or args.save or args.hardware or args.trace_only:
                raise ValueError("--all-hardware requires --sound without --save, --hardware or --trace-only")
            params.pop("room")
            params.pop("save")
            params.pop("hardware")
            params.pop("trace_only")
            if params.pop("allow_bounded_prefix"):
                raise ValueError("Bounded prefix recovery requires one explicit MI1 hardware rendition")
            if params.pop("source_archive") is not None:
                raise ValueError("Select one MI1 hardware rendition per capture")
            result = render_hardware(**params)
        else:
            result = render(**params)
    except (OSError, ValueError, wave.Error) as exc:
        parser.exit(1, f"MI2 audio render failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
