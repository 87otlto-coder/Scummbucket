"""Bounded archive-authored classic COST cel playback."""

from math import lcm

from .classic_costume import compose
from .object_images import MAX_PIXELS, encode_png


def direct_poses(costume, animation, facing):
    directions = {270: 0, 90: 1, 180: 2, 0: 3}
    if type(animation) is not int or animation < 0 or facing not in directions:
        raise ValueError("Invalid COST animation or direction")
    index = 4 * animation + directions[facing]
    if index > costume.data[8]:
        raise ValueError(f"COST animation {animation} is absent at facing {facing}")
    pos = costume.pointer(costume.table_start + 34 + 2 * index)

    def read(count):
        nonlocal pos
        if pos + count > len(costume.data):
            raise ValueError("Truncated COST animation record")
        word = int.from_bytes(costume.data[pos:pos + count], "little")
        pos += count
        return word

    mask = read(2)
    limbs = []
    modes = set()
    for limb in range(16):
        start = read(2) if mask & (0x8000 >> limb) else 65535
        if start == 65535:
            limbs.append((65535,))
            continue
        length = read(1)
        end = start + (length & 127)
        if costume.commands + end >= len(costume.data):
            raise ValueError("COST limb range exceeds the command stream")
        if end > start:
            modes.add("once" if length & 128 else "cycle")
        steps = tuple(range(start, end + 1))
        if any(costume.data[costume.commands + step] >= 0x78 for step in steps):
            raise ValueError("Unsupported COST animation command in direct limb range")
        limbs.append(steps)
    if len(modes) > 1:
        raise ValueError("Mixed cyclic and one-shot COST limbs are unsupported")
    mode = next(iter(modes), "cycle")
    lengths = [len(limb) for limb in limbs]
    period = max(lengths) if mode == "once" else lcm(*lengths)
    if period > 2048:
        raise ValueError("Combined COST animation period exceeds 2048 ticks")
    if mode == "once":
        poses = [tuple(limb[min(tick, len(limb) - 1)] for limb in limbs)
                 for tick in range(period)]
    else:
        poses = [tuple(limb[tick % len(limb)] for limb in limbs) for tick in range(period)]
    return poses, mode


def pose_png(costume, pose, facing, palette):
    _, limbs = compose(costume, b"\0", 1, 0, 0, facing, pose)
    if not limbs:
        return encode_png(1, 1, bytes(4), rgba=True), [0, 0]
    left = min(p["origin"][0] - (p["size"][0] - 1 if p["x_step"] < 0 else 0) for p in limbs)
    right = max(p["origin"][0] + (p["size"][0] if p["x_step"] > 0 else 1) for p in limbs)
    top = min(p["origin"][1] for p in limbs)
    bottom = max(p["origin"][1] + p["size"][1] for p in limbs)
    width, height = right - left, bottom - top
    area = width * height
    if area > MAX_PIXELS:
        raise ValueError("COST pose bounds exceed supported pixel count")
    # Differing background sentinels distinguish untouched pixels from any palette index.
    indices, _ = compose(costume, bytes(area), width, -left, -top, facing, pose)
    control, _ = compose(costume, bytes([255]) * area, width, -left, -top, facing, pose)
    rgba = b"".join(palette[index * 3:index * 3 + 3] + b"\xff" if index == check else bytes(4)
                    for index, check in zip(indices, control))
    return encode_png(width, height, rgba, rgba=True), [left, top]
