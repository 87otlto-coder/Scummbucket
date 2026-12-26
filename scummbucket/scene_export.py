"""Write a compiled scene as PNG frames, GIF, sprite sheet, MP4 or compiled ZIP, each with provenance.

The scene and ``ExportOptions`` come from the Create Export tab. Every export writes new files only
(never replaces an existing one) and records ``scene-provenance.json``: inside the PNG folder, inside
the ZIP, and next to a single-file export as ``<file name>.scene-provenance.json`` (``clip.gif`` and ``clip.mp4``
each have their own).

MP4 is encoded by an external ffmpeg chosen by the user (preference ``ffmpeg_path``, else ``ffmpeg``
on PATH). No encoder code lives in this project.
"""

from fractions import Fraction
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from . import __version__
from .export_transform import TransformedScene, prepared, transform
from .extraction import _write_new_verified

FFMPEG_KEY = "ffmpeg_path"
FFMPEG_DOWNLOAD = "https://ffmpeg.org/download.html"
SHEET_LAYOUTS = ("grid", "row", "column")
MAX_SHEET_SIDE = 16384


def provenance(scene, options, kind, **extra):
    data = {"export": kind, "tool": f"ScummBucket {__version__}", "options": options.describe(),
            "source": scene.source, "tracks": scene.track_provenance,
            "evidence_note": "Scene layers, timing and placement made in Create are AUTHORED; the "
                             "pictures come from the game data named in the track provenance."}
    data.update(extra)
    return data


def json_bytes(data):
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False, default=str) + "\n").encode("utf-8")


def sidecar(output):
    output = Path(output)
    return output.with_name(output.name + ".scene-provenance.json")


def require_new(*paths):
    """Refuse before anything is written when a file of this export is already there."""
    for path in paths:
        if Path(path).exists():
            raise FileExistsError(f"{path} already exists; choose a new name")


def write_sidecar(output, data):
    path = sidecar(output)
    _write_new_verified(path, json_bytes(data))
    return path


def export_png(scene, output, options):
    scene, times, size = prepared(scene, options, "png")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    for index, time in enumerate(times):
        transform(scene.frame_at(time), options.crop, options.upscale).save(output / f"frame-{index:06}.png")
    _write_new_verified(output / "scene-provenance.json",
                        json_bytes(provenance(scene, options, "png-sequence", frames=len(times), size=list(size))))
    return {"output": str(output), "frames": len(times), "size": size}


def export_gif(scene, output, options, *, loop=False):
    from .scene_gif import export_scene_gif

    require_new(output, sidecar(output))
    scene, times, size = prepared(scene, options, "gif")
    result = export_scene_gif(TransformedScene(scene, options.crop, options.upscale), output, options.fps, loop=loop)
    note = ("GIF has one-bit transparency: each pixel is fully shown or fully clear."
            if options.transparent else None)
    result["provenance"] = str(write_sidecar(output, provenance(scene, options, "gif", gif=result,
                                                                 transparency_note=note)))
    return result


def sheet_layout(count, frame_size, layout="grid", columns=8, padding=0):
    """``(columns, rows, sheet size, [(x, y)])`` for ``count`` frames of ``frame_size``."""
    if layout not in SHEET_LAYOUTS:
        raise ValueError(f"Layout must be one of {', '.join(SHEET_LAYOUTS)}")
    if padding < 0 or padding > 64:
        raise ValueError("Padding must be 0 to 64 pixels")
    if layout == "row":
        columns = count
    elif layout == "column":
        columns = 1
    elif not 1 <= columns <= 1024:
        raise ValueError("Columns must be 1 to 1024")
    columns = max(1, min(columns, count))
    rows = -(-count // columns)
    width, height = frame_size
    sheet = (padding + columns * (width + padding), padding + rows * (height + padding))
    if max(sheet) > MAX_SHEET_SIDE:
        raise ValueError(f"The sheet would be {sheet[0]}x{sheet[1]} pixels; the largest side allowed is "
                         f"{MAX_SHEET_SIDE}. Use more columns, a larger frame step or a smaller upscale.")
    places = [(padding + (n % columns) * (width + padding), padding + (n // columns) * (height + padding))
              for n in range(count)]
    return columns, rows, sheet, places


def export_sprite_sheet(scene, output, options, *, layout="grid", columns=8, padding=0, frame_step=1):
    """One PNG plus ``<name>.json`` with each frame's rectangle and duration."""
    from PIL import Image

    if type(frame_step) is not int or frame_step < 1:
        raise ValueError("Frame step must be a whole number of 1 or more")
    require_new(output, Path(output).with_suffix(".json"), sidecar(output))
    scene, times, size = prepared(scene, options, "sheet")
    picked = times[::frame_step]
    columns, rows, sheet_size, places = sheet_layout(len(picked), size, layout, columns, padding)
    sheet = Image.new("RGBA", sheet_size, (0, 0, 0, 0))
    ends = [*picked[1:], scene.duration_ms]
    frames = []
    for index, (time, end, (x, y)) in enumerate(zip(picked, ends, places)):
        sheet.paste(transform(scene.frame_at(time), options.crop, options.upscale), (x, y))
        frames.append({"index": index, "time_ms": round(time), "duration_ms": round(end) - round(time),
                       "x": x, "y": y, "w": size[0], "h": size[1]})
    output = Path(output)
    buffer = BytesIO()
    sheet.save(buffer, "PNG")
    description = {"image": output.name, "size": list(sheet_size), "frame_size": list(size),
                   "layout": layout, "columns": columns, "rows": rows, "padding": padding,
                   "frame_step": frame_step, "fps": str(options.fps), "frames": frames,
                   "transparent_background": options.transparent}
    _write_new_verified(output, buffer.getvalue())
    data_path = output.with_suffix(".json")
    _write_new_verified(data_path, json_bytes(description))
    write_sidecar(output, provenance(scene, options, "sprite-sheet", sheet=description))
    return {"output": str(output), "data": str(data_path), "frames": len(frames), "size": sheet_size}


def find_ffmpeg(preferences=None):
    """The ffmpeg executable: the saved preference, else ``ffmpeg`` on PATH, else ``None``."""
    data = getattr(preferences, "data", preferences) or {}
    saved = data.get(FFMPEG_KEY)
    if saved and Path(saved).is_file():
        return Path(saved)
    found = shutil.which("ffmpeg")
    return Path(found) if found else None


def missing_ffmpeg_message(what="MP4 export"):
    return (f"{what} needs ffmpeg, an external program that is not part of ScummBucket. Download it from "
            f"{FFMPEG_DOWNLOAD}, then choose ffmpeg.exe with Export › Choose ffmpeg…")


def even_size(size):
    return size[0] + size[0] % 2, size[1] + size[1] % 2


def mp4_audio_plan(track_count, include_tracks, silent_when_none):
    """``"mix"``, ``"silent"`` or ``None``: the silent track applies only to a scene without audio tracks."""
    if track_count:
        return "mix" if include_tracks else None
    return "silent" if silent_when_none else None


def mp4_command(ffmpeg, size, fps, output, *, audio=None, silent_audio=False, duration_ms=None):
    fps = Fraction(fps)
    command = [str(ffmpeg), "-hide_banner", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
               "-framerate", f"{fps.numerator}/{fps.denominator}", "-i", "pipe:0"]
    if audio is not None:
        command += ["-i", str(audio)]
    elif silent_audio:
        command += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    command += ["-map", "0:v"]
    if audio is not None or silent_audio:
        command += ["-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
        # The mix's WAV cue points become MP4 chapters (named cues with their evidence status).
        command += ["-map_chapters", "1" if audio is not None else "-1"]
        if duration_ms is not None:
            command += ["-t", f"{duration_ms / 1000:.3f}"]
    command += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "12",
                "-movflags", "+faststart", "-f", "mp4", str(output)]
    return command


def export_mp4(scene, output, options, ffmpeg, *, audio=None, silent_audio=False, run=subprocess.Popen):
    """H.264 + yuv420p through an external ffmpeg. Odd sizes are padded with black to even sizes.

    ``audio`` is a WAV path to mux; ``silent_audio`` adds a silent track only when there is no audio."""
    from PIL import Image

    if ffmpeg is None or not Path(ffmpeg).is_file():
        raise ValueError(missing_ffmpeg_message())
    if audio is not None and silent_audio:
        silent_audio = False
    scene, times, size = prepared(scene, options, "mp4")
    output = Path(output)
    require_new(output, sidecar(output))
    padded = even_size(size)
    partial = output.with_name(output.stem + ".partial.mp4")
    partial.unlink(missing_ok=True)
    command = mp4_command(ffmpeg, padded, options.fps, partial, audio=audio, silent_audio=silent_audio,
                          duration_ms=scene.duration_ms)
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        process = run(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                      creationflags=flags)
    except OSError as exc:
        raise ValueError(f"Cannot start ffmpeg ({ffmpeg}): {exc}") from exc
    try:
        for time in times:
            frame = transform(scene.frame_at(time), options.crop, options.upscale)
            canvas = Image.new("RGB", padded, (0, 0, 0))
            canvas.paste(frame.convert("RGB"), (0, 0), frame.getchannel("A") if frame.mode == "RGBA" else None)
            process.stdin.write(canvas.tobytes())
        process.stdin.close()
        error = process.stderr.read().decode("utf-8", "replace")
        code = process.wait()
        process.stderr.close()
    except (BrokenPipeError, OSError) as exc:
        process.kill()
        error = process.stderr.read().decode("utf-8", "replace") if process.stderr else ""
        partial.unlink(missing_ok=True)
        raise ValueError(f"ffmpeg stopped while encoding: {(error.strip().splitlines() or [str(exc)])[-1]}") from exc
    if code != 0 or not partial.is_file() or partial.stat().st_size == 0:
        partial.unlink(missing_ok=True)
        detail = error.strip().splitlines()
        raise ValueError("ffmpeg could not encode the MP4" + (f": {detail[-1]}" if detail else "."))
    try:
        if os.name == "nt":
            partial.rename(output)
        else:
            os.link(partial, output)
    finally:
        partial.unlink(missing_ok=True)
    extra = {"frames": len(times), "size": list(size), "encoded_size": list(padded),
             "padding_note": "Padded with black on the right/bottom to even dimensions" if padded != size else None,
             "codec": "H.264 (libx264), yuv420p", "encoder": str(ffmpeg),
             "audio": str(audio) if audio else ("silent track" if silent_audio else None)}
    write_sidecar(output, provenance(scene, options, "mp4", **extra))
    return {"output": str(output), **extra}


def export_zip(scene, output, options):
    """Compiled scene ZIP (format version 5) of the chosen window, solo and background options.

    Crop and upscale do not apply: the ZIP is a playable scene, not pictures."""
    from .workbench_scene_package import export_compiled_scene

    scene = _zip_scene(scene, options)
    data = provenance(scene, options, "compiled-scene-zip",
                      note="Crop, upscale and frame rate do not apply to a compiled scene ZIP")
    return export_compiled_scene(scene, output, data)


def _zip_scene(scene, options):
    from .export_transform import solo, transparent, window

    end = scene.duration_ms if options.end_ms is None else options.end_ms
    if options.solo is not None:
        scene = solo(scene, options.solo)
    if options.transparent:
        scene = transparent(scene)
    if not 0 <= options.start_ms < end <= scene.duration_ms:
        raise ValueError(f"Start and end must satisfy 0 <= start < end <= {scene.duration_ms} ms (the scene length)")
    return window(scene, options.start_ms, end)
