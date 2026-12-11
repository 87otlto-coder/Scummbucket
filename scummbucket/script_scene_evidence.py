"""Actors, verbs, object verb handlers and room context from descumm-verified script events.

Input rows come from ``object_states.disassemble``: every event sits at a descumm instruction
start whose opcode byte matches the original bytes, its operands were decoded from the
original bytes between that start and the next one, and ``text_agrees`` says whether the
constants (and plain strings) equal what descumm printed. Only events that pass both are used
here; the rest are counted, never silently dropped.

Evidence labels:

* SCRIPT-STATIC ALIGNED: an instruction as above. A variable operand resolved from a
  constant assignment earlier in the same straight-line block is ``resolved_variable``.
* "same_instruction" links (a name given in the same actorOps as a costume) are read from
  one instruction. "same_script_order" links (a later instruction of the same script that
  addresses the same actor operand) are static order only: branches, other scripts and
  runtime values can break them.
* Nothing here says that a branch runs, which game state the player is in, or that the
  engine shows what the static reading suggests. None of it is RUNTIME OBSERVED.
"""

from collections import Counter, defaultdict

from .script_relationships import animation_command

ACTOR_FIELDS = ("costume", "name", "talk_color", "init_frame", "walk_frame", "stand_frame", "talk_frames",
                "width", "scale", "elevation", "palette", "walk_speed", "sound", "animation_speed",
                "always_zclip", "shadow", "animation")
FLAG_SUBOPS = ("init", "animation_default", "never_zclip", "ignore_boxes", "follow_boxes")


def verified(event):
    return bool(event.get("text_agrees")) and "decode_error" not in event


def segments(events):
    from .object_states import segments as split

    return split(events)


def unconditional(events):
    from .object_states import unconditional_offsets

    return unconditional_offsets(events)


def resolve(operand, block, index):
    from .object_states import resolve as resolve_operand

    return resolve_operand(operand, block, index)


def describe(operand):
    """Compact operand: a number, or a dict naming the variable (or string)."""
    if operand is None:
        return None
    mode = operand["mode"]
    if mode in ("constant", "implied"):
        return operand["value"]
    if mode == "resolved_variable":
        return {"value": operand["value"], "variable": operand["variable"], "how": "resolved_variable"}
    if mode == "string":
        return operand["value"] if not operand["escapes"] else {"text": operand["value"], "escapes": True}
    return {"variable": operand.get("variable"), "indexed": bool(operand.get("indexed"))}


def number(operand):
    if operand is None:
        return None
    if operand["mode"] in ("constant", "implied", "resolved_variable"):
        return operand["value"]
    return None


def actor_key(operand):
    """Same-script identity of an actor operand: a number or a named variable."""
    value = number(operand)
    if value is not None:
        return value
    return operand.get("variable") if operand.get("mode") == "variable" else None


def label_of(key):
    return key if isinstance(key, int) else {"variable": key}


def resolved_events(row):
    """Verified events of a script with actor/sound/object variables resolved per block, in order."""
    out = []
    for block in segments(row["events"]):
        for index, event in enumerate(block):
            if not verified(event) and event["kind"] not in ("timing", "control"):
                continue
            operands = event.get("operands")
            if isinstance(operands, dict):
                operands = {key: (value if key == "classes" or not isinstance(value, dict)
                                  else resolve(value, block, index)) for key, value in operands.items()}
                event = dict(event, operands=operands)
            out.append(event)
    return out


# -- actors -----------------------------------------------------------------------------------------

def actor_record(event):
    """One ordered actor setup record from a verified actor event."""
    operands = event.get("operands", {})
    record = {"offset": event["offset"], "operation": event["operation"], "actor": describe(operands.get("actor"))}
    if event["operation"] == "actorOps":
        flags = []
        for sub in event["subops"]:
            values = [describe(operand) for operand in sub["operands"]]
            if sub["key"] in FLAG_SUBOPS:
                flags.append(sub["key"])
            elif sub["key"] == "palette":
                record.setdefault("palette", []).append(values)
            elif sub["key"] in ("talk_frames", "walk_speed", "scale", "animation"):
                record[sub["key"]] = values
            elif sub["key"] != "dummy":
                record[sub["key"]] = values[0] if values else None
        if flags:
            record["flags"] = flags
        record["subops"] = [sub["name"] for sub in event["subops"]]
        if event.get("string_agrees") is not None:
            record["name_text_agrees"] = event["string_agrees"]
    else:
        for key, operand in operands.items():
            if key != "actor":
                record[key] = describe(operand)
        if event["operation"] == "animateActor":
            value = number(operands.get("animation"))
            if value is not None:
                record["animation_command"] = animation_command(value)
    return record


def actor_setups(rows):
    """Per script, ordered actor records; each knows the costume set earlier for that actor."""
    setups = []
    for row in rows:
        if row["status"] != "verified":
            continue
        sure = unconditional(row["events"])
        records, current = [], {}
        for event in resolved_events(row):
            if event["kind"] != "actor":
                continue
            record = actor_record(event)
            record["conditional"] = event["offset"] not in sure
            key = actor_key(event["operands"].get("actor", {})) if "operands" in event else None
            costume = record.get("costume")
            if key is not None and isinstance(costume, int):
                current[key] = {"costume": costume, "offset": event["offset"]}
            elif key is not None and key in current and costume is None:
                record["costume_in_script"] = dict(current[key], link="same_script_order")
            elif key is not None and costume is not None:
                current.pop(key, None)  # a variable costume ends what this script says
            records.append(record)
        if records:
            setups.append({"script": row["label"], "kind": row["kind"], "room": row.get("room"),
                           "evidence": "SCRIPT-STATIC ALIGNED", "records": records})
    return setups


def _source(setup, record, link, **extra):
    return {"script": setup["script"], "room": setup["room"], "offset": record["offset"],
            "actor": record["actor"], "link": link, "conditional": record["conditional"], **extra}


def costume_summaries(setups, room_names=None):
    """Per costume: names, rooms, positions, talk colours and frames linked to it."""
    room_names = room_names or {}
    costumes = defaultdict(lambda: {"set_by": [], "names": [], "rooms": [], "positions": [], "talk_colors": [],
                                    "frames": [], "actors": set()})
    for setup in setups:
        in_room = {}
        for record in setup["records"]:
            costume, link = record.get("costume"), "same_instruction"
            if not isinstance(costume, int):
                costume, link = (record.get("costume_in_script") or {}).get("costume"), "same_script_order"
            actor = record["actor"]
            key = actor if isinstance(actor, int) else (actor or {}).get("variable")
            if record["operation"] == "putActorInRoom" and isinstance(record.get("room"), int):
                in_room[key] = record["room"]
            if costume is None:
                continue
            entry = costumes[costume]
            entry["actors"].add(key if isinstance(key, int) else f"{key}")
            if isinstance(record.get("costume"), int):
                entry["set_by"].append(_source(setup, record, "set"))
            if "name" in record:
                entry["names"].append(_source(setup, record, link, name=record["name"]))
            if "talk_color" in record:
                entry["talk_colors"].append(_source(setup, record, link, value=record["talk_color"]))
            frames = {field: record[field] for field in ("init_frame", "walk_frame", "stand_frame", "talk_frames")
                      if field in record}
            if frames:
                entry["frames"].append(_source(setup, record, link, **frames))
            if record["operation"] == "putActorInRoom":
                room = record.get("room")
                entry["rooms"].append(_source(setup, record, link, room_id=room,
                                              room_name=room_names.get(room) if isinstance(room, int) else None))
            if record["operation"] == "putActor":
                entry["positions"].append(_source(setup, record, link, x=record.get("x"), y=record.get("y"),
                                                  room_id=in_room.get(key), script_room=setup["room"]))
    out = {}
    for costume, entry in sorted(costumes.items()):
        names = [ref["name"] for ref in entry["names"] if isinstance(ref["name"], str)]
        out[str(costume)] = dict(entry, actors=sorted(entry["actors"], key=str),
                                 distinct_names=sorted(set(names)),
                                 distinct_rooms=sorted({ref["room_id"] for ref in entry["rooms"]
                                                        if isinstance(ref["room_id"], int)}))
    return out


def actor_summaries(setups):
    """Per constant actor number: names, costumes and talk colours given in any script."""
    actors = defaultdict(lambda: {"names": Counter(), "costumes": Counter(), "talk_colors": Counter(), "scripts": set()})
    for setup in setups:
        for record in setup["records"]:
            if not isinstance(record["actor"], int):
                continue
            entry = actors[record["actor"]]
            entry["scripts"].add(setup["script"])
            if isinstance(record.get("name"), str):
                entry["names"][record["name"]] += 1
            if isinstance(record.get("costume"), int):
                entry["costumes"][record["costume"]] += 1
            if isinstance(record.get("talk_color"), int):
                entry["talk_colors"][record["talk_color"]] += 1
    return {str(actor): {"names": dict(entry["names"]), "costumes": {str(k): v for k, v in sorted(entry["costumes"].items())},
                         "talk_colors": {str(k): v for k, v in sorted(entry["talk_colors"].items())},
                         "scripts": len(entry["scripts"])}
            for actor, entry in sorted(actors.items())}


# -- verbs ------------------------------------------------------------------------------------------

def key_char(code):
    return chr(code) if isinstance(code, int) and 0x20 <= code < 0x7F else None


def verb_table(rows):
    """Verb id -> names, keys, positions and role from verified verbOps with a known verb id."""
    verbs = defaultdict(lambda: {"definitions": []})
    variable_ids = 0
    for row in rows:
        if row["status"] != "verified":
            continue
        sure = unconditional(row["events"])
        for event in resolved_events(row):
            if event["kind"] != "verb":
                continue
            verb = number(event["operands"]["verb"])
            if verb is None:
                variable_ids += 1
                continue
            definition = {"script": row["label"], "kind": row["kind"], "room": row.get("room"),
                          "offset": event["offset"], "conditional": event["offset"] not in sure,
                          "subops": [sub["name"] for sub in event["subops"]]}
            for sub in event["subops"]:
                values = [describe(operand) for operand in sub["operands"]]
                if sub["key"] == "name":
                    operand = sub["operands"][0]
                    definition["name"] = operand["value"] if not operand["escapes"] else None
                    definition["name_raw"] = operand["value"]
                    definition["name_text_agrees"] = event.get("string_agrees")
                elif sub["key"] in ("position", "object_image"):
                    definition[sub["key"]] = values
                elif len(values) == 1:
                    definition[sub["key"]] = values[0]
                elif not values:
                    definition[sub["key"]] = True
            if isinstance(definition.get("key"), int):
                definition["key_char"] = key_char(definition["key"])
            verbs[verb]["definitions"].append(definition)
    table = {}
    for verb, entry in sorted(verbs.items()):
        definitions = entry["definitions"]
        created = [item for item in definitions if item.get("new")]
        placed = [item for item in created
                  if all(isinstance(value, int) for value in item.get("position", [None]))
                  or item.get("object_image")]
        names = [item["name"] for item in definitions if item.get("name") and item.get("name_text_agrees") is not False]
        primary = next((item["name"] for item in placed if item.get("name")), None) \
            or next((item["name"] for item in created if item.get("name")), None)
        if placed:
            role = "interface"
        elif created and any(item.get("name") for item in created):
            role = "sentence_word"
        else:
            role = "other"
        keys = sorted({item["key"] for item in definitions if isinstance(item.get("key"), int)})
        table[str(verb)] = {
            "name": primary, "names": sorted(set(names), key=names.index), "role": role,
            "interface": role == "interface",
            "keys": [{"code": code, "char": key_char(code)} for code in keys],
            "positions": [item["position"] for item in placed if "position" in item],
            "object_images": [item["object_image"] for item in definitions if "object_image" in item],
            "definitions": definitions,
        }
    return table, variable_ids


# -- event summaries (handlers and room context) ----------------------------------------------------

def event_summary(event):
    """A compact, ordered record of one verified event."""
    out = {"offset": event["offset"], "kind": event["kind"], "operation": event.get("operation")}
    operands = event.get("operands") or {}
    kind = event["kind"]
    if kind == "object":
        for key, operand in operands.items():
            out[key] = [describe(item) for item in operand] if key == "classes" else describe(operand)
    elif kind == "sound":
        out["sound"] = describe(operands.get("sound"))
    elif kind == "actor":
        out.update({key: value for key, value in actor_record(event).items() if key not in ("offset", "operation")})
    elif kind == "timing":
        for key in ("frames", "jiffies", "variable", "wait"):
            if key in event:
                out[key] = event[key]
    elif kind == "call":
        for key in ("script", "object", "verb"):
            if event.get(key) is not None:
                out[key] = event[key]
        if "operands" in event and "script_operand" in operands and out.get("script") is None:
            out["script"] = describe(operands["script_operand"])
        if event.get("args"):
            out["args"] = [describe(arg) for arg in event["args"]]
    elif kind == "cutscene":
        if event.get("args"):
            out["args"] = [describe(arg) for arg in event["args"]]
    elif kind in ("room", "script"):
        for key, operand in operands.items():
            out[key] = describe(operand)
    elif kind == "control" and event.get("operation") == "goto":
        out["target"] = event["target"]
        out["conditional_jump"] = not event["text"].startswith("goto ")
    return out


HANDLER_KINDS = ("object", "sound", "actor", "timing", "call", "cutscene", "room", "script", "control")


def object_handlers(rows, verbs=None):
    """Per object: verb id -> handler offset and its ordered, verified events."""
    verbs = verbs or {}
    out, counts = {}, Counter()
    for row in rows:
        if row["kind"] != "verb":
            continue
        obj = str(row["object"])
        entry = out.setdefault(f"{row['room']}:{obj}", {"room": row["room"], "object": row["object"],
                                                       "status": row["status"], "handlers": []})
        if row["status"] != "verified":
            entry["reason"] = row.get("reason")
            continue
        events = resolved_events(row)
        all_events = row["events"]
        starts = sorted({item["chunk_offset"] for item in row["verb_entries"]})
        end = max(item["offset"] for item in all_events) + 1 if all_events else 0
        for item in row["verb_entries"]:
            start = item["chunk_offset"]
            stop = next((value for value in starts if value > start), end)
            span = [event for event in all_events if start <= event["offset"] < stop]
            sure = unconditional(span)
            records = []
            outside = []
            for event in events:
                if not start <= event["offset"] < stop or event["kind"] not in HANDLER_KINDS:
                    continue
                record = event_summary(event)
                record["unconditional"] = event["offset"] in sure
                records.append(record)
                if event.get("operation") == "goto" and not start <= event["target"] < stop:
                    outside.append(event["target"])
            excluded = sum(1 for event in span if event["kind"] not in ("timing", "control", "other")
                           and not verified(event))
            verb = item["verb"]
            info = verbs.get(str(verb), {})
            entry["handlers"].append({"verb": verb, "verb_name": info.get("name"),
                                      "default_handler": verb == 0xFF, "offset": start, "end": stop,
                                      "jumps_outside": sorted(set(outside)), "excluded_unverified": excluded,
                                      "events": records})
            counts["handlers"] += 1
            counts["events"] += len(records)
            counts["excluded_unverified"] += excluded
            counts["named_verb" if info.get("name") else "unnamed_verb"] += 1
    return out, dict(counts)


# -- room context -----------------------------------------------------------------------------------

def _yield_offset(events):
    return next((event["offset"] for event in events if event["kind"] == "timing"), None)


def room_context(rows, setups, room_names=None, sound_tables=None):
    """Per room: what the entry script and the room-local scripts it starts do.

    Every event keeps ``conditional`` (not unconditional in its own script, or started by a
    conditional call) and, for started local scripts, ``after_first_yield``.
    """
    room_names = room_names or {}
    sound_tables = sound_tables or {}
    locals_ = {(row["room"], row.get("id")): row for row in rows if row["kind"] == "local" and row["status"] == "verified"}
    by_script = {setup["script"]: {record["offset"]: record for record in setup["records"]} for setup in setups}
    rooms = {}
    for row in rows:
        if row["kind"] != "entry" or row["status"] != "verified":
            continue
        room = row["room"]
        context = {"room_name": room_names.get(room), "entry_script": row["label"], "sound_starts": [],
                   "sound_stops": [], "actors": [], "object_operations": [], "camera": [], "locals_started": [],
                   "globals_started": [], "evidence": "SCRIPT-STATIC ALIGNED"}
        sure = unconditional(row["events"])
        scripts = [(row, False, None)]
        for event in resolved_events(row):
            if event["kind"] != "call" or event["operation"] not in ("startScript", "chainScript"):
                continue
            script = event.get("script")
            conditional = event["offset"] not in sure
            item = {"script": script, "offset": event["offset"], "conditional": conditional,
                    "operation": event["operation"]}
            if script is not None and (room, script) in locals_:
                context["locals_started"].append(item)
                scripts.append((locals_[(room, script)], conditional, event["offset"]))
            else:
                context["globals_started"].append(item)
        for script_row, called_conditionally, via in scripts:
            own_sure = unconditional(script_row["events"])
            first_yield = _yield_offset(script_row["events"]) if via is not None else None
            records = by_script.get(script_row["label"], {})
            for event in resolved_events(script_row):
                base = {"script": script_row["label"], "offset": event["offset"],
                        "conditional": called_conditionally or event["offset"] not in own_sure}
                if via is not None:
                    base["via_entry_offset"] = via
                    base["after_first_yield"] = first_yield is not None and event["offset"] > first_yield
                if event["kind"] == "sound":
                    target = context["sound_starts" if event["operation"] in ("startSound", "startMusic")
                                     else "sound_stops"]
                    target.extend(dict(base, operation=event["operation"], **value)
                                  for value in sound_values(event["operands"].get("sound"), sound_tables))
                elif event["kind"] == "actor" and event["offset"] in records:
                    record = records[event["offset"]]
                    context["actors"].append(dict(base, **{k: v for k, v in record.items()
                                                           if k not in ("offset", "conditional")}))
                elif event["kind"] == "camera" and "operands" in event:
                    context["camera"].append(dict(base, operation=event["operation"],
                                                  operands=event["operands"], text_agrees=event["text_agrees"]))
                elif event["kind"] == "object":
                    context["object_operations"].append(dict(base, **{k: v for k, v in event_summary(event).items()
                                                                     if k not in ("offset", "kind")}))
        rooms[room] = context
    return rooms


def camera_view(camera, room_width, screen_width=320):
    """The room's horizontal camera range after the entry scripts' constant roomScroll operations.

    ENGINE-SOURCE BACKED: room.cpp ScummEngine::startScene sets VAR_CAMERA_MIN_X to half the
    screen and VAR_CAMERA_MAX_X to roomWidth minus half the screen before the entry script
    runs; script_v5.cpp o5_roomOps SO_ROOM_SCROLL clamps both values into that range;
    camera.cpp ScummEngine::setCameraAt and moveCamera keep the camera centre between them.
    Returns None when no roomScroll with constant operands is found. Later scripts, other
    rooms' globals and conditional branches can still change the limits at runtime.
    """
    half = screen_width // 2
    low, high = half, max(half, room_width - half)
    found = None
    for event in camera:
        if event["operation"] != "roomScroll":
            continue
        values = [event["operands"][key] for key in ("min_x", "max_x")]
        if any(value.get("mode") != "constant" for value in values):
            return None
        a, b = (min(max(value["value"], half), room_width - half) for value in values)
        found = {"min_x": a, "max_x": b, "script": event["script"], "offset": event["offset"],
                 "conditional": event["conditional"]}
    if found is None:
        return None
    found["visible_x"] = [found["min_x"] - half, found["max_x"] + half]
    found["default"] = {"min_x": low, "max_x": high}
    found["evidence"] = "SCRIPT-STATIC ALIGNED values; ENGINE-SOURCE BACKED clamping"
    return found


def sound_values(operand, tables):
    """Sound numbers an operand stands for: constant, resolved, per sound card, or unresolved."""
    if operand is None:
        return [{"sound": None, "mode": "none"}]
    mode = operand["mode"]
    if mode in ("constant", "resolved_variable"):
        return [{"sound": operand["value"], "mode": mode}]
    table = tables.get(operand.get("variable"))
    if table and {"when", "otherwise"} <= table.keys() and not table.get("also_set_by"):
        return [{"sound": table["when"], "mode": "soundcard_variable", "soundcard": table["card_name"],
                 "variable": operand["variable"]},
                {"sound": table["otherwise"], "mode": "soundcard_variable", "soundcard": f"not {table['card_name']}",
                 "variable": operand["variable"]}]
    return [{"sound": None, "mode": mode, "variable": operand.get("variable")}]


# -- where sounds are played ------------------------------------------------------------------------

def global_callers(rows):
    """Global script id -> rooms whose room scripts start or chain it with a constant id."""
    globals_ = {row["id"] for row in rows if row["kind"] == "global"}
    locals_ = {(row["room"], row.get("id")) for row in rows if row["kind"] == "local"}
    callers = defaultdict(set)
    for row in rows:
        if row["status"] != "verified" or row["kind"] == "global" or row.get("room") is None:
            continue
        for event in row["events"]:
            if event["kind"] == "call" and event["operation"] in ("startScript", "chainScript") \
                    and event.get("script") is not None and event.get("text_agrees", True) \
                    and (row["room"], event["script"]) not in locals_ and event["script"] in globals_:
                callers[event["script"]].add(row["room"])
    return callers


def played_in(references, rows, room_names=None):
    """Per sound: rooms whose own scripts start it, and rooms that start a global that does."""
    room_names = room_names or {}
    callers = global_callers(rows)
    out = {}
    for sound, refs in references.items():
        direct, via = set(), defaultdict(set)
        for ref in refs:
            if ref["operation"] not in ("startSound", "startMusic"):
                continue
            if ref.get("room") is not None:
                direct.add(ref["room"])
            elif ref["kind"] == "global":
                script = int(ref["script"].split()[-1])
                via[script] |= callers.get(script, set())
        if not direct and not via:
            continue
        out[sound] = {"rooms": [{"room": room, "name": room_names.get(room)} for room in sorted(direct)],
                      "via_global": {str(script): sorted(rooms) for script, rooms in sorted(via.items())},
                      "evidence": "SCRIPT-STATIC ALIGNED (a start in a script does not prove the branch runs)"}
    return out
