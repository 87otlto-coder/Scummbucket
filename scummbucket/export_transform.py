"""What part of a compiled scene an export covers, and how its frames are resized (pure, tested).

Everything here works on the compiled ``Scene`` the Create tab builds and on PIL images. Nothing
touches Tk or writes files.

* **Time window**: ``window(scene, start_ms, end_ms)`` gives a scene whose time 0 is ``start_ms``
  in the original. It is exact: every lookup is shifted, nothing is resampled.
* **Solo**: ``solo(scene, keys)`` hides every entity outside ``keys``. Depth masks are part of each
  entity's own state, so a solo layer is still masked by the room exactly as before.
* **Background**: ``transparent(scene)`` turns ``show_background`` off.
* **Crop and upscale**: a crop rectangle in scene pixels, then an integer nearest-neighbour upscale
  (1, 2, 3, 4 or 8). No other filter exists here on purpose.
* **Budgets**: frame and pixel limits count the output size after crop and upscale.
"""

from dataclasses import dataclass, replace
from fractions import Fraction

UPSCALES = (1, 2, 3, 4, 8)

# (maximum frames, maximum frames x output pixels) per export kind.
BUDGETS = {
    "png": (12000, 600_000_000),
    "gif": (6000, 300_000_000),
    "sheet": (4096, 268_000_000),
    "mp4": (36000, 20_000_000_000),
}
MAX_FPS = {"png": 240, "gif": 60, "sheet": 240, "mp4": 60}


@dataclass(frozen=True)
class ExportOptions:
    fps: Fraction = Fraction(12)
    start_ms: int = 0
    end_ms: int | None = None
    upscale: int = 1
    crop: tuple | None = None  # (x, y, width, height) in scene pixels
    transparent: bool = False
    solo: tuple | None = None  # entity keys to keep; None keeps everything

    def describe(self):
        """The options as JSON-ready data for ``scene-provenance.json``."""
        return {"fps": str(self.fps), "start_ms": self.start_ms, "end_ms": self.end_ms,
                "upscale": self.upscale, "upscale_filter": "nearest-neighbour",
                "crop": list(self.crop) if self.crop else None,
                "transparent_background": self.transparent,
                "solo_entities": list(self.solo) if self.solo is not None else None}


def parse_time(text, label):
    """Milliseconds from a field: ``1500``, ``1.5s`` or ``0:01.5`` (blank gives ``None``)."""
    text = (text or "").strip().lower()
    if not text:
        return None
    try:
        if ":" in text:
            minutes, seconds = text.split(":", 1)
            value = int(minutes) * 60000 + Fraction(seconds) * 1000
        elif text.endswith("s") and not text.endswith("ms"):
            value = Fraction(text[:-1]) * 1000
        else:
            value = Fraction(text.removesuffix("ms"))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"{label} must be milliseconds, seconds like 1.5s, or m:ss") from exc
    if value < 0:
        raise ValueError(f"{label} cannot be negative")
    return round(value)


def parse_crop(text):
    """``x, y, width, height`` (blank gives ``None``)."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        values = tuple(int(part) for part in text.replace(" ", ",").split(",") if part)
    except ValueError as exc:
        raise ValueError("Crop must be four whole numbers: x, y, width, height") from exc
    if len(values) != 4:
        raise ValueError("Crop must be four whole numbers: x, y, width, height")
    return values


def check_options(options, scene_size, duration_ms, kind):
    """Raise ``ValueError`` with a plain reason when the options cannot apply to this scene."""
    fps = Fraction(options.fps)
    if not 0 < fps <= MAX_FPS[kind]:
        raise ValueError(f"Frame rate must be greater than zero and at most {MAX_FPS[kind]} for this export")
    end = duration_ms if options.end_ms is None else options.end_ms
    if not 0 <= options.start_ms < end <= duration_ms:
        raise ValueError(f"Start and end must satisfy 0 <= start < end <= {duration_ms} ms (the scene length)")
    if options.upscale not in UPSCALES:
        raise ValueError("Upscale must be 1x, 2x, 3x, 4x or 8x")
    if options.crop is not None:
        x, y, width, height = options.crop
        if width < 1 or height < 1 or x < 0 or y < 0 or x + width > scene_size[0] or y + height > scene_size[1]:
            raise ValueError(f"Crop must lie inside the {scene_size[0]}x{scene_size[1]} scene")
    if kind == "mp4" and options.transparent:
        raise ValueError("MP4 cannot hold transparency; untick Transparent background for MP4")
    return end


def frame_times(length_ms, fps):
    """Sample times from 0 (inclusive) to ``length_ms`` (exclusive), one per frame at ``fps``."""
    step = 1000 / Fraction(fps)
    times = []
    while (time := len(times) * step) < length_ms:
        times.append(time)
    return times


def output_size(scene_size, crop=None, upscale=1):
    width, height = (crop[2], crop[3]) if crop else scene_size
    return width * upscale, height * upscale


def check_budget(kind, frames, size):
    limit_frames, limit_pixels = BUDGETS[kind]
    if frames > limit_frames:
        raise ValueError(f"This export would have {frames} frames; the limit is {limit_frames}. "
                         "Lower the frame rate or shorten the start/end range.")
    if frames * size[0] * size[1] > limit_pixels:
        raise ValueError(f"This export would be {frames} frames of {size[0]}x{size[1]} pixels, over the "
                         f"{limit_pixels:,} pixel budget. Lower the upscale, crop, or shorten the range.")


def transform(image, crop=None, upscale=1):
    """Crop (scene pixels) then enlarge by an integer factor with nearest neighbour only."""
    from PIL import Image

    if crop:
        x, y, width, height = crop
        image = image.crop((x, y, x + width, y + height))
    if upscale != 1:
        image = image.resize((image.width * upscale, image.height * upscale), Image.Resampling.NEAREST)
    return image


def window(scene, start_ms=0, end_ms=None):
    """The scene seen from ``start_ms`` to ``end_ms`` (exact; times are shifted, not resampled)."""
    end_ms = scene.duration_ms if end_ms is None else end_ms
    if not 0 <= start_ms < end_ms <= scene.duration_ms:
        raise ValueError("Time window must lie inside the scene")
    if start_ms == 0 and end_ms == scene.duration_ms:
        return scene
    return replace(scene, duration_ms=end_ms - start_ms,
                   time_offset_ms=getattr(scene, "time_offset_ms", 0) + start_ms,
                   source_duration_ms=getattr(scene, "source_duration_ms", None) or scene.duration_ms)


def solo(scene, keys):
    """Hide every entity whose name is not in ``keys``; depth masks of the kept ones still apply."""
    keys = set(keys)
    missing = keys - {name for name, _, _ in scene.entities}
    if missing:
        raise ValueError(f"Unknown layers for solo export: {', '.join(sorted(missing))}")
    entities = tuple(entity if entity[0] in keys else
                     (entity[0], entity[1], tuple((*state[:7], False, *state[8:]) for state in entity[2]))
                     for entity in scene.entities)
    return replace(scene, entities=entities)


def solo_keys(layers, groups, selection, include_children=True):
    """Entity keys for a layer key or a group id from the Create layer tree.

    A group gives its own layers, plus (with ``include_children``) the layers of groups inside it."""
    from .layer_groups import members

    if selection in layers:
        return (selection,)
    if selection not in groups:
        raise ValueError("Choose a layer or a group to export on its own")
    if include_children:
        keys = members(layers, groups, selection)
    else:
        keys = [key for key, layer in layers.items() if layer.group == selection]
    if not keys:
        raise ValueError("That group has no layers" + ("" if include_children else " of its own (try including its children)"))
    return tuple(keys)


def transparent(scene, enabled=True):
    return replace(scene, show_background=not enabled) if enabled else scene


def prepared(scene, options, kind):
    """``(windowed scene, list of sample times, output size)`` after validating options and budget."""
    end = check_options(options, scene.size, scene.duration_ms, kind)
    if options.solo is not None:
        scene = solo(scene, options.solo)
    if options.transparent:
        scene = transparent(scene)
    scene = window(scene, options.start_ms, end)
    times = frame_times(scene.duration_ms, options.fps)
    size = output_size(scene.size, options.crop, options.upscale)
    check_budget(kind, len(times), size)
    return scene, times, size


def visible_bounds(scene, times):
    """Smallest ``(x, y, width, height)`` holding every non-transparent pixel at ``times``.

    With the background shown this is the whole frame; it is meant for transparent and solo exports."""
    box = None
    for time in times:
        found = scene.frame_at(time).getchannel("A").getbbox()
        if found:
            box = found if box is None else (min(box[0], found[0]), min(box[1], found[1]),
                                             max(box[2], found[2]), max(box[3], found[3]))
    if box is None:
        raise ValueError("Nothing visible to crop to in this range")
    return box[0], box[1], box[2] - box[0], box[3] - box[1]


class TransformedScene:
    """Wraps a scene so ``frame_at`` returns cropped and upscaled frames (for GIF and MP4 writers)."""

    def __init__(self, scene, crop=None, upscale=1):
        self.scene, self.crop, self.upscale = scene, crop, upscale
        self.size = output_size(scene.size, crop, upscale)
        self.duration_ms = scene.duration_ms

    def frame_at(self, time_ms):
        return transform(self.scene.frame_at(time_ms), self.crop, self.upscale)
