"""Animated GIF previews of compiled scenes."""

from fractions import Fraction
from io import BytesIO
from math import ceil
from pathlib import Path

from .extraction import _write_new_verified
from .palette_gif import MAX_GIF_EXPANDED_PIXELS


def export_scene_gif(scene, output, fps, *, loop=False, start_ms=0, end_ms=None):
    from PIL import Image

    fps = Fraction(fps)
    if not 0 < fps <= 60:
        raise ValueError("GIF FPS must be greater than zero and at most 60")
    end_ms = scene.duration_ms if end_ms is None else end_ms
    if not 0 <= start_ms < end_ms <= scene.duration_ms:
        raise ValueError("GIF interval must lie within the scene")
    duration_ms = end_ms - start_ms
    if duration_ms > 600_000:
        raise ValueError("GIF previews are limited to 600 seconds")
    count = ceil(duration_ms * fps / 1000)
    if scene.size[0] * scene.size[1] * count > MAX_GIF_EXPANDED_PIXELS:
        raise ValueError("GIF preview exceeds the pixel budget; choose a lower frame rate")
    step = 1000 / fps

    def boundary(time):
        return int(time / 10 + Fraction(1, 2)) * 10

    frames, durations = [], []
    for index in range(count):
        time = index * step
        duration = boundary(min((index + 1) * step, duration_ms)) - boundary(time)
        if duration:
            frames.append(scene.frame_at(start_ms + time))
            durations.append(duration)
    if not frames:
        raise ValueError("Scene duration is too short for GIF timing")

    buffer = BytesIO()
    options = {"loop": 0} if loop else {}
    if any(frame.getchannel("A").getextrema()[0] < 128 for frame in frames):
        # GIF has one transparent index per frame. Restore the canvas between
        # frames so pixels from a departing sprite cannot fill an alpha hole.
        for index, frame in enumerate(frames):
            indexed = frame.convert("RGB").quantize(colors=255)
            holes = frame.getchannel("A").point([255] * 128 + [0] * 128)
            indexed.paste(255, mask=holes)
            indexed.info["transparency"] = 255
            frames[index] = indexed
        options.update(transparency=255, background=255, disposal=2, optimize=False)
    else:
        frames = [frame.convert("RGB") for frame in frames]
        options["disposal"] = 1
    frames[0].save(buffer, "GIF", save_all=True, append_images=frames[1:],
                   duration=durations, **options)
    output = Path(output)
    _write_new_verified(output, buffer.getvalue())
    return {"output": str(output), "sampled_frames": len(frames),
            "duration_ms": sum(durations), "loop": loop}
