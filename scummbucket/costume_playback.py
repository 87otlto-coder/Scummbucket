"""Bounded archive-authored classic COST cel playback."""

from dataclasses import dataclass, replace
from math import lcm

from .classic_costume import compose
from .classic_scale import paint_scaled
from .object_images import MAX_PIXELS, encode_png


DIRECTION_SLOTS = {270: 0, 90: 1, 180: 2, 0: 3}


def _limb_records(costume, animation, facing, *, allow_empty=False):
    if type(animation) is not int or animation < 0 or facing not in DIRECTION_SLOTS:
        raise ValueError("Invalid COST animation or direction")
    index = 4 * animation + DIRECTION_SLOTS[facing]
    if index > costume.max_animation_slot:
        raise ValueError(f"COST animation {animation} is absent at facing {facing}")
    entry = costume.table_start + 34 + 2 * index
    if entry + 2 > len(costume.data):
        raise ValueError("Truncated COST animation table")
    if allow_empty and costume.data[entry:entry + 2] == b"\0\0":
        return
    pos = costume.pointer(entry)

    def read(count):
        nonlocal pos
        if pos + count > len(costume.data):
            raise ValueError("Truncated COST animation record")
        word = int.from_bytes(costume.data[pos:pos + count], "little")
        pos += count
        return word

    mask = read(2)
    for limb in range(16):
        if not mask & (0x8000 >> limb):
            continue
        start = read(2)
        yield limb, start, read(1) if start != 65535 else 0


@dataclass(frozen=True)
class _LimbState:
    start: int
    end: int
    cursor: int
    hold_last: bool


class CostumePlayback:
    """Persistent v5 limb playback driven by an explicit animation timeline."""

    def __init__(self, costume):
        self.costume = costume
        self.limbs = [None] * 16
        self.limb_selections = [None] * 16
        self.hidden = set()
        self.animation_counter = 0
        self.sound_counter = 0

    def _command(self, position):
        offset = self.costume.commands + position
        if offset >= len(self.costume.data):
            raise ValueError("COST limb range exceeds the command stream")
        return self.costume.data[offset]

    def select(self, animation, facing):
        self._select_limbs(animation, facing, range(16))

    def turn(self, facing):
        if facing not in DIRECTION_SLOTS:
            raise ValueError("Invalid COST animation direction")
        for limb, selection in enumerate(self.limb_selections):
            if selection is None or selection[1] == facing:
                continue
            animation = selection[0]
            if 4 * animation + DIRECTION_SLOTS[facing] <= self.costume.max_animation_slot:
                self._select_limbs(animation, facing, (limb,))

    def _select_limbs(self, animation, facing, selected):
        selections = self.limb_selections.copy()
        limbs = self.limbs.copy()
        hidden = self.hidden.copy()
        for limb, start, length in _limb_records(self.costume, animation, facing, allow_empty=True):
            if limb not in selected:
                continue
            if start == 65535:
                selections[limb] = (animation, facing)
                limbs[limb] = None
                continue
            command = self._command(start)
            if command == 0x79:
                hidden.add(limb)
            elif command == 0x7a:
                hidden.discard(limb)
            else:
                end = start + (length & 127)
                self._command(end)
                selections[limb] = (animation, facing)
                limbs[limb] = _LimbState(start, end, start, bool(length & 128))
        self.limbs, self.hidden, self.limb_selections = limbs, hidden, selections

    def tick(self):
        limbs = self.limbs.copy()
        animation_count = sound_count = 0
        for limb, state in enumerate(limbs):
            if state is None:
                continue
            cursor = state.cursor
            # Reject ranges which never reach a drawable or blank command.
            for _ in range(state.end - state.start + 1):
                if cursor < state.end:
                    cursor += 1
                elif not state.hold_last:
                    cursor = state.start
                command = self._command(cursor)
                if command == 0x78:
                    sound_count += 1
                elif command == 0x7c:
                    animation_count += 1
                else:
                    break
                if state.start == state.end:
                    break
            else:
                raise ValueError("COST counter range cannot reach a frame")
            limbs[limb] = replace(state, cursor=cursor)
        self.limbs = limbs
        self.animation_counter += animation_count
        self.sound_counter += sound_count

    def pose(self):
        """Return cursors for the existing compositor, omitting hidden limbs."""
        return tuple(
            state.cursor if state is not None and limb not in self.hidden
            and self._command(state.cursor) & 127 not in (0x78, 0x79, 0x7a, 0x7c)
            else 65535
            for limb, state in enumerate(self.limbs)
        )

    def cursor_track(self, limb):
        """Return a limb's raw cursors, drawable cursors, and repeat index."""
        state = self.limbs[limb]
        if state is None:
            return [65535], [65535], 0
        isolated = CostumePlayback(self.costume)
        isolated.limbs[limb] = state
        isolated.hidden = self.hidden.copy()
        seen = {}
        raw, draw = [], []
        while (cursor := isolated.limbs[limb].cursor) not in seen:
            seen[cursor] = len(raw)
            raw.append(cursor)
            draw.append(isolated.pose()[limb])
            isolated.tick()
        return raw, draw, seen[cursor]

    def seek_cursors(self, tracks, ticks):
        """Move visual cursors between recipe intervals without replaying counters."""
        self.limbs = [
            replace(state, cursor=sample_cursor(raw, start, ticks)) if state is not None else None
            for state, (raw, _, start) in zip(self.limbs, tracks)
        ]


def sample_cursor(cursors, loop_start, ticks):
    if ticks >= len(cursors):
        ticks = loop_start + (ticks - loop_start) % (len(cursors) - loop_start)
    return cursors[ticks]


def direct_poses(costume, animation, facing, *, base_animation=None):
    base_pose = (65535,) * 16
    if base_animation is not None:
        base_poses, _, _ = direct_poses(costume, base_animation, facing)
        if len(base_poses) != 1 or base_poses[0] == base_pose:
            raise ValueError("COST base animation must supply a single nonempty pose")
        base_pose = base_poses[0]
    limbs = [(cursor,) for cursor in base_pose]
    stopping = [False] * 16
    for limb, start, length in _limb_records(costume, animation, facing):
        if start == 65535:
            limbs[limb] = (65535,)
            continue
        end = start + (length & 127)
        if costume.commands + end >= len(costume.data):
            raise ValueError("COST limb range exceeds the command stream")
        stopping[limb] = bool(length & 128)
        steps = tuple(range(start, end + 1))
        # 0x7b is a timed blank cel, already understood by ClassicCostume.limb.
        # Stop/resume/counter commands still require state-aware playback.
        if any(code >= 0x78 and code != 0x7b
               for code in (costume.data[costume.commands + step] for step in steps)):
            raise ValueError("Unsupported COST animation command in direct limb range")
        limbs[limb] = steps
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
    limbs = [limb for limb in limbs if all(limb["size"])]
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
