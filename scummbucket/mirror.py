"""Horizontal flip for scene sequences (the Create panel's Flip).

A flipped picture is mirrored around the entity's own x position: the image is reversed and its
offset becomes ``-(offset + width)``. Frame sequences are rebuilt with mirrored frames; costume
sequences render a pose and are mirrored when sampled (``MirroredCostumeSequence`` still counts as a
``CostumeSequence`` everywhere else).
"""

from dataclasses import dataclass, fields, replace

from PIL import Image

from .compiled_scene import CostumeSequence, Sequence


def mirror_frame(frame):
    image = frame.image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return replace(frame, image=image, offset=(-(frame.offset[0] + image.width), frame.offset[1]))


@dataclass(frozen=True)
class MirroredCostumeSequence(CostumeSequence):
    def sample(self, elapsed, palette, size, screen):
        return mirror_frame(super().sample(elapsed, palette, size, screen))


def mirrored(sequence):
    """The horizontally flipped version of a sequence (flipping a flipped costume is not supported)."""
    if isinstance(sequence, MirroredCostumeSequence):
        return sequence
    if isinstance(sequence, CostumeSequence):
        return MirroredCostumeSequence(**{f.name: getattr(sequence, f.name) for f in fields(CostumeSequence)})
    if isinstance(sequence, Sequence):
        return replace(sequence, frames=tuple(mirror_frame(frame) for frame in sequence.frames))
    raise ValueError("This kind of picture cannot be flipped")


def mirrored_scene(scene):
    """A standalone one-entity preview with its picture mirrored around the entity's own position.

    The entity keeps its distance from the canvas edge it now faces away from, so nothing is cut off."""
    (name, times, states), = scene.entities
    turned = tuple((state[0], mirrored(state[1]), (scene.size[0] - state[2][0], state[2][1]), *state[3:]) for state in states)
    motion = {}
    if name in scene.motion:
        track = scene.motion[name]
        motion[name] = replace(track, positions=tuple((scene.size[0] - x, y) for x, y in track.positions))
    return replace(scene, entities=((name, times, turned),), motion=motion)
