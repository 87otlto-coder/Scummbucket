"""Bounded archive-authored classic COST cel playback."""

from math import lcm

from .classic_costume import compose
from .classic_scale import paint_scaled
from .object_images import MAX_PIXELS, encode_png


def direct_poses(costume, animation, facing, *, base_animation=None):
    base_pose = (65535,) * 16
    if base_animation is not None:
        base_poses, _, _ = direct_poses(costume, base_animation, facing)
        if len(base_poses) != 1 or base_poses[0] == base_pose:
            raise ValueError("COST base animation must supply a single nonempty pose")
        base_pose = base_poses[0]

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
    stopping = []
    for limb in range(16):
        if not mask & (0x8000 >> limb):
            limbs.append((base_pose[limb],))
            stopping.append(False)
            continue
        start = read(2)
        if start == 65535:
            limbs.append((65535,))
            stopping.append(False)
            continue
        length = read(1)
        end = start + (length & 127)
        if costume.commands + end >= len(costume.data):
            raise ValueError("COST limb range exceeds the command stream")
        stopping.append(bool(length & 128))
        steps = tuple(range(start, end + 1))
        # 0x7b is a timed blank cel, already understood by ClassicCostume.limb.
        # Stop/resume/counter commands still require state-aware playback.
        if any(code >= 0x78 and code != 0x7b
               for code in (costume.data[costume.commands + step] for step in steps)):
            raise ValueError("Unsupported COST animation command in direct limb range")
        limbs.append(steps)
    settle = max((len(limb) - 1 for limb, stop in zip(limbs, stopping) if stop), default=0)
    repeat = lcm(*(len(limb) for limb, stop in zip(limbs, stopping) if not stop))
    count = settle + repeat
    if count > 2048:
        raise ValueError("Combined COST animation exceeds 2048 ticks")
    poses = [tuple(limb[min(tick, len(limb) - 1) if stop else tick % len(limb)]
                   for limb, stop in zip(limbs, stopping)) for tick in range(count)]
    mode = "cycle" if not settle else ("once" if repeat == 1 else "intro-cycle")
    return poses, mode, settle if mode == "intro-cycle" else 0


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


def scaled_pose(costume, pose, facing, palette, size, position, scale):
    """Draw a native-scaled cel against a transparent viewport in screen coordinates."""
    from PIL import Image, ImageChops

    width, height = size
    if width * height > MAX_PIXELS:
        raise ValueError("Scaled COST viewport exceeds supported pixel count")
    black = bytearray(width * height)
    white = bytearray(bytes([255]) * (width * height))
    for pixels in (black, white):
        paint_scaled(costume, pixels, width, *position, facing, pose, scale)
    image = Image.frombytes("P", size, bytes(black))
    image.putpalette(palette)
    image = image.convert("RGBA")
    alpha = ImageChops.invert(ImageChops.difference(
        Image.frombytes("L", size, bytes(black)), Image.frombytes("L", size, bytes(white))))
    image.putalpha(alpha)
    return image
