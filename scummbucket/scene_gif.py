"""Animated GIF previews of compiled scenes."""

from fractions import Fraction
from io import BytesIO
from math import ceil
from pathlib import Path

from .extraction import _write_new_verified
from .palette_gif import MAX_GIF_EXPANDED_PIXELS


def export_scene_gif(scene, output, fps, *, loop=False):
    from PIL import Image

    fps = Fraction(fps)
    if not 0 < fps <= 60:
        raise ValueError("GIF FPS must be greater than zero and at most 60")
    if scene.duration_ms > 600_000:
        raise ValueError("GIF previews are limited to 600 seconds")
    count = ceil(scene.duration_ms * fps / 1000)
    if scene.size[0] * scene.size[1] * count > MAX_GIF_EXPANDED_PIXELS:
        raise ValueError("GIF preview exceeds the pixel budget; choose a lower frame rate")
    step = 1000 / fps

    def boundary(time):
        return int(time / 10 + Fraction(1, 2)) * 10

    frames, durations = [], []
    matte = Image.new("RGBA", scene.size, (0, 0, 0, 255))
    for index in range(count):
        time = index * step
        duration = boundary(min((index + 1) * step, scene.duration_ms)) - boundary(time)
        if duration:
            frames.append(Image.alpha_composite(matte, scene.frame_at(time)).convert("RGB"))
            durations.append(duration)
    if not frames:
        raise ValueError("Scene duration is too short for GIF timing")

    buffer = BytesIO()
    options = {"loop": 0} if loop else {}
    frames[0].save(buffer, "GIF", save_all=True, append_images=frames[1:],
                   duration=durations, disposal=1, **options)
    output = Path(output)
    _write_new_verified(output, buffer.getvalue())
    return {"output": str(output), "sampled_frames": len(frames),
            "duration_ms": sum(durations), "loop": loop}
