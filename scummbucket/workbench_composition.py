"""Authored scene state compiled to the common ScummBucket renderer."""

from dataclasses import dataclass, field, replace
from io import BytesIO
from random import Random

from PIL import Image

from .compiled_scene import CostumeSequence, Frame, PositionTrack, Scene, Sequence
from .role_facing import drawn_role, facing_of, is_mirrored, role_at
from .workbench_costume_state import CostumeTimeline
from .layer_scale import scale_points, validate_scale_keys
from .layer_groups import is_visible
from .mirror import mirrored


# An object layer keyframed to draw nothing (SCUMM object state 0).
HIDDEN_ROLE = "object_hidden"


@dataclass(frozen=True)
class Waypoint:
    time: int
    position: tuple[int, int]
    role: str
    jump: bool = False
    facing_override: bool = False
    facing: int | None = None       # the side to come back to while ``role`` shows none, such as a hidden layer


@dataclass
class Layer:
    name: str
    asset: object
    points: list[Waypoint]
    scale: int = 100
    depth: int = 0
    visible: bool = True
    occlude: bool = False
    auto_face: bool = False
    phase_ms: int = 0
    locked: bool = False
    source: str | None = None
    group: str | None = None
    flip: bool = False
    scale_keys: list = field(default_factory=list)
    # A text layer (game font from a font package): settings dict, see ``text_layer``. None otherwise.
    text: dict | None = None


@dataclass
class Composition:
    asset: object
    base: Scene
    duration: int
    mask: object = None
    layers: dict[str, Layer] = field(default_factory=dict)
    camera_points: dict[int, tuple[int, int]] = field(default_factory=lambda: {0: (0, 0)})
    viewport_width: int | None = None
    palette_excerpt: tuple[int, int] | None = None
    room_clip: str | None = None
    hidden_room_components: frozenset[str] = frozenset()
    groups: dict = field(default_factory=dict)
    audio: tuple = ()  # audio_mix.AudioTrack rows: AUTHORED placement, not part of the compiled picture

    def compile(self, sequence_for, has_role, *, bind_layer=None, text_for=None):
        width, height = self.base.background.size
        viewport = self.viewport_width or self.base.size[0]
        if not 1 <= viewport <= width:
            raise ValueError(f"Viewport width must be between 1 and {width} pixels")
        camera = sorted(self.camera_points.items())
        if any(not 0 <= t <= self.duration or not 0 <= x <= width - viewport
               or not 0 <= y <= height - self.base.size[1] for t, (x, y) in camera):
            raise ValueError("Camera keyframes must fit the room and scene duration")

        if self.palette_excerpt:
            start, end = self.palette_excerpt
            if not self.base.palette_frames or not 0 <= start < end < self.base.duration_ms:
                raise ValueError("Palette excerpt must lie inside the packaged palette timeline")
            if self.base.palette_at(start) != self.base.palette_at(end):
                raise ValueError("Palette excerpt endpoints must use identical palette values")

        entities = []
        provenance = {}
        motion = {}
        scale_motion = {}
        for name, times, states in self.base.entities:
            if name in self.hidden_room_components:
                continue
            if self.room_clip is not None:
                if name != self.room_clip:
                    continue
                state = states[0]
                if not isinstance(state[1], Sequence):
                    raise ValueError("The first clip must contain portable image frames")
                states = ((0, *state[1:6], True, *state[7:]),)
                times = (0,)
            within = tuple(state for state in states if state[0] <= self.duration)
            track = f"room/{name}"
            entities.append((track, times[:len(within)], within))
            provenance[track] = self.base.track_provenance.get(name, ())[:len(within)]
            if self.room_clip is None and name in self.base.motion:
                motion[track] = self.base.motion[name]
        for order, (key, layer) in enumerate(self.layers.items()):
            points = layer.points
            times = tuple(point.time for point in points)
            if not times or times[0] != 0 or tuple(sorted(set(times))) != times or times[-1] > self.duration:
                raise ValueError(f"{layer.name} needs unique increasing waypoints inside the scene, starting at 0")
            if layer.scale < 1 or layer.phase_ms < 0:
                raise ValueError("Layer scale must be positive and phase must be non-negative")
            validate_scale_keys(layer.scale_keys, self.duration)
            if layer.occlude and self.mask is None:
                raise ValueError("The current room has no packaged depth mask")
            states = []
            selections = []
            binding = bind_layer(layer) if bind_layer else None
            available = binding.has_role if binding else has_role
            previous_role = None
            timeline = CostumeTimeline()
            for index, point in enumerate(points):
                role = point.role
                if layer.auto_face and not point.facing_override and index + 1 < len(points) and not points[index + 1].jump:
                    offered = lambda name: available(layer.asset, name)
                    facing = travel_facing(point.position, points[index + 1].position)
                    current = facing_of(role, offered)
                    if facing is not None and current is not None and facing != current:
                        role = role_at(role, facing, offered) or role
                if role == previous_role:
                    continue
                phase = layer.phase_ms
                if (previous_role is not None and (is_mirrored(role) or is_mirrored(previous_role))
                        and drawn_role(role) == drawn_role(previous_role)):
                    phase = states[-1][5] + point.time - states[-1][0]      # turning round does not restart the animation
                if layer.text is not None:
                    if text_for is None:
                        raise ValueError(f"{layer.name} is a text layer and needs its font package")
                    sequence, origin = text_for(layer)
                    selections.append(origin)
                elif binding:
                    sequence, origin = binding.selection(layer.asset, role)
                    if isinstance(sequence, CostumeSequence):
                        sequence, origin, phase = timeline.select(sequence, origin, point.time, phase)
                    selections.append(origin)
                else:
                    sequence = sequence_for(layer.asset, role)
                if layer.flip:
                    sequence = mirrored(sequence)
                states.append((point.time, sequence, point.position, layer.depth, layer.scale, phase,
                               not isinstance(sequence, CostumeSequence) and layer.text is None,
                               is_visible(layer, self.groups) and role != HIDDEN_ROLE,
                               self.mask if layer.occlude else None, order))
                previous_role = role
            entities.append((key, tuple(state[0] for state in states), tuple(states)))
            if layer.scale_keys:
                steps = scale_points(layer.scale, layer.scale_keys)
                scale_motion[key] = PositionTrack(tuple(t for t, _ in steps), tuple((s,) for _, s in steps))
            provenance[key] = tuple(selections)
            motion[key] = PositionTrack(times, tuple(point.position for point in points),
                                        frozenset(point.time for point in points if point.jump))
        return replace(self.base, duration_ms=self.duration, size=(viewport, self.base.size[1]),
                       entities=tuple(entities), motion=motion, scale_motion=scale_motion, palette_excerpt=self.palette_excerpt,
                       track_provenance=provenance,
                       authored_order=frozenset(self.layers) | {key for key, _, _ in entities if key.startswith("room/") and key[5:] in self.base.authored_order},
                       room_horizon_ms=(self.base.room_horizon_ms or self.base.duration_ms)
                       if self.base.entities and self.room_clip is None
                       and not self.base.source.get("room_configuration") else None,
                       camera_track=PositionTrack(tuple(t for t, _ in camera),
                                                  tuple(position for _, position in camera)))


def travel_facing(start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    if dx == dy == 0:
        return None
    if abs(dx) >= abs(dy):
        return 90 if dx > 0 else 270
    return 180 if dy > 0 else 0


def read_image(path):
    with Image.open(BytesIO(path.read_bytes()), formats=["PNG"]) as image:
        return image.convert("RGBA")


def still_sequence(image):
    return Sequence((Frame(image, (0, 0), 1),), (1,))


def seeded_route(start, role, start_ms, end_ms, bounds, stops, seed):
    left, top, right, bottom = bounds
    if right < left or bottom < top or not (left <= start[0] <= right and top <= start[1] <= bottom):
        raise ValueError("Wandering bounds must contain the starting point")
    if not 1 <= stops <= 32 or end_ms - start_ms <= stops:
        raise ValueError("Use 1 to 32 stops with enough time for each leg")
    generator = Random(seed)
    points = [Waypoint(start_ms, start, role)]
    for index in range(1, stops + 1):
        position = generator.randint(left, right), generator.randint(top, bottom)
        points.append(Waypoint(start_ms + (end_ms - start_ms) * index // (stops + 1), position, role))
    points.append(Waypoint(end_ms, start, role))
    return points


def circulation_route(start, role, region, left, right):
    length = region.end - region.start
    if length < 10 or not left < start[0] < right:
        raise ValueError("Circulation needs two off-screen points bracketing the actor and at least 10 ms")
    x, y = start
    # Allocate time in proportion to distance on either side of the teleport.
    outbound = max(1, min(length - 2, (length - 1) * (right - x) // (right - left)))
    return [Waypoint(region.start, start, role), Waypoint(region.start + outbound, (right, y), role),
            Waypoint(region.start + outbound + 1, (left, y), role, jump=True),
            Waypoint(region.end, start, role)]
