"""Room object kits: every decoded image object of a room, placed at its stored position.

A kit is an ordinary room configuration, so Explore's assembled mode, its layer toggles and the
shared scene compiler all apply. Positions, images and states are decoded from the archive;
which objects the game shows at a given moment is NOT established, so every object is shown in
its first state except likely placeholders, which start hidden.
"""

KIT_ROLE = "room_configuration_objects"
CATEGORIES = {"object": "Interactive scenery", "scenery": "Decorative scenery"}


def state_tag(state):
    """SCUMM image tags count in hexadecimal: state 10 is IM0A, state 16 is IM10."""
    return f"IM{state:02X}"


ARRANGEMENTS = {"first": "First state (decoded default)",
                "entered": "As entered (script-backed · SCRIPT-STATIC ALIGNED)"}
SEQUENCE_LABEL = "suggested sequence (script-backed, timing partly AUTHORED)"


def kit_configuration(asset, record, inventory, states=None, keyframes=None):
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
            component["label"] += f" · {SEQUENCE_LABEL}"
        components.append(component)
    if not components:
        return None
    name = room.get("name")
    return {"id": f"objects-{room_id}", "label": "Room objects" + (f" · {name}" if name else ""),
            "game": asset.game, "edition": asset.edition, "physical_room": room_id, "logical_room": room_id,
            "room_sha256": checksum, "components": components, "generated": "room-object-kit"}


def hidden_by_default(inventory, room_id):
    """Entity names of likely placeholders that a kit starts with hidden."""
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    return {f"room-object-{item['object']}" for item in room.get("objects", ()) if item.get("flat_fill")}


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


def suggested_keyframes(runs, inventory, room_id):
    """object id -> (keyframes, description) for image objects with a script-backed sequence.

    `runs` are evidence-file sequences for the room. The first run per object whose states all
    have decoded images (or are 0, hidden) is used; identical runs from other blocks are skipped.
    """
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    images = {item["object"]: item["image_states"] for item in room.get("objects", ())
              if item["has_image"] and item["role"] in CATEGORIES}
    chosen = {}
    for run in runs or ():
        obj = run.get("object")
        if obj not in images or obj in chosen:
            continue
        states = [step["state"] for step in run["steps"]]
        if any(not 0 <= state <= max(1, images[obj]) for state in states):
            continue
        frames = list(zip(run["times_ms"], states))
        description = (" → ".join(str(state) for state in states)
                       + f" over {run['times_ms'][-1]} ms · {run['script']}"
                       + (f" · repeats every {run['block_ms']} ms" if run.get("repeats") else ""))
        chosen[obj] = {"keyframes": frames, "repeat_ms": run["block_ms"] if run.get("repeats") else None,
                       "description": description, "timing_evidence": run.get("timing_evidence", [])}
    return chosen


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
