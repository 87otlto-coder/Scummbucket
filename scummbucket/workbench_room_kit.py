"""Room object kits: every decoded image object of a room, placed at its stored position.

A kit is an ordinary room configuration, so Explore's assembled mode, its layer toggles and the
shared scene compiler all apply. Positions, images and states are decoded from the archive;
which objects the game shows at a given moment is NOT established. The default "typical view"
applies entry-script states where known, shows one object per shared box and hides solid covers;
"As the game starts" and "Everything" are the strict and the unfiltered alternatives.
"""

import json
import re
from math import gcd

KIT_ROLE = "room_configuration_objects"
CATEGORIES = {"object": "Interactive scenery", "scenery": "Decorative scenery"}


def state_tag(state):
    """SCUMM image tags count in hexadecimal: state 10 is IM0A, state 16 is IM10."""
    return f"IM{state:02X}"


ARRANGEMENTS = {"typical": "Typical view (one object per spot, covers hidden)",
                "start": "As the game starts (index states + entry scripts)",
                "first": "Everything (first state of every object)"}
DEFAULT_ARRANGEMENT = "typical"
SEQUENCE_LABEL = "suggested sequence (script-backed, timing partly AUTHORED)"


DRAW_ORDERS = ("scripts", "number")
DRAW_ORDER_LABEL = "script-drawn pieces above static pieces inside their box (owner-tested in Create; AUTHORED)"


def _overlap(a, b, sizes):
    (ax, ay), (aw, ah) = a["position"], sizes[a["object"]]
    (bx, by), (bw, bh) = b["position"], sizes[b["object"]]
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def _inside(inner, outer, sizes):
    (ix, iy), (iw, ih) = inner["position"], sizes[inner["object"]]
    (ox, oy), (ow, oh) = outer["position"], sizes[outer["object"]]
    return ox <= ix and oy <= iy and ix + iw <= ox + ow and iy + ih <= oy + oh


def script_draw_order(components, sizes):
    """Components reordered so a piece a script draws at run time sits above any static piece whose
    box *contains* it and that would otherwise cover it (MI1 Room 28: mug 375 inside patron 344). Static
    pieces are the room's own copy, drawn when the room is entered; scripts draw their frames later.
    Only contained pairs that are currently the wrong way round move. A static piece that merely
    overlaps (or is larger than) a sequence piece may be deliberate foreground, so its order is
    UNKNOWN and stays as it was.
    Returns (components, [(static, animated), ...] moved)."""
    order, moved = list(components), []
    for static in [c for c in components if "keyframes" not in c]:
        at = order.index(static)
        cover = [i for i, c in enumerate(order[:at]) if "keyframes" in c and c["object"] != static["object"]
                 and _inside(static, c, sizes)]
        if cover:
            order.remove(static)
            order.insert(cover[0], static)
            moved.extend((static["object"], order[i]["object"]) for i in range(cover[0] + 1, at + 1)
                         if "keyframes" in order[i] and _inside(static, order[i], sizes))
    return order, moved


def kit_configuration(asset, record, inventory, states=None, keyframes=None, actors=None, camera=None,
                      draw_order="scripts"):
    """Configuration for a room asset, or None when the room has no image objects.

    `states` maps object id -> chosen image state (1-based); missing objects use state 1.
    `keyframes` maps object id -> suggested_keyframes() entry, carried to Create as keyframes.
    """
    if not inventory or record.get("kind") != "room":
        return None
    room_id = record["metadata"].get("id")
    room = inventory.get("rooms", {}).get(str(room_id))
    checksum = record["metadata"].get("source_sha256")
    if not room or not checksum:
        return None
    states = states or {}
    components = []
    for item in room["objects"]:
        if not item["has_image"] or item["role"] not in CATEGORIES:
            continue
        state = min(max(1, int(states.get(item["object"], 1))), max(1, item["image_states"]))
        label = item["name"] or f"Scenery piece {item['object']}"
        if item["image_states"] > 1:
            label += f" · state {state} of {item['image_states']}"
        if item.get("flat_fill"):
            label += " · flat fill (likely placeholder)"
        component = {"object": item["object"], "image": state_tag(state), "position": item["position"],
                     "category": CATEGORIES[item["role"]], "label": label}
        if item.get("image_sha256"):
            component["sha256"] = item["image_sha256"]
        if keyframes and item["object"] in keyframes:
            suggestion = keyframes[item["object"]]
            component["keyframes"] = [[time, state] for time, state in suggestion["keyframes"]]
            component["repeat_ms"] = suggestion.get("repeat_ms")
            duration = animated_duration(keyframes)
            # Only changes inside the preview: one exactly at its end is never compiled, and the
            # compiled package must name every image its timeline lists (MI2 Room 105 object 1138).
            component["timeline"] = [[time, state_tag(state) if state else None] for time, state in
                                     repeated(suggestion["keyframes"], suggestion.get("repeat_ms"), duration)
                                     if time < duration]
            if component["timeline"] and component["timeline"][0][0] == 0 and component["timeline"][0][1]:
                # The sequence replaces the placement image at once; name the image actually compiled.
                component["image"] = component["timeline"][0][1]
            component["label"] += f" · {SEQUENCE_LABEL}"
        components.append(component)
    if not components:
        return None
    if draw_order == "scripts" and keyframes:
        sizes = {item["object"]: item["size"] for item in room["objects"]}
        components, _ = script_draw_order(components, sizes)
    name = room.get("name")
    configuration = {"id": f"objects-{room_id}", "label": "Room objects" + (f" · {name}" if name else ""),
            "game": asset.game, "edition": asset.edition, "physical_room": room_id, "logical_room": room_id,
            "room_sha256": checksum, "components": components, "generated": "room-object-kit"}
    if keyframes:
        configuration["duration_ms"] = animated_duration(keyframes)
    if asset.game == "monkey":
        # v4 colour cycling (CC block): every cycle steps together each 90 ms, the cadence
        # the C4/C9 reviews authored for MI1 rooms. Rooms without cycles drop it when compiled.
        configuration["palette_cycle"] = dict(V4_CYCLE_TIMING)
        configuration.setdefault("duration_ms", ANIMATED_DURATION_MS)
    if camera:
        configuration["camera_view"] = camera
    if actors:
        configuration["actors"] = [{key: actor[key] for key in
                                    ("id", "actor", "costume", "position", "facing", "animation", "stand", "init",
                                     "label", "conditional", "gestures", "elevation", "ignore_boxes", "z_plane",
                                     "routine", "routine_step_ms") if key in actor} for actor in actors]
        configuration.setdefault("duration_ms", ANIMATED_DURATION_MS)
    return configuration


def hidden_by_default(inventory, room_id):
    """Entity names of likely placeholders and solid covers that a kit starts with hidden."""
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    return {f"room-object-{item['object']}" for item in room.get("objects", ())
            if item.get("flat_fill") or item.get("solid")}


def shared_boxes(inventory, room_id):
    """Groups of image objects drawn in exactly the same box: alternatives the engine swaps.

    drawObject sets every other object with the same position and size to state 0 (ScummVM
    o5_drawObject), so only one member of a group is ever shown at a time.
    """
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    groups = {}
    for item in room.get("objects", ()):
        if item["has_image"] and item.get("size"):
            groups.setdefault((tuple(item["position"]), tuple(item["size"])), []).append(item)
    return [sorted(group, key=lambda item: item["object"]) for group in groups.values() if len(group) > 1]


def typical_arrangement(inventory, room_id, entered=None):
    """(states, hidden objects) for the default kit view.

    Entry-script states apply where the script settles them; otherwise each object shows its
    first state. Solid covers and placeholders are hidden, and only one object per shared box is
    shown: the one the entry script turns on, else the lowest-numbered visible member.
    """
    entered = entered or {}
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    by_number = {item["object"]: item for item in room.get("objects", ()) if item["has_image"]}
    states, hidden = {}, set()
    for number, item in by_number.items():
        if item.get("flat_fill") or item.get("solid"):
            hidden.add(number)
        if number in entered:
            state = entered[number]["state"]
            if state <= 0:
                hidden.add(number)
            elif state <= max(1, item["image_states"]):
                states[number] = state
                hidden.discard(number)
    for group in shared_boxes(inventory, room_id):
        numbers = [item["object"] for item in group]
        chosen = next((n for n in numbers if n in states), None)
        chosen = chosen or next((n for n in numbers if n not in hidden), None)
        hidden.update(n for n in numbers if n != chosen)
    # Objects sharing a real name are one set (MI1 Room 70: three "ghost ship" patches that
    # together erase the ship painted in the background). Showing only some of them cuts the
    # picture up, so if any is hidden, all are, unless the entry script turns one on.
    for members in named_sets(by_number).values():
        if any(n in hidden for n in members):
            hidden.update(n for n in members if n not in states)
    return states, hidden


GENERIC_NAME = re.compile(r"^(scenery piece|object|unnamed)\b|^$", re.IGNORECASE)


def named_sets(by_number):
    """name -> objects, for names given to more than one imaged object."""
    sets = {}
    for number, item in by_number.items():
        name = (item.get("name") or "").strip()
        if not GENERIC_NAME.search(name):
            sets.setdefault(name.casefold(), []).append(number)
    return {name: numbers for name, numbers in sets.items() if len(numbers) > 1}


def multi_state_objects(inventory, room_id):
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    return [item for item in room.get("objects", ()) if item["has_image"] and item["image_states"] > 1]


def click_areas(inventory, room_id):
    """Interactive rectangles (decoded CDHD box) of a room: (x, y, width, height, label)."""
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    boxes = []
    for item in room.get("objects", ()):
        if item["role"] not in ("object", "click_area", "hotspot") or not item.get("size"):
            continue
        width, height = item["size"]
        if width <= 0 or height <= 0:
            continue
        label = item["name"] or (f"hotspot {item['object']}" if item["role"] == "hotspot" else f"object {item['object']}")
        boxes.append((item["position"][0], item["position"][1], width, height, label))
    return boxes


# Pause between two passes of a counted loop that a caller starts with one argument at a time
# (Room 28 local 210 waits 24-42 jiffies; the midpoint is used). AUTHORED.
TURN_GAP_MS = 550
TURN_LABEL = "takes turns in argument order; the game picks at random (AUTHORED order and gap)"
REST_LABEL = ("between passes it rests on the piece the pass ends on: drawObject leaves that piece in "
              "state 1 and its same-box siblings in state 0 (SCRIPT-STATIC ALIGNED, ScummVM o5_drawObject)")
NO_BRANCH_EVIDENCE = ("class test not in this evidence file (rebuild object-states); "
                      "the unconditional pass is used (AUTHORED choice)")
CLASS_TEST = re.compile(r"classOfIs\(\s*(?P<var>[A-Za-z_]+\[\d+\])\s*,\s*\[(?P<classes>[\d,\s]+)\]\s*\)")


def _binding(run):
    return json.dumps(run.get("binding") or {}, sort_keys=True)


def _usable(run, images):
    obj = run.get("object")
    return isinstance(obj, int) and obj in images and all(0 <= step["state"] <= max(1, images[obj]) for step in run["steps"])


def class_of_is(classes, tests):
    """SCUMM classOfIs: every listed class must be set (value with bit 7) or clear (without).
    `classes` is the object's class bit field from the index (class n is bit n-1)."""
    for value in tests:
        number, wanted = value & 0x7F, bool(value & 0x80)
        if number and bool(classes >> (number - 1) & 1) != wanted:
            return False
    return True


def class_branch(run, classes):
    """True/False when the branch that started this pass can be decided from the index classes
    (ARCHIVE DECODED), None when the evidence does not record it or the object is not known.

    The caller's call-path step lists the conditions it was started under (``under``) and which
    caller variables it passed (``argument_names``); a ``classOfIs(var, [...])`` test on a passed
    variable is evaluated with the run's bound argument. A script could change classes at runtime;
    only the index value is used."""
    step = (run.get("call_path") or [{}])[-1]
    if not isinstance(step, dict) or "under" not in step:
        return None
    names = step.get("argument_names") or []
    decided = None
    for condition in step["under"]:
        match = CLASS_TEST.search(condition.get("condition", ""))
        if not match or match["var"] not in names:
            continue
        value = (run.get("binding") or {}).get(f"Local[{names.index(match['var'])}]")
        if not isinstance(value, int) or classes.get(value) is None:
            return None
        holds = class_of_is(classes[value], [int(item) for item in match["classes"].split(",") if item.strip()])
        # "unless (X) goto": the jump is taken when X is false.
        passes = holds if condition.get("jump") == "not_taken" else not holds
        if not passes:
            return False
        decided = True
    return decided


def _caller(run):
    step = (run.get("call_path") or [{}])[-1]
    return step.get("called_from") if isinstance(step, dict) else None


def _variant(run):
    """The unevaluated conditions a pass was unrolled under (its branch), without wait loops."""
    return json.dumps([[item.get("offset"), item.get("jump")] for item in run.get("assumptions") or ()
                       if not item.get("wait_loop")])


def choose_passes(runs, classes):
    """(runs, notes): one script per caller and argument binding.

    A caller that starts one of several scripts for the same argument (MI1 Room 28 local 210:
    209 when the group has class 6, else 208) is resolved with the index classes when the
    evidence records the branch; otherwise the script whose passes need no unevaluated condition
    is used and the choice is labelled."""
    notes, groups = {}, {}
    kept = []
    for run in runs:
        decided = class_branch(run, classes)
        if decided is False:
            continue
        kept.append(run)
        if run.get("origin") == "counted-loop" and _caller(run):
            groups.setdefault((_caller(run), _binding(run)), {}).setdefault(run["script"], []).append(
                (run, decided))
    chosen = {}
    for key, scripts in groups.items():
        if len(scripts) == 1:
            chosen[key] = next(iter(scripts))
            continue
        decided = [script for script, rows in scripts.items() if any(flag for _, flag in rows)]
        if len(decided) == 1:
            chosen[key] = decided[0]
            continue
        plain = [script for script, rows in scripts.items() if all(_variant(run) == "[]" for run, _ in rows)]
        chosen[key] = plain[0] if plain else next(iter(scripts))
        notes[key] = NO_BRANCH_EVIDENCE
    out = []
    for run in kept:
        key = (_caller(run), _binding(run))
        if key in chosen and chosen[key] != run["script"]:
            continue
        if key in notes:
            run = dict(run, branch_note=notes[key])
        out.append(run)
    return out


# Pause before a restarted one-shot plays again (AUTHORED; the game's timing comes from dialogue).
RESTART_GAP_MS = 3000


def suggested_keyframes(runs, inventory, room_id, restarted=None, *, document=None):
    """object id -> (keyframes, description) for image objects with a script-backed sequence.

    `runs` are evidence-file sequences for the room. The first run per object whose states all
    have decoded images (or are 0, hidden) is used; identical runs from other blocks are skipped.

    Counted-loop runs that one caller starts with one argument binding at a time (a script that
    picks a pirate at random and plays its flipbook) are scheduled in turns: binding k starts at
    k * (pass + gap), and the round repeats. When the caller chooses between scripts for a binding
    (MI1 Room 28 local 210: 209 for groups with class 6, else 208), choose_passes() picks one per
    binding. A script whose pass has several branches (209: forward when the first piece shows,
    else backward) plays them in successive rounds. After a pass the last piece drawn stays (the
    rest pose), as drawObject leaves it.
    """
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    images = {item["object"]: item["image_states"] for item in room.get("objects", ())
              if item["has_image"] and item["role"] in CATEGORIES}
    classes = {item["object"]: item.get("initial_class") for item in room.get("objects", ())}
    randoms = [run for run in runs or () if run.get("origin") == "random-loop"]
    runs = choose_passes([run for run in runs or () if run.get("origin") != "random-loop" and _usable(run, images)],
                         classes)
    turns = {}
    for run in runs:
        if run.get("origin") == "counted-loop" and not run.get("repeats"):
            bindings = turns.setdefault(_caller(run) or run["script"], [])
            if _binding(run) not in bindings:
                bindings.append(_binding(run))
    # Argument order (the game picks at random): MI1 Room 28 groups 341, 344, ... 365.
    turns = {caller: sorted(bindings, key=lambda key: [(name, str(value)) for name, value in
                                                     sorted(json.loads(key).items())])
             for caller, bindings in turns.items() if len(bindings) > 1}
    chosen = {}
    for run in runs:
        obj = run["object"]
        if obj in chosen:
            continue
        states = [step["state"] for step in run["steps"]]
        frames = list(zip(run["times_ms"], states))
        caller = _caller(run) or run["script"]
        bindings = turns.get(caller) if run.get("origin") == "counted-loop" and not run.get("repeats") else None
        if bindings:
            mates = [other for other in runs if other.get("origin") == "counted-loop" and not other.get("repeats")
                     and (_caller(other) or other["script"]) == caller]
            turn = max(other["block_ms"] for other in mates) + TURN_GAP_MS
            # Branch variants per binding (209: forward, backward), in evidence order.
            variants = {}
            for other in mates:
                names = variants.setdefault(_binding(other), [])
                if _variant(other) not in names:
                    names.append(_variant(other))
            rounds = 1
            for names in variants.values():
                rounds = rounds * len(names) // gcd(rounds, len(names))
            frames = []
            for round_number in range(rounds):
                for index, key in enumerate(bindings):
                    names = variants[key]
                    wanted = names[round_number % len(names)]
                    other = next((item for item in mates if item["object"] == obj and _binding(item) == key
                                  and _variant(item) == wanted), None)
                    if other is None:
                        continue
                    at = (round_number * len(bindings) + index) * turn
                    frames += [(at + time, step["state"]) for time, step in zip(other["times_ms"], other["steps"])]
            frames.sort(key=lambda frame: frame[0])
            scripts = sorted({other["script"] for other in mates})
            description = (f"{run['script']} · {len(bindings)} argument bindings"
                           + (f" across {', '.join(scripts)}" if len(scripts) > 1 else "")
                           + f", {run['block_ms']} ms each"
                           + (f", {rounds} rounds (branches alternate)" if rounds > 1 else "")
                           + f" · {TURN_LABEL} · {REST_LABEL}")
            if run.get("branch_note"):
                description += f" · {run['branch_note']}"
            chosen[obj] = {"keyframes": frames, "repeat_ms": rounds * len(bindings) * turn,
                           "description": description, "script": run["script"],
                           "timing_evidence": run.get("timing_evidence", []), "origin": "counted-loop",
                           "assumptions": run.get("assumptions", [])}
            continue
        description = (" → ".join(str(state) for state in states)
                       + f" over {run['times_ms'][-1]} ms · {run['script']}"
                       + (f" · repeats every {run['block_ms']} ms" if run.get("repeats") else ""))
        if run.get("origin") == "counted-loop":
            description += " · counted loop"
        if run.get("branch_note"):
            description += f" · {run['branch_note']}"
        repeat_ms = run["block_ms"] if run.get("repeats") else None
        sites = (restarted or {}).get(run["script"])
        if repeat_ms is None and sites:
            repeat_ms = max(run["block_ms"], run["times_ms"][-1]) + RESTART_GAP_MS
            description += (f" · started from {sites} places, repeated every {repeat_ms} ms "
                            "(pause AUTHORED)")
        chosen[obj] = {"keyframes": frames, "repeat_ms": repeat_ms, "script": run["script"],
                       "description": description, "timing_evidence": run.get("timing_evidence", []),
                       "origin": run.get("origin", "straight-line"), "assumptions": run.get("assumptions", [])}
    for run in randoms:
        for obj, entry in random_flipbook(run, images).items():
            chosen.setdefault(obj, entry)
    return chosen


RANDOM_PREVIEW_MS = 12000
RANDOM_LABEL = ("the game picks a random piece each pass (getRandomNr); the order shown is one fixed "
                "draw (AUTHORED), the pass length is from the script")


def random_flipbook(run, images):
    """object id -> keyframe entry for a loop that draws a random one of `objects` every pass
    (MI1 Room 28 local 200: the fire, 325-327, one frame each). Pieces without an image (or object
    0) draw nothing, so every piece is hidden for that pass."""
    from random import Random

    period = max(1, int(run["period_ms"]))
    members = [obj for obj in run["objects"] if obj in images]
    if len(members) < 2:
        return {}
    passes = max(2, -(-RANDOM_PREVIEW_MS // period))
    generator = Random(f"{run['script']}:{run['offset']}")
    picks = [generator.choice(run["objects"]) for _ in range(passes)]
    description = (f"{run['script']} · random one of {len(run['objects'])} pieces ({run['source']}) every "
                   f"{period} ms · {RANDOM_LABEL}")
    out = {}
    for obj in members:
        frames, last = [], None
        for index, pick in enumerate(picks):
            state = 1 if pick == obj else 0
            if state != last:
                frames.append((index * period, state))
                last = state
        out[obj] = {"keyframes": frames, "repeat_ms": passes * period, "description": description,
                    "script": run["script"], "timing_evidence": run.get("timing_evidence", []),
                    "origin": "random-loop", "assumptions": []}
    return out


def animated_duration(keyframes):
    """Preview length: 12 s, or long enough for one full round of the longest repeat (at most 30 s)."""
    longest = max((entry.get("repeat_ms") or 0 for entry in (keyframes or {}).values()), default=0)
    return min(max(ANIMATED_DURATION_MS, longest), 30000)


def repeated(keyframes, repeat_ms, duration):
    """Keyframes, repeated every repeat_ms while they fit inside duration."""
    out = [(time, state) for time, state in keyframes if time <= duration]
    if not repeat_ms or repeat_ms <= keyframes[-1][0]:
        return out
    cycle = 1
    while True:
        shifted = [(time + cycle * repeat_ms, state) for time, state in keyframes]
        fitting = [frame for frame in shifted if frame[0] <= duration]
        out += fitting
        if len(fitting) < len(shifted) or cycle >= 500:
            return out
        cycle += 1


V4_CYCLE_TIMING = {"tick_ms": 90, "counter_delta": 1}  # AUTHORED cadence (C4/C9 reviews)

# Preview length for animated kits: long enough for several cycles of typical script loops.
ANIMATED_DURATION_MS = 12000
ACTOR_TICK_MS = 100  # the costume previews' tick (6 jiffies, RUNTIME OBSERVED in Room 7)
FACINGS = (0, 90, 180, 270)


def _facing(direction):
    return min(FACINGS, key=lambda facing: min(abs(direction - facing) % 360, 360 - abs(direction - facing) % 360))


def guarded_actor(event):
    """The actor number, also when the operand is a variable the enclosing branch pins with
    ``var == N`` (MI1 Room 53 local 201: a loop over Local[0] = 3..7 dresses each actor in an
    if/else-if chain on Local[0])."""
    number = event.get("actor")
    if isinstance(number, int) or not isinstance(number, dict) or number.get("indexed"):
        return number
    for guard in reversed(event.get("guard") or ()):
        if (guard.get("variable") == number.get("variable") and guard.get("test") == "=="
                and guard.get("branch") == "then" and isinstance(guard.get("value"), int)):
            return guard["value"]
    return number


def room_actors(context, room_id, inventory=None):
    """Actors the room's entry script (and the locals it starts) put in this room.

    Ops are replayed in evidence order per constant actor number: costume and name from actorOps,
    room from putActorInRoom, position from putActor / putActorAtObject, facing and animation from
    animateActor. The first script that puts an actor in this room decides its placement; later
    scripts (often the ones that walk it off or remove it) are not replayed for that actor. Only
    actors with a costume and a position in this room are returned.
    """
    objects = {item["object"]: item for room in (inventory or {}).get("rooms", {}).values()
               for item in room["objects"]}
    actors, order = {}, []
    for event in (context or {}).get("actors", ()):
        number = guarded_actor(event)
        if not isinstance(number, int):
            continue
        actor = actors.setdefault(number, {"actor": number, "conditional": False, "scripts": []})
        if number not in order:
            order.append(number)
        if actor.get("placed_by") not in (None, event["script"]) or actor.get("left"):
            # A placing script may leave the costume to another one (MI1 Room 29: local 200 puts
            # actor 4 down, local 205 gives it the cauldron, costume 30).
            if (event["operation"] == "actorOps" and isinstance(event.get("costume"), int)
                    and "costume" not in actor and not actor.get("left")):
                actor["costume"], actor["costume_by"] = event["costume"], event["script"]
                if isinstance(event.get("elevation"), int):
                    actor["elevation"] = event["elevation"]
            elif (event["operation"] == "actorOps" and isinstance(event.get("elevation"), int)
                  and event["script"] == actor.get("costume_by")):
                actor["elevation"] = event["elevation"]
            elif (event["operation"] == "putActorInRoom" and event.get("room") == 0
                  and event["script"] == actor.get("costume_by")):
                # The script that dressed the actor parks it in room 0 until the placing script
                # shows it (MI1 Room 29 local 205: the cauldron contents, costume 30, wait for
                # local 200 to put actor 4 in the room). Preparation, not removal.
                pass
            elif (event["operation"] == "putActorInRoom" and actor.get("placed_by")
                  and event.get("room") != room_id and "removed_by" not in actor):
                actor["removed_by"] = event["script"]  # another script takes it out again
            continue
        actor["conditional"] |= bool(event.get("conditional"))
        if event["script"] not in actor["scripts"]:
            actor["scripts"].append(event["script"])
        operation = event["operation"]
        costume = event.get("costume") if operation == "actorOps" else None
        if costume is None and "costume" not in actor:
            costume = (event.get("costume_in_script") or {}).get("costume")
        if isinstance(costume, int):
            if actor.get("placed_by") and actor.get("costume") not in (None, costume):
                # A new costume after placement starts another moment of the scene (MI1 Room 28
                # local 205: the cook at the table in costume 37, then costume 26); keep the first.
                actor["left"] = True
                continue
            actor["costume"] = costume
        if operation == "actorOps":
            if isinstance(event.get("elevation"), int):
                actor["elevation"] = event["elevation"]
            if event.get("name"):
                actor["name"] = event["name"]
            if isinstance(event.get("stand_frame"), int):
                actor["stand_frame"] = event["stand_frame"]
            if isinstance(event.get("init_frame"), int):
                actor["init_frame"] = event["init_frame"]
        elif operation == "putActorInRoom":
            if event.get("room") == room_id:
                actor["in_room"], actor["placed_by"] = True, event["script"]
            elif actor.get("placed_by"):
                actor["left"] = True  # the placing script removes it again; keep the placement
            else:
                actor["in_room"] = False
        elif operation == "putActor" and isinstance(event.get("x"), int) and isinstance(event.get("y"), int):
            actor["position"] = (event["x"], event["y"])
            if event.get("room_basis") and not actor.get("placed_by"):
                # External records carry the room in room_basis rather than a putActorInRoom.
                actor["in_room"], actor["placed_by"] = True, event["script"]
        elif operation == "putActorAtObject" and isinstance(event.get("object"), int) and event["object"] in objects:
            item = objects[event["object"]]
            actor["position"] = tuple(item.get("walk_position") or item["position"])
        elif operation == "animateActor":
            command = event.get("animation_command") or {}
            if command.get("command") in ("set_direction", "turn_to_direction") and "direction" in command:
                actor["facing"] = _facing(command["direction"])
            elif command.get("command") == "start_animation" and isinstance(command.get("frame"), int):
                actor["animation"] = command["frame"]
    for walk in (context or {}).get("walk_destinations", ()):
        actor = actors.get(walk.get("actor")) if isinstance(walk.get("actor"), int) else None
        if (actor is None or walk.get("script") != actor.get("placed_by") or not walk.get("last_in_script")):
            continue
        if isinstance(walk.get("x"), int) and isinstance(walk.get("y"), int):
            settled = (walk["x"], walk["y"])
        elif isinstance(walk.get("object"), int) and walk["object"] in objects \
                and objects[walk["object"]].get("walk_position"):
            settled = tuple(objects[walk["object"]]["walk_position"])
        else:
            continue
        # Where the placing script's last walk leaves the actor (its settled position).
        actor["start"], actor["position"] = actor.get("position"), settled
    placed, spots = [], set()
    for number in order:
        actor = actors[number]
        if not actor.get("in_room") or "costume" not in actor or "position" not in actor:
            continue
        stand = actor.get("stand_frame", 3)
        animation = actor.get("animation", stand)
        label = (actor.get("name") or f"Actor {number}") + f" · costume {actor['costume']}"
        if actor["conditional"]:
            label += " · conditional"
        if actor.get("start"):
            label += f" · walks from {tuple(actor['start'])}"
        if actor.get("removed_by"):
            label += f" · removed by {actor['removed_by']}, hidden"
        spot = tuple(actor["position"])
        offscreen = spot[0] < 0 or spot[1] < 0
        if offscreen:
            label += " · off-screen, hidden"
        shared = spot in spots and spot != (0, 0) and not offscreen
        if not offscreen:
            spots.add(spot)
        if shared:
            label += " · shares a spot, hidden"
        placed.append({"id": f"room-actor-{number}", "actor": number, "costume": actor["costume"],
                       "name": actor.get("name"), "position": list(actor["position"]),
                       "facing": actor.get("facing", 180), "animation": animation, "stand": stand,
                       "init": actor.get("init_frame", 1),
                       **({"elevation": actor["elevation"]} if actor.get("elevation") else {}),
                       "conditional": actor["conditional"], "scripts": actor["scripts"], "label": label,
                       # Actors parked at the origin are usually off-screen helpers.
                       "hidden": tuple(actor["position"]) == (0, 0) or shared or offscreen
                                 or bool(actor.get("removed_by"))})
    return placed

