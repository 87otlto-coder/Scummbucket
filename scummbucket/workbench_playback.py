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


def costume_audit(scene):
    from .costume_playback import _limb_records, sample_cursor

    name, _, states = scene.entities[0]
    state = states[0]
    sequence = state[1]
    if not isinstance(sequence, CostumeSequence):
        return None
    provenance = next(iter(scene.track_provenance.get(name, ())), {})
    cue = provenance.get("selection", provenance)
    tick = sequence.tick_ms
    intro = max(start for _, start in sequence.tracks)
    period = lcm(*(len(cursors) - start for cursors, start in sequence.tracks))
    count = intro + period
    limit = MAX_ANALYSIS_TICKS
    if count <= limit:
        samples = range(count)
    else:
        early = min(count, max(48, min(intro + 1, limit // 2)))
        samples = sorted(set(range(early)) | {
            early + index * (count - early - 1) // (limit - early - 1)
            for index in range(limit - early)
        })
    extended = replace(scene, duration_ms=count * tick)
    signatures, states_seen, opaque = [], [], []
    for index in samples:
        image = extended.frame_at(index * tick)
        alpha = image.getchannel("A")
        opaque.append(alpha.getbbox() is not None)
        signatures.append(sha256(image.tobytes()).digest())
        states_seen.append(tuple(sample_cursor(cursors, start, index) for cursors, start in sequence.tracks))

    omitted, inherited = [], []
    if "animation" in cue:
        touched = {limb for limb, _, _ in _limb_records(sequence.costume, cue["animation"],
                                                       sequence.facing, allow_empty=True)}
        omitted = sorted(set(range(len(sequence.tracks))) - touched)
        inherited = [limb for limb in omitted if any(cursor != 65535 for cursor in sequence.tracks[limb][0])]
    complete = len(samples) == count
    tail = signatures[intro:] if complete else []
    visible_poses = len({sig for sig, shown in zip(signatures, opaque) if shown})
    finish = visual_period = None
    cursor_changes = sum(a != b for a,b in zip(states_seen,states_seen[1:]))
    if not complete:
        kind = "bounded"
    elif not any(opaque):
        kind = "invisible"
    elif len(set(signatures)) == 1:
        kind = "pose"
    elif len(set(tail)) == 1:
        kind = "one-shot"
        finish = max(index for index in range(1,count) if signatures[index] != signatures[index-1]) + 1
    else:
        kind = "repeat"
        visual_period = next(
            width for width in range(1, period + 1)
            if period % width == 0 and tail == tail[:width] * (period // width)
        )
    return {"kind":kind, "tick_ms":tick, "timing":"authored preview", "intro_ticks":intro,
            "period_ticks":period, "visual_period_ticks":visual_period, "sampled_ticks":len(samples), "total_ticks":count,
            "complete":complete, "unique_visible_poses":visible_poses,
            "transparent_samples":opaque.count(False), "cursor_changes_sampled":cursor_changes,
            "rendered_changes_sampled":sum(a != b for a,b in zip(signatures,signatures[1:])),
            "omitted_selection_limbs":omitted, "active_inherited_limbs":inherited,
            "inactive_limbs": [i for i, (track, _) in enumerate(sequence.tracks) if all(c == 65535 for c in track)],
            "initialization":cue.get("initialization", []),
            "layering":cue.get("layering", "explicit" if cue.get("initialization") else "none"),
            "terminal_hold_ticks_in_sample":count-finish if finish is not None else None,
            "action_ticks":finish}


def costume_playback(scene):
    audit = costume_audit(scene)
    if audit is None:
        return scene, Playback("Packaged playback", scene.duration_ms, 33)
    tick, kind = audit["tick_ms"], audit["kind"]
    count, intro, period = audit["total_ticks"], audit["intro_ticks"], audit["period_ticks"]
    layered = {"engine-default": " · over engine init + stand frames (default layering)",
               "inferred-pose": " · over a matching scene pose (inferred layering)",
               "explicit": " · initialized"}
    suffix = " · authored tick timing" + (layered.get(audit["layering"], "") if audit["initialization"] else "")
    if kind == "bounded":
        sampled = audit["sampled_ticks"]
        poses = audit["unique_visible_poses"]
        note = (f"Bounded preview · sampled {sampled:,}/{count:,} ticks · "
                f"{poses:,} visible poses · structural period {period * tick:,} ms")
        duration = count * tick
        return replace(scene, duration_ms=duration), Playback(
            note + suffix, duration, tick, intro * tick, period * tick)
    scene = replace(scene, duration_ms=count * tick)
    if kind in {"pose", "invisible"}:
        return scene, Playback(("Static pose" if kind == "pose" else "No visible pose") + suffix,
                               tick, tick, pose=True)
    if kind == "one-shot":
        finish = audit["action_ticks"]
        return scene, Playback(f"One-shot · {finish} ticks" + suffix, finish * tick, tick)
    visual_period = audit["visual_period_ticks"]
    label = (f"Repeating · intro {intro * tick:,} ms · visible period {visual_period * tick:,} ms"
             f" · cursor period {period * tick:,} ms")
    return scene, Playback(label + suffix, (intro + visual_period) * tick,
                           tick, intro * tick, visual_period * tick)


def room_component(scene, name, semantic):
    configuration = scene.source.get("room_configuration", {})
    for component in configuration.get("components", ()):
        if name == f"room-object-{component['object']}":
            return component["category"]
    if any(name == actor["id"] for actor in configuration.get("actors", ())):
        return "Script-placed actors"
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


def room_component_rows(scene):
    """Describe editable base tracks without inferring their runtime role."""
    configured = {f"room-object-{row['object']}": row
                  for row in scene.source.get("room_configuration", {}).get("components", ())}
    actors = {row["id"]: row for row in scene.source.get("room_configuration", {}).get("actors", ())}
    rows = []
    for name, _, _ in scene.entities:
        config = configured.get(name)
        provenance = scene.track_provenance.get(name, ())
        object_ids = {row["object_id"] for row in provenance if "object_id" in row}
        costumes = {row["costume_id"] for row in provenance if "costume_id" in row}
        if name in actors:
            label = f"Actor · {actors[name]['label']}"
        elif config:
            label = (f"{config['label']} · object {config['object']}" if config.get("label")
                     else f"Object {config['object']} · {config['category']}")
        elif len(object_ids) == 1:
            states = ", ".join(dict.fromkeys(row["state_tag"] for row in provenance if "state_tag" in row))
            label = f"{name} · Object {next(iter(object_ids))}"
            if states:
                label += f" · {states}"
        elif len(costumes) == 1:
            label = f"{name} · Costume {next(iter(costumes))}"
        else:
            label = name
        rows.append((name, label))
    return rows


def hidden_room_tracks(scene, components, semantic):
    if components is None:
        return frozenset()
    return frozenset(name for name, _, _ in scene.entities
                     if room_component(scene, name, semantic) not in components
                     or f"Hide room/{name}" in components)


def filter_room(scene, components, semantic):
    hidden = hidden_room_tracks(scene, components, semantic)
    return replace(scene, entities=tuple(entity for entity in scene.entities if entity[0] not in hidden),
                   show_background="Background" in components,
                   freeze_palette="Palette cycling" not in components,
                   show_masks="Depth masks" in components)
