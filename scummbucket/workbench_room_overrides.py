"""Room-specific corrections for assembled kits, from script research the generic rules cannot
derive. Each entry cites its source; values are SCRIPT-STATIC ALIGNED unless marked otherwise.

Source: docs/research/MI1_ROOM_LEFTOVERS_20261208.md (descumm of the named scripts, engine
semantics from ScummVM; not runtime-observed).
"""
from .script_scene_evidence import camera_view

SOURCE = "MI1_ROOM_LEFTOVERS_20261208"
JIFFY_MS = 1000 / 60
FRAME_MS = 100  # one breakHere; the 6-jiffy figure is MI2 Room 7, AUTHORED for MI1

OVERRIDES = {
    ("monkey", 15): {
        # Objects 187 and 188 are the blown-dam flood art; global 44 (the dynamite cutscene) is the
        # only script that sets them, so a normal visit shows them at state 0.
        "hide_objects": {187: "blown-dam art, set only by global 44 after the dynamite",
                         188: "blown-dam art, set only by global 44 after the dynamite"},
        # Local 202 tests getState(187): before the blast it draws only offsets 0-5 of each group
        # of 14 (the six tiles by the dam); offsets 6-13 are the post-blast gush.
        "sequence_objects": {"room 15 local 202": set(range(204, 210)) | set(range(218, 224))
                             | set(range(232, 238))},
        "note": "pre-blast river: dam art hidden, local 202 limited to the six dam tiles",
    },
    ("monkey", 60): {
        # Global 110 case 8 turns Smirk (costume 107) to facing 90 with animateCostume(3,249);
        # only the facing-90 selectors define his head (limb 9).
        # Global 110 dresses the player's fighter (Var[268]) in costume 44 and sets direction 270
        # (animateActor 248); costume 44's fencing art points its sword east at that facing.
        # Global 98 plays each exchange as a legs + sword-arm pair; these are its second fighter's
        # pairs for cases 1-7 (case 8 is the disarm, 7 + 13, left out). Six breakHere-delays per
        # exchange; the 900 ms step is AUTHORED.
        "actors": {3: {"facing": 90},
                   1: {"costume": 44, "facing": 270, "animation": 3,
                       "routine": [(7, 15), (10, 16), (11, 15), (8, 15), (7, 17), (10, 14), (7, 15)],
                       "routine_step_ms": 900}},
        "note": "gym: Smirk faces 90 (global 110); Guybrush fences in costume 44 with global 98's exchanges",
    },
    ("monkey", 36): {
        # Local 202 runs five copies on entry while Bit[15] is 0, each repeating: wait
        # getRandomNr(20)+20 jiffies, animateCostume(3, animation), hold `frames` breakHeres.
        # Animation 1 at facing 180 is the asleep pose (Bit[15] set: no 202 copies start).
        "actors": {3: {"facing": 180, "animation": 1,
                       "gestures": [(4, 7), (5, 15), (6, 11), (7, 14), (8, 12)],
                       "gestures_unless": ("Bit[15]", 1)}},
        "note": "poodles: init (asleep) pose, then local 202's five gestures (random waits AUTHORED at 30 jiffies)",
    },
    ("monkey", 29): {
        # Object 395 (the risen skull cauldron) starts at state 0 in the index and no script sets
        # it; at rest the cauldron is sunk and costume 30 shows only its bubbling surface. It
        # rises (local 203: animation 7, elevation -19 to 0) only during the fortune-telling
        # vision, then sinks again (local 204).
        "hide_objects": {395: "risen skull cauldron: state 0, set by no script"},
        # Local 205 (decoded from its bytes; the evidence file does not yet carry actor setClass):
        # setClass(4, [150, 149]) and setClass(12, [150, 149]) set classes 22 (IgnoreBoxes) and
        # 21 (AlwaysClip) on the cauldron contents (costume 30) and the smoke (costume 76), so both
        # keep their script position and are masked by z-plane 1 (the cauldron's rim in the
        # background). The smoke's elevation is Var[100] = -19 + 24 = 5, set just before.
        # Local 206 parks actor 4 in room 0 only while the camera is at x 160 (Var[2], where the
        # cauldron is off-screen) and local 200 puts it back before panning to 336; the kit shows
        # the whole room, so it keeps the cauldron.
        "actors": {4: {"ignore_boxes": True, "z_plane": 1, "shown": True},
                   12: {"ignore_boxes": True, "z_plane": 1, "elevation": 5}},
        "note": "Voodoo Lady: cauldron contents and smoke ignore boxes, clipped by z-plane 1 (local 205)",
    },
    ("monkey", 53): {
        # Local 201 (bytes; the evidence does not yet carry actor setClass) loops Local[0] over
        # actors 3-7, setClass(Local[0], [150, 148]): IgnoreBoxes and NeverClip. They are the
        # chandeliers (costume 123) and curtain sections (costume 124), hung by elevation from
        # y 144, so they keep their script positions and draw over the room. The room starts
        # them only when VAR_MACHINE_SPEED == 2 (a fast machine), which the kit assumes.
        "actors": {number: {"ignore_boxes": True} for number in range(3, 8)},
        "note": "foyer: chandeliers and curtains (local 201) ignore walk boxes and are never clipped",
    },
}


def room_override(game, room_id):
    return OVERRIDES.get((game, room_id), {})


def apply_actor_overrides(actors, override, chosen):
    """Patch kit actors with researched facing, animation and gesture loops."""
    for actor in actors:
        patch = override.get("actors", {}).get(actor["actor"])
        if not patch:
            continue
        if "costume" in patch and patch["costume"] != actor.get("costume"):
            actor["label"] = actor["label"].replace(f"costume {actor.get('costume')}", f"costume {patch['costume']}", 1)
        for key in ("costume", "facing", "animation", "ignore_boxes", "z_plane", "elevation", "routine_step_ms"):
            if key in patch:
                actor[key] = patch[key]
        if patch.get("shown") and actor.get("hidden"):
            actor["hidden"] = False
            actor["label"] = actor["label"].split(" · removed by ")[0]
        if patch.get("routine"):
            actor["routine"] = [list(step) for step in patch["routine"]]
        unless = patch.get("gestures_unless")
        if patch.get("gestures") and not (unless and chosen.get(unless[0]) == unless[1]):
            actor["gestures"] = [list(pair) for pair in patch["gestures"]]
        actor["label"] += f" · corrected ({SOURCE})"
    return actors


def filter_runs(runs, override):
    """Keep only the researched objects for scripts whose sequences the override limits."""
    limits = override.get("sequence_objects", {})
    return [run for run in runs if run.get("script") not in limits or run.get("object") in limits[run["script"]]]


def gesture_states(gestures, start_ms, duration_ms, wait_jiffies=30):
    """[(at_ms, animation)] for the gesture loops: each waits, plays, holds its frames, repeats.

    The random 20-40 jiffy wait is replaced by its midpoint (AUTHORED); loops are offset by
    one frame each so they do not all start together."""
    wait = round(wait_jiffies * JIFFY_MS)
    events = []
    for index, (animation, frames) in enumerate(gestures):
        at = start_ms + wait + index * FRAME_MS
        while at < duration_ms:
            events.append((at, animation))
            at += wait + frames * FRAME_MS
    return sorted(events)


def routine_states(routine, start_ms, duration_ms, step_ms):
    """[(at_ms, animation)] cycling scripted exchanges: each step starts its animations one
    tick apart (legs, then sword arm), and the cycle repeats until the duration."""
    events, at, index = [], start_ms, 0
    while routine and at < duration_ms:
        for offset, animation in enumerate(routine[index % len(routine)]):
            events.append((at + offset * 100, animation))
        at += step_ms
        index += 1
    return events


def room_camera(context, width, height):
    """Visible part of the room after the entry script's constant RoomScroll, or None."""
    view = camera_view((context or {}).get("camera", ()), width) if width else None
    if not view or not height:
        return None
    left, right = view["visible_x"]
    left, right = max(0, left), min(width, right)
    if (left, right) == (0, width):
        return None
    return {"x": left, "width": right - left, "height": height,
            "label": f"camera range x {left}-{right} ({view['script']})"}
