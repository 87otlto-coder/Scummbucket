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
        "actors": {3: {"facing": 90}},
        "note": "Smirk faces 90 (global 110), the only facing whose animations draw his head",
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
}


def room_override(game, room_id):
    return OVERRIDES.get((game, room_id), {})


def apply_actor_overrides(actors, override, chosen):
    """Patch kit actors with researched facing, animation and gesture loops."""
    for actor in actors:
        patch = override.get("actors", {}).get(actor["actor"])
        if not patch:
            continue
        for key in ("facing", "animation"):
            if key in patch:
                actor[key] = patch[key]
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
