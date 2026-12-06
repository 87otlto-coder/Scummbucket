"""Orchestrate the optional, validated MI2 DOS Woodtick music renderer."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from .woodtick_export import THEMES, checksum, export

ARCHIVES = {
    "MONKEY2.000": "cde7aa8980317e3a750fbb3b49884cdddaf1ff3d4231a0c840b22cceed9033f1",
    "MONKEY2.001": "ad045372e0d49626503bb50fca29a687ec8e01ef75d9b8bca702a366d143819e",
}
SAVE_HASH = "39035338ed89bdfe754f31e390f247c83095f1938aeae6877c0373ad7f72aa0d"


def render_run(work, diagnostics, name, flag, game, renderer, save, env):
    run = work / name
    saves = run / "saves"
    saves.mkdir(parents=True)
    shutil.copyfile(save, saves / "monkey2.s01")
    (run / "woodtick-render.enabled").touch()
    if flag:
        (run / flag).touch()
    config = run / "scummvm.ini"
    config.write_text(
        f"[scummvm]\nautosave_period=0\nsavepath={saves}\n"
        "output_channels=2\nmusic_volume=255\nsfx_volume=0\n"
        f"[monkey2]\ngameid=monkey2\nengineid=scumm\nplatform=pc\n"
        f"language=en\npath={game}\nopl_driver=db\n",
        encoding="utf-8",
    )
    command = [
        str(renderer), f"--config={config}", f"--logfile={run / 'runtime.log'}",
        "--save-slot=1", "--gfx-mode=surfacesdl", "--no-fullscreen",
        "--scaler=normal", "--scale-factor=1", "--no-aspect-ratio",
        "--no-filtering", "--stretch-mode=center", "--music-driver=adlib",
        "--output-rate=48000", "--debuglevel=1", "--debugflags=imuse", "monkey2",
    ]
    console = diagnostics / f"{name}.log"
    try:
        with console.open("xb") as log:
            subprocess.run(command, cwd=run, env=env, stdout=log, stderr=subprocess.STDOUT,
                           timeout=90, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    except (subprocess.SubprocessError, OSError) as exc:
        raise ValueError(f"ScummVM run {name} failed ({exc}). See {console}") from exc
    shutil.copyfile(console, run / "console.log")


def render_woodtick(game, output, *, renderer, save, runtime_bin=None):
    """Render the validated DOS VGA preset with a user-supplied ScummVM backend."""
    if os.name != "nt":
        raise ValueError("The Woodtick backend currently requires Windows")
    game, output, renderer, save = (Path(path).resolve() for path in (game, output, renderer, save))
    if output.exists():
        raise FileExistsError(f"Output directory already exists: {output}")
    source_hashes = {name: checksum(game / name) for name in ARCHIVES}
    if source_hashes != ARCHIVES:
        raise ValueError("The Woodtick preset requires the verified MI2 DOS VGA archive pair")
    save_hash = checksum(save)
    if save_hash != SAVE_HASH:
        raise ValueError("The Woodtick preset requires the verified room-7 fixture save")
    renderer_hash = checksum(renderer)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    if runtime_bin is not None:
        runtime_bin = Path(runtime_bin).resolve()
        if not runtime_bin.is_dir():
            raise ValueError(f"Runtime directory does not exist: {runtime_bin}")
        env["PATH"] = str(runtime_bin) + os.pathsep + env["PATH"]

    output.mkdir(parents=True, exist_ok=False)
    diagnostics = output / "diagnostics"
    diagnostics.mkdir()
    variations = [("final-0", None), ("master-check", None)]
    variations.extend((f"final-{number}", f"woodtick-bridge-{number}.enabled") for number in range(1, 10))
    variations.extend((f"theme-{sound}", f"woodtick-theme-{sound}.enabled") for sound in THEMES)
    try:
        with TemporaryDirectory(prefix="woodtick-", dir=output) as temporary:
            work = Path(temporary)
            with ThreadPoolExecutor(max_workers=4) as pool:
                futures = [pool.submit(render_run, work, diagnostics, name, flag,
                                       game, renderer, save, env) for name, flag in variations]
                for future in futures:
                    future.result()
            deliverables = work / "deliverables"
            deliverables.mkdir()
            report = export(work, deliverables, source_hashes, save_hash, renderer_hash)
            for path in deliverables.iterdir():
                path.rename(output / path.name)
    except (OSError, ValueError) as exc:
        (output / "failure.json").write_text(
            json.dumps({"status": "failed", "message": str(exc)}, indent=2), encoding="utf-8")
        raise
    return report
