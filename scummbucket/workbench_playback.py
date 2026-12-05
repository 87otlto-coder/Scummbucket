"""Timing and component selection for immutable renderer previews."""

from dataclasses import dataclass, replace
from hashlib import sha256
from math import lcm

from PIL import Image

from .compiled_scene import CostumeSequence

MODES = ("Original sequence", "Repeat complete action", "Loop repeating section", "Play once and hold")
ROOM_TRACKS = ("Animated objects", "Environmental actors", "Foreground", "Cast")
MAX_ANALYSIS_TICKS = 384


@dataclass(frozen=True)
class Playback:
    label: str
    duration: int
    tick: int
    intro: int = 0
    period: int = 0
    pose: bool = False

    def advance(self, position, mode):
        if position < self.duration:
            return position, True
        if mode == MODES[1]:
            return position % self.duration, True
        if self.period and mode in {MODES[0], MODES[2]}:
            return self.intro + (position - self.intro) % self.period, True
        return self.duration - 1, False


def costume_playback(scene):
    state = scene.entities[0][2][0]
    sequence = state[1]
    if not isinstance(sequence, CostumeSequence):
        return scene, Playback("Packaged playback", scene.duration_ms, 33)
    tick = sequence.tick_ms
    intro = max(start for _, start in sequence.tracks)
    period = lcm(*(len(cursors) - start for cursors, start in sequence.tracks))
    provenance = scene.track_provenance.get(scene.entities[0][0], ())
    initialized = any(row.get("initialization") for row in provenance)
    suffix = " · authored tick timing" + (" · initialized" if initialized else "")
    if intro + period > MAX_ANALYSIS_TICKS:
        return scene, Playback(f"Bounded preview · structural cycle {period * tick:,} ms" + suffix,
                               scene.duration_ms, tick)
    count = intro + period
    scene = replace(scene, duration_ms=count * tick)
    signatures = []
    visible = False
    for index in range(count):
        image = scene.frame_at(index * tick)
        visible |= image.getchannel("A").getbbox() is not None
        signatures.append(sha256(image.tobytes()).digest())
    if len(set(signatures)) == 1:
        return scene, Playback(("Static pose" if visible else "No visible pose") + suffix, tick, tick, pose=True)
    tail = signatures[intro:]
    if len(set(tail)) == 1:
        finish = max(index for index in range(1, count) if signatures[index] != signatures[index - 1]) + 1
        return scene, Playback(f"One-shot · {finish} ticks" + suffix, finish * tick, tick)
    return scene, Playback(f"Repeating · intro {intro * tick:,} ms · period {period * tick:,} ms · {count} ticks" + suffix,
                           count * tick, tick, intro * tick, period * tick)


def room_component(scene, name, semantic):
    rows = scene.track_provenance.get(name, ())
    if name.startswith("foreground"):
        return "Foreground"
    if rows and all("object_id" in row for row in rows):
        return "Animated objects"
    if (name.startswith(("scenery-", "village-")) or name == "cavern-bird"
            or (rows and all(semantic(row.get("costume_id")) in
                            {"animated_prop", "environmental_effect"} for row in rows))):
        return "Environmental actors"
    return "Cast"


def filter_room(scene, components, semantic):
    return replace(scene,
                   entities=tuple(entity for entity in scene.entities
                                  if room_component(scene, entity[0], semantic) in components),
                   show_background="Background" in components,
                   freeze_palette="Palette cycling" not in components,
                   show_masks="Depth masks" in components)
