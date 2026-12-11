"""Which object states the game's scripts set, from where and in what order.

``python -m scummbucket object-states <game> --descumm <exe>`` disassembles every script
(room entry/exit/local scripts, object verb handlers and global scripts) with external
descumm, decodes object operations at the verified instruction starts
(``script_relationships.object_events``) and writes an evidence file the Workbench reads
from its settings folder. The game import never depends on it.

Evidence levels written into the file:

* ARCHIVE DECODED: object positions, sizes, image counts and the index's initial state.
* ENGINE-SOURCE BACKED: opcode meaning, drawObject's same-rectangle peer reset, delay units.
* SCRIPT-STATIC ALIGNED: an operation at a descumm-verified instruction start whose constant
  operands agree with descumm's printed text. A variable resolved from a constant assignment
  in the same straight-line block is kept separate as ``resolved_variable``.
* RUNTIME OBSERVED: the engine frame length used to convert breakHere to time (VAR_TIMER_NEXT
  was 6 jiffies in every Room 7 SBP4 capture sample).
* AUTHORED: any duration given to an unbounded wait or a variable delay.

Nothing here says a branch is taken at runtime, which game state the player is in, or that
the engine draws what the static reading suggests.
"""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from .descumm_verification import _MAX_SCRIPT_SIZE
from .script_relationships import ENGINE_SOURCE, OBJECT_DESCUMM_FLAGS, object_events, verb_entries

SCHEMA = "scummbucket-object-states/2"
# Version 1 files (object states and sounds only) stay readable; every v1 field is unchanged in v2.
READABLE_SCHEMAS = (SCHEMA, "scummbucket-object-states/1")
FILENAME = "object-states.json"
FOLDER = "object-states"
JIFFY_MS = 1000 / 60
FRAME_JIFFIES = 6
AUTHORED_WAIT_MS = 1000
ENTRY_LABEL = "SCRIPT-STATIC ALIGNED"
FRAME_EVIDENCE = ("RUNTIME OBSERVED: VAR_TIMER_NEXT = 6 jiffies in the Room 7 SBP4 captures; "
                  "other rooms or scenes may change it")


# -- script enumeration --------------------------------------------------------------------------

def script_sources(archive):
    """Every script chunk of an opened V4Archive or V5Archive, with its body offset."""
    from .archive_v4 import V4Archive

    if isinstance(archive, V4Archive):
        version, rows = 4, []
        kinds = {"script": ("global", 6), "room_entry_script": ("entry", 6),
                 "room_exit_script": ("exit", 6), "room_script": ("local", 7), "object_code": ("verb", 0)}
        for entry in archive.entries:
            if entry.get("status") != "located" or entry["kind"] not in kinds:
                continue
            kind, body = kinds[entry["kind"]]
            raw = archive.data[entry["source"]][entry["offset"]:entry["offset"] + entry["size"]]
            row = {"kind": kind, "room": entry.get("room"), "raw": raw, "body_start": body,
                   "source_offset": entry["offset"], "source": entry["source"]}
            if kind == "global":
                row["id"] = entry["id"]
            elif kind == "local":
                row["id"] = raw[6] if len(raw) > 6 else None
            elif kind == "verb":
                row["object"] = entry["id"]
                from .object_relationship_audit import verb_table

                table = verb_table(raw)
                row["verb_entries"] = [{"verb": verb, "chunk_offset": offset} for verb, offset in table["entries"]]
                row["verb_error"] = table["diagnostic"]
            rows.append(row)
        return version, rows
    report, data = archive.report, archive.data
    rows = []
    for entry in report["directory_links"]["entries"]:
        if entry["directory"] == "DSCR" and entry["status"] == "linked":
            offset, length = entry["source_offset"], entry["byte_length"]
            rows.append({"kind": "global", "id": entry["id"], "room": None, "raw": data[offset:offset + length],
                         "body_start": 8, "source_offset": offset})
    for room in report["scene_inventory"]["rooms"]:
        for chunk in room["local_script_chunks"]:
            offset, length = chunk["source_offset"], chunk["byte_length"]
            raw = data[offset:offset + length]
            kind = {"ENCD": "entry", "EXCD": "exit", "LSCR": "local"}[chunk["tag"]]
            row = {"kind": kind, "room": room["room_id"], "raw": raw, "source_offset": offset,
                   "body_start": 9 if kind == "local" else 8}
            if kind == "local":
                row["id"] = raw[8] if len(raw) > 8 else None
            rows.append(row)
        for obj in room["objects"]:
            for child in (obj.get("code") or {}).get("verb_chunks", ()):
                offset, length = child["source_offset"], child["byte_length"]
                raw = data[offset:offset + length]
                row = {"kind": "verb", "room": room["room_id"], "object": obj["object_id"], "raw": raw,
                       "source_offset": offset, "body_start": 0}
                try:
                    row["verb_entries"] = verb_entries(raw)
                    row["verb_error"] = None
                except ValueError as exc:
                    row["verb_entries"], row["verb_error"] = [], str(exc)
                rows.append(row)
    return 5, rows


def script_label(row):
    if row["kind"] == "global":
        return f"global {row['id']}"
    if row["kind"] == "verb":
        return f"room {row['room']} object {row['object']} verbs"
    if row["kind"] == "local":
        return f"room {row['room']} local {row['id']}"
    return f"room {row['room']} {row['kind']}"


def disassemble(rows, exe, version, workers=4):
    """Run descumm on each script; attach events or a failure reason to every row."""
    flags = OBJECT_DESCUMM_FLAGS[version]

    def run(item):
        index, row = item
        raw, body_start = row["raw"], row["body_start"]
        row.update(label=script_label(row), sha256=sha256(raw).hexdigest(), length=len(raw))
        try:
            if not body_start <= len(raw) <= _MAX_SCRIPT_SIZE:
                raise ValueError("Script size is outside descumm limits")
            minimum, required = 0, ()
            if row["kind"] == "verb":
                if row.get("verb_error"):
                    raise ValueError(f"Verb table: {row['verb_error']}")
                if not row["verb_entries"]:
                    row.update(status="no_verb_entries", events=[])
                    return
                required = tuple(entry["chunk_offset"] for entry in row["verb_entries"])
                minimum = min(required)
            if len(raw) == body_start:
                row.update(status="empty_body", events=[])
                return
            path = Path(directory) / f"{index:05d}.bin"
            path.write_bytes(raw)
            result = subprocess.run([exe, *flags, str(path)], capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=25,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode:
                raise ValueError(f"descumm exited {result.returncode}: {result.stderr[:250]}")
            row["disassembly_sha256"] = sha256(result.stdout.encode("utf-8")).hexdigest()
            row["events"] = object_events(raw[body_start:], result.stdout, version,
                                          minimum_offset=minimum, required_offsets=required)
            row["status"] = "verified"
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            row.update(status="failed", reason=str(exc), events=[])

    with TemporaryDirectory(prefix="scummbucket-object-states-") as directory:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(run, enumerate(rows)))
    return rows


# -- static analysis ------------------------------------------------------------------------------

def segments(events):
    """Split events into straight-line blocks: a jump target starts one, a jump or stop ends one."""
    targets = {event["target"] for event in events if event.get("operation") == "goto"}
    blocks, current = [], []
    for event in events:
        if event["offset"] in targets and current:
            blocks.append(current)
            current = []
        current.append(event)
        if event["kind"] == "control":
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    return blocks


def unconditional_offsets(events):
    """Offsets no earlier jump can skip and no earlier stop can cut off (conservative)."""
    jumps = [(event["offset"], event["target"]) for event in events if event.get("operation") == "goto"]
    stops = [event["offset"] for event in events if event.get("operation") == "stopObjectCode"]
    first_stop = min(stops) if stops else None
    return {event["offset"] for event in events
            if (first_stop is None or event["offset"] <= first_stop)
            and not any(at < event["offset"] < target for at, target in jumps)}


_UNSAFE_TEXT = ("breakHere", "delay", "wait", "Wait", "startScript", "chainScript", "startObject",
                "doSentence", "cutscene", "Override", "override", "loadRoom", "freezeScripts", "stopScript")


def resolve(operand, block, index):
    """Resolve a variable from a constant assignment earlier in the same straight-line block."""
    if operand["mode"] != "variable" or not operand.get("variable"):
        return operand
    name = operand["variable"]
    for event in reversed(block[:index]):
        text = event["text"]
        if text.startswith(name + " = ") and not event["opcode"] & 0x80:
            value = text[len(name) + 3:].rstrip(";").strip()
            if value.isdigit():
                return {"mode": "resolved_variable", "variable": name, "value": int(value),
                        "assigned_at": event["offset"]}
            return operand
        if name in text or event["kind"] in ("timing", "call", "control") or any(word in text for word in _UNSAFE_TEXT):
            return operand
    return operand


def value_of(operand):
    return operand.get("value") if operand["mode"] in ("constant", "resolved_variable", "implied") else None


def resolved_operations(row):
    """Object events of one script with variables resolved where the block allows it."""
    out = []
    for block in segments(row["events"]):
        for index, event in enumerate(block):
            if event["kind"] != "object":
                continue
            operands = {key: (value if key == "classes" else resolve(value, block, index))
                        for key, value in event["operands"].items()}
            out.append(dict(event, operands=operands))
    return out


def rectangles(inventory):
    """Object id -> list of (room, rect) from the room-object inventory (ARCHIVE DECODED)."""
    found = defaultdict(list)
    for room_id, room in inventory["rooms"].items():
        for item in room["objects"]:
            found[item["object"]].append((int(room_id), (*item["position"], *(item["size"] or (0, 0)))))
    return found


def peers(rects, room, obj, position=None):
    """Same-room objects whose stored rectangle equals obj's (o5_drawObject peer reset)."""
    own = [rect for where, rect in rects.get(obj, ()) if where == room]
    if len(own) != 1:
        return []
    x, y, w, h = own[0]
    if position is not None:
        x, y = position
    return sorted(other for other, places in rects.items() if other != obj
                  for where, rect in places if where == room and rect == (x, y, w, h))


def object_room(rects, obj, fallback):
    rooms = {where for where, _ in rects.get(obj, ())}
    if fallback in rooms:
        return fallback
    return next(iter(rooms)) if len(rooms) == 1 else None


def assignments(event, rects, room):
    """(object, state, how) pairs an operation implies, including drawObject peer resets."""
    obj = value_of(event["operands"]["object"])
    state_operand = event["operands"].get("state")
    if obj is None or state_operand is None or event["operation"] not in ("setState", "drawObject"):
        return []
    state = value_of(state_operand)
    if state is None:
        return []
    how = "constant" if state_operand["mode"] in ("constant", "implied") and event["operands"]["object"]["mode"] == "constant" \
        else "resolved_variable"
    pairs = [(obj, state, how)]
    if event["operation"] == "drawObject":
        where = object_room(rects, obj, room)
        position, known = None, True
        if "x" in event["operands"]:
            x, y = value_of(event["operands"]["x"]), value_of(event["operands"]["y"])
            if x is None or y is None:
                known = False
            elif x != 255:
                position = (x * 8, y * 8)
        if where is not None and known:
            pairs += [(other, 0, "peer_reset") for other in peers(rects, where, obj, position)]
    return pairs


def entry_states(rows, rects, version):
    """Per room: object states the entry script sets unconditionally (and alternatives)."""
    locals_ = {(row["room"], row.get("id")): row for row in rows if row["kind"] == "local" and row["status"] == "verified"}
    rooms = {}
    for row in rows:
        if row["kind"] != "entry" or row["status"] != "verified":
            continue
        room = row["room"]
        settled, alternatives = {}, []
        sure = unconditional_offsets(row["events"])
        by_offset = {event["offset"]: event for event in resolved_operations(row)}
        for event in row["events"]:
            source = {"script": row["label"], "offset": event["offset"]}
            if event["kind"] == "call" and event.get("script") is not None and event["offset"] in sure \
                    and event["operation"] == "startScript":
                child = locals_.get((room, event["script"]))
                if child is not None:
                    for obj, state, how, offset in _before_first_yield(child, rects, room):
                        settled[obj] = {"state": state, "how": how, "script": child["label"], "offset": offset,
                                        "via": source}
                continue
            event = by_offset.get(event["offset"])
            if event is None or not event["text_agrees"]:
                continue
            for obj, state, how in assignments(event, rects, room):
                record = dict(source, state=state, how=how, operation=event["operation"])
                if event["offset"] in sure:
                    settled[obj] = record
                else:
                    alternatives.append(dict(record, object=obj))
        rooms[room] = {"settled": {str(obj): value for obj, value in sorted(settled.items())},
                       "conditional": alternatives}
    return rooms


def _before_first_yield(row, rects, room):
    """Constant state changes a started local script makes before it first yields or branches."""
    found = []
    block = segments(row["events"])[0] if row["events"] else []
    resolved = {event["offset"]: event for event in resolved_operations(row)}
    for event in block:
        if event["kind"] in ("timing", "call", "control"):
            break
        event = resolved.get(event["offset"])
        if event is None or not event["text_agrees"]:
            continue
        found += [(obj, state, how, event["offset"]) for obj, state, how in assignments(event, rects, room)]
    return found


def sequences(rows, rects):
    """Ordered, timed runs of state changes for one object inside one straight-line block."""
    found = []
    for row in rows:
        if row["status"] != "verified":
            continue
        events = row["events"]
        backward = [(event["offset"], event["target"]) for event in events
                    if event.get("operation") == "goto" and event["target"] <= event["offset"]]
        resolved = {event["offset"]: event for event in resolved_operations(row)}
        for block in segments(events):
            start, end = block[0]["offset"], block[-1]["offset"]
            timeline = defaultdict(list)
            elapsed = {"frames": 0, "jiffies": 0, "variable_delays": 0, "waits": []}
            for event in block:
                if event["kind"] == "timing":
                    if event["operation"] == "breakHere":
                        elapsed["frames"] += 1
                    elif event["operation"] == "delay":
                        elapsed["jiffies"] += event["jiffies"]
                    elif event["operation"] == "delayVariable":
                        elapsed["variable_delays"] += 1
                    else:
                        elapsed["waits"].append(event["wait"])
                    continue
                event = resolved.get(event["offset"])
                if event is None or not event["text_agrees"]:
                    continue
                room = row["room"]
                for obj, state, how in assignments(event, rects, room):
                    timeline[obj].append({"state": state, "how": how, "offset": event["offset"],
                                          "at": {key: (list(value) if key == "waits" else value)
                                                 for key, value in elapsed.items()}})
            tail = {key: (list(value) if key == "waits" else value) for key, value in elapsed.items()}
            for obj, steps in timeline.items():
                states = [step["state"] for step in steps]
                first, last = steps[0]["at"], steps[-1]["at"]
                timed = (last["frames"] > first["frames"] or last["jiffies"] > first["jiffies"]
                         or last["variable_delays"] > first["variable_delays"] or len(last["waits"]) > len(first["waits"]))
                if len(steps) < 2 or len(set(states)) < 2 or not timed:
                    continue
                found.append({"object": obj, "room": object_room(rects, obj, row["room"]), "script": row["label"],
                              "block": [start, end], "repeats": any(start >= target and at >= end for at, target in backward),
                              "steps": steps, "block_end": tail, "evidence": ENTRY_LABEL})
    return found


def step_times(steps):
    """Milliseconds from the first step, with the evidence for each conversion."""
    base = steps[0]["at"]
    times, notes = [], set()
    for step in steps:
        at = step["at"]
        frames, jiffies = at["frames"] - base["frames"], at["jiffies"] - base["jiffies"]
        unknown = at["variable_delays"] - base["variable_delays"] + len(at["waits"]) - len(base["waits"])
        if frames:
            notes.add(FRAME_EVIDENCE)
        if unknown:
            notes.add(f"AUTHORED: {AUTHORED_WAIT_MS} ms for each wait or variable delay")
        times.append(round((jiffies + frames * FRAME_JIFFIES) * JIFFY_MS) + unknown * AUTHORED_WAIT_MS)
    for index in range(1, len(times)):
        times[index] = max(times[index], times[index - 1] + 1)
    return times, sorted(notes)


def reference_index(rows, rects):
    """Object id -> every verified reference (operation, mode, script, offset)."""
    index = defaultdict(list)
    unresolved = Counter()
    for row in rows:
        if row["status"] != "verified":
            continue
        for event in resolved_operations(row):
            obj = value_of(event["operands"]["object"])
            if obj is None:
                unresolved[event["operation"]] += 1
                continue
            state = event["operands"].get("state")
            index[obj].append({"script": row["label"], "kind": row["kind"], "offset": event["offset"],
                               "operation": event["operation"], "object_mode": event["operands"]["object"]["mode"],
                               "state": value_of(state) if state else None,
                               "state_mode": state["mode"] if state else None,
                               "text_agrees": event["text_agrees"]})
    return index, unresolved


_SOUNDCARD_TEST = re.compile(r"^unless \(VAR_SOUNDCARD == (\d+)\) goto ([0-9A-Fa-f]+);$")
_CONSTANT_ASSIGNMENT = re.compile(r"^(Var\[\d+\]) = (\d+);$")
# ScummVM engines/scumm/vars.cpp (ScummEngine::setSoundCardVar): 0 PC speaker, 1 Tandy, 2 CMS,
# 3 AdLib, 4 Roland (DOS MI1 with an MT-32/General MIDI device).
SOUNDCARDS = {0: "PC speaker", 1: "Tandy", 2: "CMS", 3: "AdLib", 4: "Roland MT-32"}


def soundcard_tables(rows):
    """Variables a script sets differently per sound card (``unless (VAR_SOUNDCARD == n)``).

    Static reading: constant assignments between the test and its jump target are made when
    the card is ``n``; when that branch ends in an unconditional jump, the assignments between
    the target and that jump's own target are made otherwise.
    """
    tables = {}
    for row in rows:
        if row["status"] != "verified":
            continue
        events = row["events"]
        for index, event in enumerate(events):
            found = _SOUNDCARD_TEST.match(event["text"])
            if not found:
                continue
            card, target = int(found[1]), int(found[2], 16)
            branch = [item for item in events if event["offset"] < item["offset"] < target]
            other_end = None
            if branch and branch[-1].get("operation") == "goto" and branch[-1]["target"] > target:
                other_end = branch[-1]["target"]
            other = [item for item in events if other_end and target <= item["offset"] < other_end]
            for side, items in (("when", branch), ("otherwise", other)):
                for item in items:
                    assigned = _CONSTANT_ASSIGNMENT.match(item["text"])
                    if not assigned or item["opcode"] & 0x80:
                        continue
                    entry = tables.setdefault(assigned[1], {"script": row["label"], "card": card,
                                                            "card_name": SOUNDCARDS.get(card, f"card {card}"),
                                                            "test_offset": event["offset"]})
                    if entry["script"] != row["label"]:
                        continue  # reported below as also_set_by
                    entry[side] = int(assigned[2])
                    entry[f"{side}_offset"] = item["offset"]
    # A table is only trusted while no other verified instruction writes the variable.
    for row in rows:
        if row["status"] != "verified":
            continue
        for event in row["events"]:
            name = event["text"].split(" ", 1)[0]
            entry = tables.get(name)
            if entry is None or not re.match(re.escape(name) + r" [-+*/|&]?= ", event["text"]):
                continue
            if row["label"] == entry["script"] and event["offset"] in (entry.get("when_offset"), entry.get("otherwise_offset")):
                continue
            entry.setdefault("also_set_by", []).append(f"{row['label']} @{event['offset']}")
    return tables


def sound_evidence(rows):
    """Every descumm-verified startSound/startMusic/stopSound/stopMusic, by sound number.

    A constant operand is SCRIPT-STATIC ALIGNED when descumm prints the same number. A
    variable resolved from a constant in the same straight-line block is ``resolved_variable``;
    a variable set per sound card (``soundcard_tables``) yields one reference per card value
    (``soundcard_variable``). Anything else stays unresolved.
    """
    tables = soundcard_tables(rows)
    references = defaultdict(list)
    unresolved = []
    counts = Counter()
    for row in rows:
        if row["status"] != "verified":
            continue
        for block in segments(row["events"]):
            for index, event in enumerate(block):
                if event["kind"] != "sound":
                    continue
                base = {"script": row["label"], "kind": row["kind"], "room": row.get("room"),
                        "offset": event["offset"], "operation": event["operation"],
                        "text_agrees": event["text_agrees"]}
                operand = event["operands"].get("sound")
                if operand is None:
                    counts[(event["operation"], "none")] += 1
                    unresolved.append(dict(base, mode="none"))
                    continue
                operand = resolve(operand, block, index)
                mode = operand["mode"]
                if mode in ("constant", "resolved_variable"):
                    references[operand["value"]].append(dict(base, mode=mode, variable=operand.get("variable")))
                elif (operand.get("variable") in tables and {"when", "otherwise"} <= tables[operand["variable"]].keys()
                      and not tables[operand["variable"]].get("also_set_by")):
                    table = tables[operand["variable"]]
                    mode = "soundcard_variable"
                    for side, card in (("when", table["card_name"]), ("otherwise", f"not {table['card_name']}")):
                        references[table[side]].append(dict(base, mode=mode, variable=operand["variable"],
                                                             soundcard=card, table_script=table["script"]))
                else:
                    unresolved.append(dict(base, mode=mode, variable=operand.get("variable")))
                counts[(event["operation"], mode)] += 1
    return {
        "soundcard_tables": tables,
        "references": {str(sound): refs for sound, refs in sorted(references.items())},
        "unresolved": unresolved,
        "summary": {"operations": {f"{operation} {mode}": count for (operation, mode), count in sorted(counts.items())},
                    "sounds_referenced": len(references),
                    "text_disagrees": sum(not ref["text_agrees"] for refs in references.values() for ref in refs)},
    }


def costume_ids(archive):
    """Costume resource numbers present in the archive (ARCHIVE DECODED directory entries)."""
    from .archive_v4 import V4Archive

    if isinstance(archive, V4Archive):
        return sorted({entry["id"] for entry in archive.entries
                       if entry["kind"] == "costume" and entry.get("status") == "located"})
    return sorted({entry["id"] for entry in archive.report["directory_links"]["entries"]
                   if entry["directory"] == "DCOS" and entry["status"] == "linked"})


def scene_evidence(rows, inventory, costumes, sounds):
    """Schema 2 sections: actors, verbs, object verb handlers, room context, where sounds play."""
    from . import script_scene_evidence as scene

    names = {int(room): value.get("name") for room, value in inventory["rooms"].items()}
    setups = scene.actor_setups(rows)
    per_costume = scene.costume_summaries(setups, names)
    verbs, variable_verbs = scene.verb_table(rows)
    handlers, handler_counts = scene.object_handlers(rows, verbs)
    rooms = scene.room_context(rows, setups, names, soundcard_tables(rows))
    sounds["played_in"] = scene.played_in(sounds["references"], rows, names)
    named = [costume for costume, entry in per_costume.items() if entry["distinct_names"]]
    lettered = [costume for costume, entry in per_costume.items()
                if any(any(char.isalpha() for char in name) for name in entry["distinct_names"])]
    names_set = [record for setup in setups for record in setup["records"] if isinstance(record.get("name"), str)]
    excluded = Counter(event["kind"] for row in rows for event in row["events"]
                       if event["kind"] in ("actor", "verb", "call", "cutscene", "room", "script")
                       and not scene.verified(event))
    summary = {
        "costumes_in_archive": len(costumes),
        "costumes_set_by_scripts": sum(bool(entry["set_by"]) for entry in per_costume.values()),
        "costumes_with_names": len(named),
        "costumes_with_names_in_archive": len(set(map(int, named)) & set(costumes)),
        "costumes_with_letter_names": len(lettered),
        "costumes_set_not_in_archive": sorted(int(costume) for costume, entry in per_costume.items()
                                              if entry["set_by"] and int(costume) not in costumes),
        "actor_names_set": len(names_set),
        "actor_names_linked_to_costume": sum(isinstance(record.get("costume"), int) or "costume_in_script" in record
                                             for record in names_set),
        "actor_setup_scripts": len(setups),
        "actor_records": sum(len(setup["records"]) for setup in setups),
        "verbs_with_constant_ids": len(verbs),
        "interface_verbs": sorted(int(verb) for verb, entry in verbs.items() if entry["interface"]),
        "verbops_with_variable_ids": variable_verbs,
        "handlers": handler_counts,
        "rooms_with_entry_context": len(rooms),
        "rooms_with_sound_on_entry": sum(any(item["sound"] is not None for item in room["sound_starts"])
                                         for room in rooms.values()),
        "rooms_with_actors_on_entry": sum(bool(room["actors"]) for room in rooms.values()),
        "scene_events_excluded_unverified": dict(excluded),
        "sounds_with_played_in": len(sounds["played_in"]),
    }
    return {
        "actors": {"setups": setups, "costumes": per_costume, "actors": scene.actor_summaries(setups)},
        "verbs": verbs,
        "object_handlers": handlers,
        "room_context": {str(room): value for room, value in sorted(rooms.items())},
    }, summary


def build_evidence(source, exe, *, workers=4):
    """Disassemble every script of a game and write nothing; return the evidence document."""
    from .game_archive import open_archive
    from .room_objects import object_inventory

    archive = open_archive(source)
    costumes = costume_ids(archive)
    inventory = object_inventory(archive, source)
    version, rows = script_sources(archive)
    disassemble(rows, exe, version, workers)
    rects = rectangles(inventory)
    references, unresolved = reference_index(rows, rects)
    entries = entry_states(rows, rects, version)
    runs = sequences(rows, rects)
    for run in runs:
        times, run["timing_evidence"] = step_times(run["steps"] + [{"at": run["block_end"]}])
        run["times_ms"], run["block_ms"] = times[:-1], times[-1]
    from . import script_loops

    loop_runs, loop_scripts, loop_summary = script_loops.analyse(rows, rects, version)
    statuses = Counter(row["status"] for row in rows)
    kinds = Counter(row["kind"] for row in rows)
    texts = Counter()
    timer_next = Counter()
    for row in rows:
        for event in row["events"]:
            if event["kind"] == "object":
                texts["agrees" if event["text_agrees"] else "disagrees"] += 1
            if event["text"].startswith("VAR_TIMER_NEXT = "):
                timer_next[event["text"][17:].rstrip(";")] += 1
    scripts = [{key: row.get(key) for key in ("kind", "id", "room", "object", "label", "status", "reason",
                                              "sha256", "length", "disassembly_sha256", "source_offset")}
               | {"events": [{k: v for k, v in event.items() if k != "text" or event["kind"] == "object"}
                             for event in row["events"] if event["kind"] in ("object", "timing", "control", "call")]}
               for row in rows if row["status"] != "verified" or any(e["kind"] == "object" for e in row["events"])]
    hidden = [item for room in inventory["rooms"].values() for item in room["objects"]
              if item["has_image"] and item["image_states"] == 1 and item["initial_state"] == 0]
    referenced = [item for item in hidden if references.get(item["object"])]
    summary = {
        "scripts": dict(kinds), "statuses": dict(statuses),
        "object_operations": dict(Counter(ref["operation"] for refs in references.values() for ref in refs)),
        "object_operations_with_unresolved_object": dict(unresolved),
        "descumm_text": dict(texts), "objects_referenced": len(references),
        "entry_rooms_with_settled_states": sum(bool(room["settled"]) for room in entries.values()),
        "sequences": len(runs), "var_timer_next_assignments": dict(timer_next),
        "single_image_hidden_objects": len(hidden),
        "single_image_hidden_objects_referenced": len(referenced),
    }
    summary["counted_loops"] = loop_summary
    sounds = sound_evidence(rows)
    scene, summary["scene"] = scene_evidence(rows, inventory, costumes, sounds)
    document = {
        "schema": SCHEMA, "game": inventory["game"], "edition": inventory["edition"], "scumm_version": version,
        "sources": inventory["sources"],
        "disassembler": {"tool": "ScummVM Tools descumm", "executable": Path(exe).name,
                         "sha256": sha256(Path(exe).read_bytes()).hexdigest(), "flags": OBJECT_DESCUMM_FLAGS[version]},
        "engine_source": ENGINE_SOURCE,
        "timing": {"jiffy_ms": JIFFY_MS, "frame_jiffies": FRAME_JIFFIES, "frame_evidence": FRAME_EVIDENCE,
                   "authored_wait_ms": AUTHORED_WAIT_MS},
        "interpretation": ("Static reading of descumm-aligned instructions. Not runtime execution: branches, "
                           "game progress and other scripts decide what is actually shown."),
        "summary": summary,
        "entry_states": {str(room): value for room, value in sorted(entries.items())},
        # Straight-line block runs first (unchanged), then counted-loop runs ("origin": "counted-loop").
        "sequences": runs + loop_runs,
        "counted_loops": {"evidence": ENTRY_LABEL, "engine_source": script_loops.ENGINE_SOURCE,
                          "limits": script_loops.LIMITS, "scripts": loop_scripts},
        "references": {str(obj): refs for obj, refs in sorted(references.items())},
        "scripts": scripts,
        "sounds": sounds,
        **scene,
    }
    # Room phases (additive): guards, variable writers, phase variables, external operations,
    # walk destinations and script_composed (``room_phases``).
    from . import room_phases

    summary["room_phases"] = room_phases.annotate(document, rows, version, rects, inventory)
    document["room_phases"] = {"evidence": room_phases.ALIGNED, "engine_source": room_phases.ENGINE_SOURCE,
                               "limits": room_phases.LIMITS, "interpretation": room_phases.INTERPRETATION}
    return document


def write_evidence(document, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / FILENAME
    partial = path.with_suffix(".partial.json")
    partial.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    partial.replace(path)
    return path


def default_folder(game, edition):
    root = os.environ.get("LOCALAPPDATA")
    if not root:
        return None
    return Path(root) / "ScummBucket" / FOLDER / f"{game}-{edition}"


# -- Workbench side -------------------------------------------------------------------------------

class ObjectStateLibrary:
    """Evidence files built by ``scummbucket object-states``, keyed by (game, edition)."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.documents = {}
        self.errors = []
        if self.folder.is_dir():
            for path in sorted(self.folder.glob(f"*/{FILENAME}")):
                try:
                    document = json.loads(path.read_bytes())
                    if document.get("schema") not in READABLE_SCHEMAS:
                        raise ValueError(f"unexpected schema {document.get('schema')!r}")
                    self.documents[(document["game"], document["edition"])] = document
                except (OSError, ValueError, KeyError) as exc:
                    self.errors.append(f"{path}: {exc}")

    def document(self, game, edition):
        return self.documents.get((game, edition))

    def entered(self, game, edition, room_id):
        """object id -> state the room's entry script settles on, or None without evidence."""
        document = self.document(game, edition)
        room = (document or {}).get("entry_states", {}).get(str(room_id))
        if room is None:
            return None
        return {int(obj): value for obj, value in room["settled"].items()}

    def room_sequences(self, game, edition, room_id):
        document = self.document(game, edition)
        return [run for run in (document or {}).get("sequences", ()) if run.get("room") == room_id]

    # Schema 2 readers. Each returns None (or an empty result) for a version 1 file.

    def verb_names(self, game, edition):
        """verb id -> in-game name from verbOps (SCRIPT-STATIC ALIGNED), only verbs with a name."""
        verbs = (self.document(game, edition) or {}).get("verbs", {})
        return {int(verb): entry["name"] for verb, entry in verbs.items() if entry.get("name")}

    def costume(self, game, edition, costume_id):
        """Names, rooms, positions and talk colours linked to a costume, or None."""
        return (self.document(game, edition) or {}).get("actors", {}).get("costumes", {}).get(str(costume_id))

    def room_context(self, game, edition, room_id):
        """Entry-script and started-local events of a room (music, actors, object states), or None."""
        return (self.document(game, edition) or {}).get("room_context", {}).get(str(room_id))

    def sound_rooms(self, game, edition, *, shared_limit=4):
        """Sound id -> rooms whose scripts start it (SCRIPT-STATIC ALIGNED), from ``sounds.played_in``.

        Direct starts by a room's own scripts, plus rooms that call a shared global script which
        starts the sound, when at most ``shared_limit`` rooms call that script (broader shared
        scripts, such as a door or ambience routine, would put the sound in nearly every room).
        A start in a script does not prove the branch runs.
        """
        found = {}
        played = (self.document(game, edition) or {}).get("sounds", {}).get("played_in", {})
        for sound, entry in played.items():
            rooms = {row["room"] for row in entry.get("rooms", ())}
            for callers in entry.get("via_global", {}).values():
                if 0 < len(callers) <= shared_limit:
                    rooms.update(callers)
            if rooms:
                found[int(sound)] = sorted(rooms)
        return found

    def object_handlers(self, game, edition, room_id, object_id):
        """Verb handlers of one object with their ordered events, or None."""
        handlers = (self.document(game, edition) or {}).get("object_handlers", {})
        return handlers.get(f"{room_id}:{object_id}")

    def counted_loops(self, game, edition, room_id):
        """Counted-loop records (``script_loops``) of scripts walked for a room: each script's object
        loops, and per visit the call path, argument binding, loop status (resolved or UNKNOWN with
        reasons) and the unrolled object operations. Empty for files without the section."""
        scripts = (self.document(game, edition) or {}).get("counted_loops", {}).get("scripts", ())
        return [record for record in scripts
                if record.get("room") == room_id or any(visit.get("room") == room_id for visit in record["visits"])]


def entered_arrangement(inventory, room_id, entered):
    """States and hidden objects for the "As entered (script-backed)" kit arrangement.

    Objects the entry script sets use that state (SCRIPT-STATIC ALIGNED); the rest use the
    index's initial state (ARCHIVE DECODED). State 0 means hidden.
    """
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    states, hidden, sources = {}, set(), {}
    for item in room.get("objects", ()):
        if not item["has_image"]:
            continue
        obj = item["object"]
        if obj in (entered or {}):
            state, source = entered[obj]["state"], f"{ENTRY_LABEL} ({entered[obj]['script']})"
        elif item.get("initial_state") is not None:
            state, source = item["initial_state"], "ARCHIVE DECODED (index initial state)"
        else:
            continue
        if state <= 0:
            hidden.add(obj)
        elif state <= max(1, item["image_states"]):
            states[obj] = state
        else:
            source += f"; state {state} has no decoded image, kept the default"
        sources[obj] = source
    return states, hidden, sources
