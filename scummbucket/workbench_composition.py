"""Authored scene state compiled to the common ScummBucket renderer."""

from dataclasses import dataclass, field, replace
from io import BytesIO

from PIL import Image

from .compiled_scene import CostumeSequence, Frame, PositionTrack, Scene, Sequence
from .workbench_assets import DIRECTION


@dataclass(frozen=True)
class Waypoint:
    time: int
    position: tuple[int, int]
    role: str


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


@dataclass
class Composition:
    asset: object
    base: Scene
    duration: int
    mask: object = None
    layers: dict[str, Layer] = field(default_factory=dict)
    camera_points: dict[int, tuple[int, int]] = field(default_factory=lambda: {0: (0, 0)})
    viewport_width: int | None = None

    def compile(self, sequence_for, has_role):
        width, height = self.base.background.size
        viewport = self.viewport_width or self.base.size[0]
        if not 1 <= viewport <= width:
            raise ValueError(f"Viewport width must be between 1 and {width} pixels")
        camera = sorted(self.camera_points.items())
        if any(not 0 <= t < self.duration or not 0 <= x <= width - viewport
               or not 0 <= y <= height - self.base.size[1] for t, (x, y) in camera):
            raise ValueError("Camera keyframes must fit the room and scene duration")

        entities = []
        for name, times, states in self.base.entities:
            within = [state for state in states if state[0] < self.duration]
            entities.append((f"room/{name}", times[:len(within)], tuple(within)))
        motion = {}
        for order, (key, layer) in enumerate(self.layers.items()):
            points = layer.points
            times = tuple(point.time for point in points)
            if not times or times[0] != 0 or tuple(sorted(set(times))) != times or times[-1] >= self.duration:
                raise ValueError(f"{layer.name} needs unique increasing waypoints inside the scene, starting at 0")
            if layer.scale < 1:
                raise ValueError("Layer scale must be positive")
            if layer.occlude and self.mask is None:
                raise ValueError("The current room has no packaged depth mask")
            states = []
            previous_role = None
            for index, point in enumerate(points):
                role = point.role
                direction = DIRECTION.fullmatch(role)
                if layer.auto_face and direction and index + 1 < len(points):
                    facing = travel_facing(point.position, points[index + 1].position)
                    candidate = f"scene_costume_{direction[1]}_{facing}"
                    if facing is not None and has_role(layer.asset, candidate):
                        role = candidate
                if role == previous_role:
                    continue
                sequence = sequence_for(layer.asset, role)
                states.append((point.time, sequence, point.position, layer.depth, layer.scale, 0,
                               not isinstance(sequence, CostumeSequence), layer.visible,
                               self.mask if layer.occlude else None, order))
                previous_role = role
            entities.append((key, tuple(state[0] for state in states), tuple(states)))
            motion[key] = PositionTrack(times, tuple(point.position for point in points))
        return replace(self.base, duration_ms=self.duration, size=(viewport, self.base.size[1]),
                       entities=tuple(entities), motion=motion,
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
