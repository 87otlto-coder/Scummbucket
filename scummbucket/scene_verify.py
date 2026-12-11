"""Compare timed scene frames with reference images without exporting artwork."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from .compiled_scene import integer, load_scene


def compare_frame(predicted, reference):
    """Count changed RGBA pixels and return a half-open mismatch rectangle."""
    if predicted.size != reference.size:
        raise ValueError(f"Reference size {reference.size} differs from scene {predicted.size}")
    width, height = predicted.size
    left, top, right, bottom = width, height, 0, 0
    mismatches = 0
    first, second = predicted.convert("RGBA").tobytes(), reference.convert("RGBA").tobytes()
    if first != second:
        for byte in range(0, len(first), 4):
            if first[byte:byte + 4] != second[byte:byte + 4]:
                mismatches += 1
                y, x = divmod(byte // 4, width)
                left, top = min(left, x), min(top, y)
                right, bottom = max(right, x + 1), max(bottom, y + 1)
    return {
        "pixels": width * height,
        "mismatches": mismatches,
        "mismatch_bounds": [left, top, right, bottom] if mismatches else None,
    }


def verify_scene(scene_path, reference_path):
    from PIL import Image

    scene = load_scene(scene_path)
    spec_path = Path(reference_path).resolve()
    root = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if spec["version"] != 1 or not isinstance(spec["frames"], list) or not spec["frames"]:
        raise ValueError("Expected a nonempty version 1 reference frame list")

    frames = []
    previous_time = -1
    for row in spec["frames"]:
        time = integer(row["time_ms"], "reference time")
        if time <= previous_time:
            raise ValueError("Reference times must increase")
        previous_time = time
        path = (root / row["path"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"Reference escapes manifest directory: {path}")
        source = path.read_bytes()
        if sha256(source).hexdigest() != row["sha256"]:
            raise ValueError(f"Reference hash differs: {path}")
        with Image.open(BytesIO(source), formats=["PNG"]) as reference:
            comparison = compare_frame(scene.frame_at(time), reference)
        frames.append({"time_ms": time, **comparison})
    return {
        "frames": frames,
        "pixels": sum(row["pixels"] for row in frames),
        "mismatches": sum(row["mismatches"] for row in frames),
    }
