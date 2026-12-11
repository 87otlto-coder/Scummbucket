"""Verify extraction-relevant operands against v5 SCRIPT bytes and descumm output."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from .descumm_verification import _MAX_SCRIPT_SIZE, _parse_instruction_starts
from .extraction import _write_new_verified
from .scene_compile import read_archive


# Classic v5 immediate operands are bytes. The parallel opcodes with
# mode bits set resolve their operands at runtime.
SOUND_OPS = {0x1C: "startSound", 0x3C: "stopSound", 0x02: "startMusic"}
DESCUMM_FLAGS = ("-5", "-o", "-h", "-i")
ACTOR_OP_WIDTHS = {
    0x00: (1,), 0x01: (1,), 0x02: (1, 1), 0x03: (1,), 0x04: (1,),
    0x05: (1, 1), 0x06: (1,), 0x07: (1, 1, 1), 0x08: (), 0x09: (2,),
    0x0A: (), 0x0B: (1, 1), 0x0C: (1,), 0x0E: (1,), 0x10: (1,),
    0x11: (1, 1), 0x12: (), 0x13: (1,), 0x14: (), 0x15: (), 0x16: (1,), 0x17: (1,),
}


def read_operand(body, cursor, limit, variable, width=1):
    if not variable:
        if cursor + width > limit:
            raise ValueError(f"Truncated immediate operand at {cursor:#x}")
        return {"mode": "constant", "value": int.from_bytes(body[cursor:cursor + width], "little")}, cursor + width
    if cursor + 2 > limit:
        raise ValueError(f"Truncated variable operand at {cursor:#x}")
    word = int.from_bytes(body[cursor:cursor + 2], "little")
    cursor += 4 if word & 0x2000 else 2
    if cursor > limit:
        raise ValueError(f"Truncated indexed operand at {cursor:#x}")
    return {"mode": "runtime_variable"}, cursor


def actor_ops(body, offset, limit, opcode):
    actor, cursor = read_operand(body, offset + 1, limit, bool(opcode & 0x80))
    while cursor < limit:
        subopcode_offset = cursor
        subopcode = body[cursor]
        if subopcode == 0xFF:
            return
        widths = ACTOR_OP_WIDTHS.get(subopcode & 31)
        cursor += 1
        row = {"body_offset": offset, "opcode": opcode, "subopcode_body_offset": subopcode_offset,
               "operands": {"actor_id": actor}, "runtime_verified": False}
        if subopcode & 31 == 13:
            end = body.find(b"\0", cursor, limit)
            if end < 0:
                raise ValueError(f"Unterminated ActorOps name at {subopcode_offset:#x}")
            if body.find(b"\xff", cursor, end) < 0:
                cursor = end + 1
                continue
        if widths is None:
            yield dict(row, operation="actorOpsUnresolved", subopcode=subopcode)
            return
        operands = []
        for mode, width in zip((0x80, 0x40, 0x20), widths):
            operand, cursor = read_operand(body, cursor, limit, bool(subopcode & mode), width)
            operands.append(operand)
        if subopcode & 31 == 1:
            row["operands"]["costume_id"] = operands[0]
            yield dict(row, operation="setActorCostume")
        elif subopcode & 31 == 14:
            row["operands"]["animation_id"] = operands[0]
            yield dict(row, operation="setActorInitAnimation")
    raise ValueError(f"Missing ActorOps terminator at {offset:#x}")


def verified_starts(body, output, *, minimum_offset=0, required_offsets=()):
    """descumm instruction starts, checked against the original bytes."""
    if len(output) > 4 * 1024 * 1024 or not output.strip().endswith("END"):
        raise ValueError("Incomplete or oversized descumm output")
    if re.search(r"(?im)^\s*(?:error:|unknown opcode|invalid opcode)", output):
        raise ValueError("descumm reported a disassembly error")
    starts, anomalies = _parse_instruction_starts(output)
    if not starts or anomalies:
        raise ValueError("Missing or ambiguous descumm instruction boundaries")
    if any(not minimum_offset <= offset < len(body) or body[offset] != opcode
           for offset, opcode in starts.items()):
        raise ValueError("descumm instruction boundary disagrees with source bytes")
    if not set(required_offsets).issubset(starts):
        raise ValueError("descumm did not emit every object verb entry boundary")
    return starts


def verified_operands(body, output, *, minimum_offset=0, required_offsets=()):
    starts = verified_starts(body, output, minimum_offset=minimum_offset, required_offsets=required_offsets)
    ordered = sorted(starts)
    rows = []
    for index, offset in enumerate(ordered):
        opcode = starts[offset]
        limit = ordered[index + 1] if index + 1 < len(ordered) else len(body)
        sound_name = SOUND_OPS.get(opcode & 0x7F)
        cursor = offset + 1
        operands = {}
        widths = (1,)
        if sound_name:
            operation = sound_name
            modes = (bool(opcode & 0x80),)
            names = ("sound_id",)
        elif opcode & 0x3F == 0x11:
            operation = "animateActor"
            modes = (bool(opcode & 0x80), bool(opcode & 0x40))
            names = ("actor_id", "animation_command")
            widths = (1, 1)
        elif opcode & 0x3F == 0x2D:
            operation = "putActorInRoom"
            modes = (bool(opcode & 0x80), bool(opcode & 0x40))
            names = ("actor_id", "room_id")
            widths = (1, 1)
        elif opcode & 0x3F == 0x25:
            operation = "pickupObject"
            modes = (bool(opcode & 0x80), bool(opcode & 0x40))
            names = ("object_id", "room_id")
            widths = (2, 1)
        elif opcode in (0x13, 0x53, 0x93, 0xD3):
            rows.extend(actor_ops(body, offset, limit, opcode))
            continue
        else:
            continue
        for name, variable, width in zip(names, modes, widths):
            operands[name], cursor = read_operand(body, cursor, limit, variable, width)
        row = {"body_offset": offset, "opcode": opcode, "operation": operation,
               "operands": operands, "runtime_verified": False}
        rows.append(row)
    return rows


def initialization_pairs(relationships):
    """Pair unambiguous constants authored in the same ActorOps instruction."""
    groups = defaultdict(list)
    for row in relationships:
        if row["operation"] in ("setActorCostume", "setActorInitAnimation", "actorOpsUnresolved"):
            groups[row["body_offset"]].append(row)
    pairs = []
    for offset, rows in groups.items():
        if sorted(row["operation"] for row in rows) != ["setActorCostume", "setActorInitAnimation"]:
            continue
        operands = {name: operand for row in rows for name, operand in row["operands"].items()}
        if all(operand["mode"] == "constant" for operand in operands.values()):
            pairs.append({"instruction_offset": offset, "runtime_verified": False,
                          **{name: operand["value"] for name, operand in operands.items()}})
    return pairs


def audit_global_scripts(archive, exe, selected=None):
    report, data = read_archive(archive)
    entries = [entry for entry in report["directory_links"]["entries"]
               if entry["directory"] == "DSCR" and entry["status"] == "linked"
               and (selected is None or entry["id"] in selected)]
    if selected is not None and set(selected) != {entry["id"] for entry in entries}:
        raise ValueError("One or more selected global scripts are not linked")
    return audit_script_chunks(report, data, exe, [dict(entry, tag="SCRP") for entry in entries], "scripts")


def audit_room_scripts(archive, exe, selected=None):
    report, data = read_archive(archive)
    rooms = [room for room in report["scene_inventory"]["rooms"]
             if selected is None or room["room_id"] in selected]
    if selected is not None and set(selected) != {room["room_id"] for room in rooms}:
        raise ValueError("One or more selected rooms were not found")
    entries = [dict(chunk, room_id=room["room_id"], id=None)
               for room in rooms for chunk in room["local_script_chunks"]]
    return audit_script_chunks(report, data, exe, entries, "room_scripts")


def verb_entries(raw):
    cursor = 8
    entries = []
    while cursor < len(raw) and raw[cursor] != 0:
        if cursor + 3 > len(raw):
            raise ValueError("Truncated object verb table")
        entries.append({"verb": raw[cursor],
                        "chunk_offset": int.from_bytes(raw[cursor + 1:cursor + 3], "little")})
        cursor += 3
    if cursor == len(raw):
        raise ValueError("Unterminated object verb table")
    if any(not cursor < entry["chunk_offset"] < len(raw) for entry in entries):
        raise ValueError("Object verb entry offset is outside script data")
    return entries


def audit_object_scripts(archive, exe):
    report, data = read_archive(archive)
    entries = []
    for room in report["scene_inventory"]["rooms"]:
        for obj in room["objects"]:
            code = obj["code"]
            if code is None:
                continue
            entries.extend(dict(child, room_id=room["room_id"], id=obj["object_id"])
                           for child in code["verb_chunks"])
    return audit_script_chunks(report, data, exe, entries, "object_scripts")


def audit_script_chunks(report, data, exe, entries, result_key):
    rows = []
    with TemporaryDirectory(prefix="scummbucket-script-audit-") as directory:
        for entry in entries:
            offset, length = entry["source_offset"], entry["byte_length"]
            raw = data[offset:offset + length]
            tag = entry["tag"]
            body_start = 9 if tag == "LSCR" else 8
            row = {"id": entry["id"], "source_room": entry["room_id"], "source_offset": offset,
                   "source_length": length, "sha256": sha256(raw).hexdigest()}
            if result_key != "scripts":
                row["tag"] = tag
                if tag == "LSCR" and length >= body_start:
                    row["id"] = raw[8]
            rows.append(row)
            try:
                if not body_start <= length <= _MAX_SCRIPT_SIZE or len(raw) != length:
                    raise ValueError("Script size is outside descumm limits")
                minimum_offset = 0
                required_offsets = ()
                if tag == "VERB":
                    row["offset_base"] = "verb_chunk"
                    row["verb_entries"] = verb_entries(raw)
                    if not row["verb_entries"]:
                        row.update(status="no_verb_entries", relationships=[])
                        continue
                    required_offsets = tuple(entry["chunk_offset"] for entry in row["verb_entries"])
                    minimum_offset = min(required_offsets)
                    body_start = 0
                if length == body_start:
                    row.update(status="empty_body", relationships=[])
                    continue
                path = Path(directory) / f"{offset:08x}.{tag.lower()}"
                path.write_bytes(raw)
                result = subprocess.run([exe, *DESCUMM_FLAGS, str(path)], capture_output=True,
                                        text=True, encoding="utf-8", errors="replace", timeout=25)
                if result.returncode:
                    raise ValueError(f"descumm exited {result.returncode}: {result.stderr[:250]}")
                row["disassembly_sha256"] = sha256(result.stdout.encode("utf-8")).hexdigest()
                row["relationships"] = verified_operands(raw[body_start:], result.stdout,
                                                          minimum_offset=minimum_offset,
                                                          required_offsets=required_offsets)
                row["initialization_pairs"] = initialization_pairs(row["relationships"])
                row["status"] = "verified_instruction_operands"
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                row.update(status="failed", reason=str(exc))
    return {"schema": "mi2-script-relationships/1", "sources": report["sources"],
            "disassembler": {"flags": DESCUMM_FLAGS, "sha256": sha256(Path(exe).read_bytes()).hexdigest()},
            result_key: rows}


# ---------------------------------------------------------------------------
# Object operations and timing (SCUMM v4 and v5)
#
# Opcode numbers and operand encodings are ENGINE-SOURCE BACKED: ScummVM
# engines/scumm/script_v5.cpp (setupOpcodes, o5_setState, o5_drawObject,
# o5_setClass, o5_setOwnerOf, o5_pickupObject, o5_breakHere, o5_delay,
# o5_delayVariable, o5_wait) and script_v4.cpp (setupOpcodes, o4_pickupObject;
# v4 inherits the v5 table and decodes drawObject with GF_SMALL_HEADER),
# read at ScummVM commit 7d2709da5136866589f7602f5f5a7b17de03420e.
# Operands use the parallel-opcode mode bits PARAM_1 = 0x80, PARAM_2 = 0x40,
# PARAM_3 = 0x20; a set bit means a variable word (with 0x2000 marking an
# indexed variable that carries a second word).
# ---------------------------------------------------------------------------

ENGINE_SOURCE = {
    "project": "ScummVM", "commit": "7d2709da5136866589f7602f5f5a7b17de03420e",
    "files": ["engines/scumm/script_v5.cpp", "engines/scumm/script_v4.cpp",
              "engines/scumm/object.cpp", "engines/scumm/script.cpp", "engines/scumm/scumm.cpp"],
}
OBJECT_DESCUMM_FLAGS = {4: ("-4", "-o", "-h", "-i"), 5: DESCUMM_FLAGS}
_GOTO = re.compile(r"\bgoto ([0-9A-Fa-f]{1,8})\b")
_LINE = re.compile(r"^\[([0-9A-Fa-f]{1,8})\]\s+\(([0-9A-Fa-f]{2})\)\s?(.*)$", re.MULTILINE)
_VARIABLE_TEXT = re.compile(r"(?:Var|Local|Bit|VAR)\[[^\[\]]*\]")
_NAMED_VARIABLE = re.compile(r"\bVAR_[A-Z0-9_]+")
WAIT_KINDS = {1: "actor", 2: "message", 3: "camera", 4: "sentence"}


def object_operation_name(opcode, version):
    """The object-changing operation an opcode performs, or None."""
    if opcode & 0x3F == 0x07:
        return "setState"
    if opcode & 0x3F == 0x29:
        return "setOwnerOf"
    if opcode & 0x7F == 0x5D:
        return "setClass"
    if version >= 5:
        if opcode & 0x3F == 0x05:
            return "drawObject"
        if opcode & 0x3F == 0x25:
            return "pickupObject"
    else:
        if opcode & 0x1F == 0x05:
            return "drawObject"
        if opcode & 0x7F == 0x50:
            return "pickupObject"
    return None


def sound_operation_name(opcode):
    """Sound operation of a v4/v5 opcode (script_v5.cpp setupOpcodes; v4 inherits these).

    0x1C/0x9C o5_startSound, 0x3C/0xBC o5_stopSound and 0x02/0x82 o5_startMusic take one
    byte-or-variable sound number (PARAM_1); 0x20 o5_stopMusic takes none and stops every
    sound. 0xA0 is stopObjectCode, not a parallel stopMusic.
    """
    if opcode == 0x20:
        return "stopMusic"
    return SOUND_OPS.get(opcode & 0x7F)


def variable_name(word):
    """descumm's spelling of a direct variable reference (ScummEngine::readVar)."""
    if word & 0x8000:
        return f"Bit[{word & 0x7FFF}]"
    if word & 0x4000:
        return f"Local[{word & 0xFFF}]"
    return f"Var[{word & 0x1FFF}]"


def object_operand(body, cursor, limit, variable, width=1):
    """Like read_operand, but keeps the variable a runtime operand refers to."""
    if not variable:
        if cursor + width > limit:
            raise ValueError(f"Truncated immediate operand at {cursor:#x}")
        return {"mode": "constant", "value": int.from_bytes(body[cursor:cursor + width], "little")}, cursor + width
    if cursor + 2 > limit:
        raise ValueError(f"Truncated variable operand at {cursor:#x}")
    word = int.from_bytes(body[cursor:cursor + 2], "little")
    if word & 0x2000:
        if cursor + 4 > limit:
            raise ValueError(f"Truncated indexed operand at {cursor:#x}")
        return {"mode": "variable", "variable": None, "indexed": True}, cursor + 4
    return {"mode": "variable", "variable": variable_name(word)}, cursor + 2


def _decode_object_operation(body, offset, limit, opcode, version, name):
    cursor = offset + 1
    operands = {}

    def take(key, mode_bit, width, mode_source=opcode):
        nonlocal cursor
        operands[key], cursor = object_operand(body, cursor, limit, bool(mode_source & mode_bit), width)

    take("object", 0x80, 2)
    if name == "setState":
        take("state", 0x40, 1)
    elif name == "setOwnerOf":
        take("owner", 0x40, 1)
    elif name == "pickupObject":
        if version >= 5:
            take("room", 0x40, 1)
        operands["state"] = {"mode": "implied", "value": 1}
    elif name == "setClass":
        classes = []
        while True:
            if cursor >= limit:
                raise ValueError(f"Missing setClass terminator at {offset:#x}")
            sub = body[cursor]
            cursor += 1
            if sub == 0xFF:
                break
            value, cursor = object_operand(body, cursor, limit, bool(sub & 0x80), 2)
            classes.append(value)
        operands["classes"] = classes
    elif name == "drawObject":
        if version >= 5:
            if cursor >= limit:
                raise ValueError(f"Missing drawObject subopcode at {offset:#x}")
            sub = body[cursor]
            cursor += 1
            kind = sub & 0x1F
            if kind == 1:
                take("x", 0x80, 2, sub)
                take("y", 0x40, 2, sub)
                operands["state"] = {"mode": "implied", "value": 1}
            elif kind == 2:
                take("state", 0x80, 2, sub)
            elif kind == 0x1F:
                operands["state"] = {"mode": "implied", "value": 1}
            else:
                raise ValueError(f"Unknown drawObject subopcode {sub:#x} at {offset:#x}")
        else:
            take("x", 0x40, 2)
            take("y", 0x20, 2)
            operands["state"] = {"mode": "implied", "value": 1}
    if cursor != limit:
        raise ValueError(f"{name} at {offset:#x} consumed {cursor - offset} bytes, "
                         f"descumm placed the next instruction {limit - offset} bytes on")
    return operands


def _decode_timing(body, offset, limit, opcode):
    if opcode == 0x80:
        return {"operation": "breakHere", "frames": 1}
    if opcode == 0x2E:
        if offset + 4 > limit:
            raise ValueError(f"Truncated delay at {offset:#x}")
        return {"operation": "delay", "jiffies": int.from_bytes(body[offset + 1:offset + 4], "little")}
    if opcode == 0x2B:
        operand, _ = object_operand(body, offset + 1, limit, True, 2)
        return {"operation": "delayVariable", "variable": operand.get("variable")}
    if opcode == 0xAE:
        if offset + 2 > limit:
            raise ValueError(f"Truncated wait at {offset:#x}")
        return {"operation": "wait", "wait": WAIT_KINDS.get(body[offset + 1] & 0x1F, "unknown")}
    return None


def operand_constants(operands):
    """Constant operand values in the order descumm prints them."""
    values = []
    for key, operand in operands.items():
        for item in operand if key == "classes" else (operand,):
            if item["mode"] == "constant":
                values.append(item["value"])
    return values


def printed_numbers(text):
    """Numbers descumm printed outside variable references."""
    previous = None
    while previous != text:
        previous, text = text, _VARIABLE_TEXT.sub("", text)
    return [int(value) for value in re.findall(r"\d+", _NAMED_VARIABLE.sub("", text))]


def disassembly_lines(output):
    return {int(found[1], 16): found[3].strip() for found in _LINE.finditer(output)}


def object_events(body, output, version, *, minimum_offset=0, required_offsets=()):
    """Object operations, timing and control flow at descumm-verified instruction starts.

    Every boundary must be an emitted descumm instruction whose opcode byte matches the
    original bytes; object operands are decoded from the original bytes between that
    boundary and the next one, and the constants are compared with descumm's text.
    """
    if version not in (4, 5):
        raise ValueError(f"Unsupported SCUMM version {version}")
    starts = verified_starts(body, output, minimum_offset=minimum_offset, required_offsets=required_offsets)
    lines = disassembly_lines(output)
    ordered = sorted(starts)
    events = []
    for index, offset in enumerate(ordered):
        opcode = starts[offset]
        limit = ordered[index + 1] if index + 1 < len(ordered) else len(body)
        text = lines.get(offset, "")
        base = {"offset": offset, "opcode": opcode, "text": text}
        target = _GOTO.search(text)
        if target:
            events.append(dict(base, kind="control", operation="goto", target=int(target[1], 16)))
            continue
        if opcode in (0x00, 0xA0):
            events.append(dict(base, kind="control", operation="stopObjectCode"))
            continue
        name = object_operation_name(opcode, version)
        if name:
            operands = _decode_object_operation(body, offset, limit, opcode, version, name)
            events.append(dict(base, kind="object", operation=name, operands=operands,
                               text_agrees=operand_constants(operands) == printed_numbers(text.split("(", 1)[-1])))
            continue
        sound = sound_operation_name(opcode)
        if sound:
            operands = {}
            cursor = offset + 1
            if sound != "stopMusic":
                operands["sound"], cursor = object_operand(body, cursor, limit, bool(opcode & 0x80), 1)
            if cursor != limit:
                raise ValueError(f"{sound} at {offset:#x} consumed {cursor - offset} bytes, "
                                 f"descumm placed the next instruction {limit - offset} bytes on")
            events.append(dict(base, kind="sound", operation=sound, operands=operands,
                               text_agrees=operand_constants(operands) == printed_numbers(text.split("(", 1)[-1])))
            continue
        timing = _decode_timing(body, offset, limit, opcode)
        if timing:
            events.append(dict(base, kind="timing", **timing))
            continue
        called = re.match(r"(startScript|chainScript|startObject)\((\d+)?", text)
        if called:
            row = dict(base, kind="call", operation=called[1])
            if called[1] == "startObject":
                # o5_startObject: object word (PARAM_1), verb byte (PARAM_2), word varargs.
                row.update(_decode_call_operands(body, offset, limit, opcode, (("object", 0x80, 2), ("verb", 0x40, 1)),
                                                 text))
            else:
                if called[2] is not None and not opcode & 0x80:
                    row["script"] = int(called[2])
                row.update(_decode_call_operands(body, offset, limit, opcode, (("script_operand", 0x80, 1),), text))
            events.append(row)
            continue
        scene = scene_event(body, offset, limit, opcode, text, version)
        if scene is not None:
            events.append(dict(base, **scene))
            continue
        events.append(dict(base, kind="other"))
    return events


# ---------------------------------------------------------------------------
# Actors, verbs, script calls and cutscenes (SCUMM v4 and v5)
#
# ENGINE-SOURCE BACKED, ScummVM tree TOOLS\ScummVM-MI2-iMUSE-Trace-20261128:
#   script_v5.cpp  setupOpcodes (opcode families below), o5_actorOps (subopcode
#                  switch and the GF_SMALL_HEADER convertTable), o5_verbOps,
#                  o5_putActor, o5_putActorAtObject, o5_putActorInRoom,
#                  o5_walkActorTo, o5_walkActorToObject, o5_walkActorToActor,
#                  o5_animateActor, o5_faceActor, o5_loadRoom, o5_loadRoomWithEgo,
#                  o5_startScript, o5_chainScript, o5_startObject, o5_stopScript,
#                  o5_cutscene, o5_endCutscene, o5_beginOverride, getWordVararg,
#                  getVarOrDirectByte / getVarOrDirectWord (words are signed).
#   script_v4.cpp  ScummEngine_v4::setupOpcodes inherits all of these unchanged.
#   scumm.cpp      ScummEngine_v4 constructor: GF_SMALL_HEADER is always set for v4,
#                  so v4 actorOps subopcodes go through convertTable.
#   script.cpp     ScummEngine::resStrLen (0xFF escapes; codes other than 1, 2, 3 and 8
#                  carry two more bytes) for actor and verb names.
#   string.cpp     convertMessageToString: 0xFE is also an escape in v4-v6 text.
#   actor.cpp      Actor::animateActor (chore = 0x3F - (anim >> 2) + 2; 2 stop,
#                  3 set direction, 4 turn, else start animation; oldDirToNewDir).
# ---------------------------------------------------------------------------

# Converted subopcode -> (descumm name, record key, operand widths). Width 2 is a signed word.
ACTOR_SUBOPS = {
    0: ("Dummy", "dummy", (1,)), 1: ("Costume", "costume", (1,)), 2: ("WalkSpeed", "walk_speed", (1, 1)),
    3: ("Sound", "sound", (1,)), 4: ("WalkAnimNr", "walk_frame", (1,)), 5: ("TalkAnimNr", "talk_frames", (1, 1)),
    6: ("StandAnimNr", "stand_frame", (1,)), 7: ("Animation", "animation", (1, 1, 1)), 8: ("Init", "init", ()),
    9: ("Elevation", "elevation", (2,)), 10: ("AnimationDefault", "animation_default", ()),
    11: ("Palette", "palette", (1, 1)), 12: ("TalkColor", "talk_color", (1,)), 13: ("Name", "name", "string"),
    14: ("InitAnimNr", "init_frame", (1,)), 16: ("Width", "width", (1,)), 17: ("Scale", "scale", (1, 1)),
    18: ("NeverZClip", "never_zclip", ()), 19: ("SetZClip", "always_zclip", (1,)),
    20: ("IgnoreBoxes", "ignore_boxes", ()), 21: ("FollowBoxes", "follow_boxes", ()),
    22: ("AnimSpeed", "animation_speed", (1,)), 23: ("Shadow", "shadow", (1,)),
}
# o5_actorOps convertTable, applied as (sub & 0xE0) | table[(sub & 0x1F) - 1] for GF_SMALL_HEADER.
V4_ACTOR_CONVERT = (1, 0, 0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20)
VERB_SUBOPS = {
    1: ("Image", "image_object", (2,)), 2: ("Text", "name", "string"), 3: ("Color", "color", (1,)),
    4: ("HiColor", "hicolor", (1,)), 5: ("SetXY", "position", (2, 2)), 6: ("On", "on", ()),
    7: ("Off", "off", ()), 8: ("Delete", "delete", ()), 9: ("New", "new", ()),
    16: ("DimColor", "dimcolor", (1,)), 17: ("Dim", "dim", ()), 18: ("Key", "key", (1,)),
    19: ("Center", "center", ()), 20: ("SetToString", "string_resource", (2,)),
    22: ("SetToObject", "object_image", (2, 1)), 23: ("BackColor", "backcolor", (1,)),
}
# family test, operation, kind, operands as (key, mode bit or None for a fixed operand, width)
SCENE_OPS = (
    (lambda op: op & 0x1F == 0x01, "putActor", "actor", (("actor", 0x80, 1), ("x", 0x40, 2), ("y", 0x20, 2))),
    (lambda op: op & 0x1F == 0x1E, "walkActorTo", "actor", (("actor", 0x80, 1), ("x", 0x40, 2), ("y", 0x20, 2))),
    (lambda op: op & 0x3F == 0x0E, "putActorAtObject", "actor", (("actor", 0x80, 1), ("object", 0x40, 2))),
    (lambda op: op & 0x3F == 0x36, "walkActorToObject", "actor", (("actor", 0x80, 1), ("object", 0x40, 2))),
    (lambda op: op & 0x3F == 0x0D, "walkActorToActor", "actor",
     (("actor", 0x80, 1), ("target_actor", 0x40, 1), ("distance", None, 1))),
    (lambda op: op & 0x3F == 0x11, "animateActor", "actor", (("actor", 0x80, 1), ("animation", 0x40, 1))),
    (lambda op: op & 0x3F == 0x2D, "putActorInRoom", "actor", (("actor", 0x80, 1), ("room", 0x40, 1))),
    (lambda op: op & 0x3F == 0x09, "faceActor", "actor", (("actor", 0x80, 1), ("object", 0x40, 2))),
    (lambda op: op & 0x3F == 0x24, "loadRoomWithEgo", "room",
     (("object", 0x80, 2), ("room", 0x40, 1), ("x", None, 2), ("y", None, 2))),
    (lambda op: op & 0x7F == 0x72, "loadRoom", "room", (("room", 0x80, 1),)),
    (lambda op: op & 0x7F == 0x62, "stopScript", "script", (("script", 0x80, 1),)),
    # o5_setCameraAt: camera centre x word (PARAM_1); clamped by VAR_CAMERA_MIN_X/MAX_X.
    (lambda op: op & 0x7F == 0x32, "setCameraAt", "camera", (("x", 0x80, 2),)),
    (lambda op: op & 0x7F == 0x52, "actorFollowCamera", "camera", (("actor", 0x80, 1),)),
)
_STRING_SUBOPS = ("Name", "Text")


def signed_operand(body, cursor, limit, variable, width):
    """object_operand, with immediate words read as signed (fetchScriptWordSigned)."""
    operand, cursor = object_operand(body, cursor, limit, variable, width)
    if operand["mode"] == "constant" and width == 2 and operand["value"] >= 0x8000:
        operand["value"] -= 0x10000
    return operand, cursor


def script_string(body, cursor, limit):
    """A script string as resStrLen measures it: raw bytes, end cursor and whether 0xFF escapes occur."""
    start, escapes = cursor, False
    while True:
        if cursor >= limit:
            raise ValueError(f"Unterminated string at {start:#x}")
        byte = body[cursor]
        cursor += 1
        if byte == 0:
            return body[start:cursor - 1], cursor, escapes
        if byte == 0xFF:
            escapes = True
            if cursor >= limit:
                raise ValueError(f"Truncated string escape at {cursor:#x}")
            code = body[cursor]
            cursor += 1 if code in (1, 2, 3, 8) else 3


def descumm_string(raw):
    """How descumm prints an escape-free string: printable ASCII as is, other bytes as \\xNN."""
    return "".join(chr(byte) if 0x20 <= byte < 0x7F else f"\\x{byte:02X}" for byte in raw)


def string_operand(raw, escapes):
    """A string operand. ``escapes`` marks 0xFF codes and 0xFE codes, which string.cpp
    (convertMessageToString) also treats as escapes in v4-v6; their text is not plain."""
    text = raw.decode("latin-1")
    return {"mode": "string", "value": text, "escapes": escapes or 0xFE in raw}


def split_top(text):
    """Split at top-level commas, ignoring commas inside brackets, parentheses and quotes."""
    parts, depth, quoted, escape, current = [], 0, False, False, []
    for char in text:
        if quoted:
            current.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                quoted = False
            continue
        if char == '"':
            quoted = True
        elif char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    tail = "".join(current).strip()
    if tail or parts:
        parts.append(tail)
    return parts


def parse_call(text):
    """'Name(args);' -> (Name, args) for descumm's printed instruction text, or (None, None)."""
    found = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\((.*)\)\s*;?\s*$", text, re.S)
    return (found[1], found[2]) if found else (None, None)


def signed_numbers(text):
    """Signed numbers descumm printed outside variable references."""
    previous = None
    while previous != text:
        previous, text = text, _VARIABLE_TEXT.sub("", text)
    return [int(value) for value in re.findall(r"-?\d+", _NAMED_VARIABLE.sub("", text))]


def constants(operands):
    return [operand["value"] for operand in operands.values()
            if isinstance(operand, dict) and operand.get("mode") == "constant"]


def _decode_operands(body, cursor, limit, opcode, spec):
    operands = {}
    for key, bit, width in spec:
        if bit is None:
            if cursor + width > limit:
                raise ValueError(f"Truncated fixed operand at {cursor:#x}")
            value = int.from_bytes(body[cursor:cursor + width], "little", signed=width == 2)
            operands[key] = {"mode": "constant", "value": value}
            cursor += width
        else:
            operands[key], cursor = signed_operand(body, cursor, limit, bool(opcode & bit), width)
    return operands, cursor


def _decode_vararg(body, cursor, limit):
    """getWordVararg: (mode byte, word-or-variable)* terminated by 0xFF."""
    values = []
    while True:
        if cursor >= limit:
            raise ValueError(f"Missing vararg terminator at {cursor:#x}")
        mode = body[cursor]
        cursor += 1
        if mode == 0xFF:
            return values, cursor
        value, cursor = signed_operand(body, cursor, limit, bool(mode & 0x80), 2)
        values.append(value)


def _decode_call_operands(body, offset, limit, opcode, spec, text):
    """Operands and varargs of startScript/chainScript/startObject, checked against descumm."""
    try:
        operands, cursor = _decode_operands(body, offset + 1, limit, opcode, spec)
        args, cursor = _decode_vararg(body, cursor, limit)
        if cursor != limit:
            raise ValueError(f"call at {offset:#x} consumed {cursor - offset} bytes, "
                             f"descumm placed the next instruction {limit - offset} bytes on")
    except ValueError as exc:
        return {"decode_error": str(exc), "text_agrees": False}
    expected = constants(operands) + [arg["value"] for arg in args if arg["mode"] == "constant"]
    _, printed = parse_call(text)
    out = {"operands": operands, "args": args,
           "text_agrees": printed is not None and signed_numbers(printed) == expected}
    if "object" in operands:
        out["object"] = operands["object"].get("value") if operands["object"]["mode"] == "constant" else None
        out["verb"] = operands["verb"].get("value") if operands["verb"]["mode"] == "constant" else None
    return out


def _decode_list_op(body, offset, limit, opcode, version, verb):
    """actorOps / verbOps: head operand, then subopcodes until 0xFF."""
    head, cursor = signed_operand(body, offset + 1, limit, bool(opcode & 0x80), 1)
    subops = []
    while True:
        if cursor >= limit:
            raise ValueError(f"Missing {'verbOps' if verb else 'actorOps'} terminator at {offset:#x}")
        raw = body[cursor]
        cursor += 1
        if raw == 0xFF:
            break
        sub = raw
        if not verb and version == 4:
            index = (raw & 0x1F) - 1
            if not 0 <= index < len(V4_ACTOR_CONVERT):
                raise ValueError(f"v4 actorOps subopcode {raw:#x} has no convertTable entry at {cursor - 1:#x}")
            sub = (raw & 0xE0) | V4_ACTOR_CONVERT[index]
        table = VERB_SUBOPS if verb else ACTOR_SUBOPS
        entry = table.get(sub & 0x1F)
        if entry is None:
            raise ValueError(f"Unknown {'verbOps' if verb else 'actorOps'} subopcode {raw:#x} at {cursor - 1:#x}")
        name, key, widths = entry
        if not verb and version == 4 and sub & 0x1F == 17:
            widths = (1,)  # o5_actorOps SO_ACTOR_SCALE: one byte in version 4
        row = {"name": name, "key": key, "subopcode": raw, "operands": []}
        if widths == "string":
            raw_text, cursor, escapes = script_string(body, cursor, limit)
            row["operands"].append(string_operand(raw_text, escapes))
        else:
            for bit, width in zip((0x80, 0x40, 0x20), widths):
                operand, cursor = signed_operand(body, cursor, limit, bool(sub & bit), width)
                row["operands"].append(operand)
        subops.append(row)
    if cursor != limit:
        raise ValueError(f"{'verbOps' if verb else 'actorOps'} at {offset:#x} consumed {cursor - offset} bytes, "
                         f"descumm placed the next instruction {limit - offset} bytes on")
    return head, subops


def _list_agreement(text, head, subops):
    """(numbers agree, strings agree or None when not comparable) for actorOps/verbOps text."""
    _, args = parse_call(text)
    if args is None:
        return False, None
    parts = split_top(args)
    if len(parts) != 2 or not parts[1].startswith("[") or not parts[1].endswith("]"):
        return False, None
    if signed_numbers(parts[0]) != constants({"head": head}):
        return False, None
    items = split_top(parts[1][1:-1])
    if len(items) != len(subops):
        return False, None
    strings = None
    for item, sub in zip(items, subops):
        name, inner = parse_call(item)
        if name != sub["name"]:
            return False, None
        if sub["name"] in _STRING_SUBOPS and sub["operands"] and sub["operands"][0]["mode"] == "string":
            operand = sub["operands"][0]
            raw = operand["value"].encode("latin-1")
            if operand["escapes"] or b'"' in raw or b"\\" in raw:
                continue  # descumm expands escapes into calls; not compared
            agrees = inner == f'"{descumm_string(raw)}"'
            strings = agrees if strings is None else strings and agrees
            continue
        values = [operand["value"] for operand in sub["operands"] if operand["mode"] == "constant"]
        if signed_numbers(inner) != values:
            return False, None
    return True, strings


def scene_event(body, offset, limit, opcode, text, version):
    """Actor, verb, room, script and cutscene instructions, or None.

    Decode failures are kept on the event (``decode_error``) instead of failing the script,
    so the existing object-state evidence never depends on these decoders.
    """
    if opcode & 0x7F in (0x13, 0x7A):
        verb = opcode & 0x7F == 0x7A
        out = {"kind": "verb" if verb else "actor", "operation": "verbOps" if verb else "actorOps"}
        try:
            head, subops = _decode_list_op(body, offset, limit, opcode, version, verb)
        except ValueError as exc:
            return dict(out, decode_error=str(exc), text_agrees=False)
        agrees, strings = _list_agreement(text, head, subops)
        return dict(out, operands={"verb" if verb else "actor": head}, subops=subops,
                    text_agrees=agrees, string_agrees=strings)
    if opcode == 0x40:
        out = {"kind": "cutscene", "operation": "cutscene"}
        try:
            args, cursor = _decode_vararg(body, offset + 1, limit)
            if cursor != limit:
                raise ValueError(f"cutscene at {offset:#x} does not fill the descumm span")
        except ValueError as exc:
            return dict(out, decode_error=str(exc), text_agrees=False)
        _, printed = parse_call(text)
        return dict(out, args=args, text_agrees=printed is not None and signed_numbers(printed) == [
            arg["value"] for arg in args if arg["mode"] == "constant"])
    if opcode == 0xC0:
        return {"kind": "cutscene", "operation": "endCutscene", "text_agrees": limit == offset + 1}
    if opcode == 0x58:
        if limit != offset + 2:
            return {"kind": "cutscene", "operation": "override", "decode_error": "override span", "text_agrees": False}
        operation = "beginOverride" if body[offset + 1] else "endOverride"
        return {"kind": "cutscene", "operation": operation, "text_agrees": text.startswith(operation)}
    if opcode & 0x3F == 0x33 and offset + 1 < limit and body[offset + 1] & 0x1F == 1:
        # o5_roomOps SO_ROOM_SCROLL (v4 and v5: the subopcode byte comes first and its bits
        # 0x80/0x40 say whether min/max are variables; only v3 reads them before it).
        out = {"kind": "camera", "operation": "roomScroll"}
        sub = body[offset + 1]
        try:
            low, cursor = signed_operand(body, offset + 2, limit, bool(sub & 0x80), 2)
            high, cursor = signed_operand(body, cursor, limit, bool(sub & 0x40), 2)
            if cursor != limit:
                raise ValueError(f"roomScroll at {offset:#x} does not fill the descumm span")
        except ValueError as exc:
            return dict(out, decode_error=str(exc), text_agrees=False)
        operands = {"min_x": low, "max_x": high}
        name, printed = parse_call(text)
        return dict(out, operands=operands, text_agrees=name == "RoomScroll" and printed is not None
                    and signed_numbers(printed) == constants(operands))
    for test, name, kind, spec in SCENE_OPS:
        if not test(opcode):
            continue
        out = {"kind": kind, "operation": name}
        try:
            operands, cursor = _decode_operands(body, offset + 1, limit, opcode, spec)
            if cursor != limit:
                raise ValueError(f"{name} at {offset:#x} consumed {cursor - offset} bytes, "
                                 f"descumm placed the next instruction {limit - offset} bytes on")
        except ValueError as exc:
            return dict(out, decode_error=str(exc), text_agrees=False)
        _, printed = parse_call(text)
        return dict(out, operands=operands,
                    text_agrees=printed is not None and signed_numbers(printed) == constants(operands))
    return None


# ---------------------------------------------------------------------------
# Object tests and result probes used as conditions (SCUMM v4 and v5)
#
# ENGINE-SOURCE BACKED, ScummVM tree TOOLS\ScummVM-MI2-iMUSE-Trace-20261128:
#   script_v4.cpp  ScummEngine_v4::setupOpcodes: 0x0F/0x4F/0x8F/0xCF o4_ifState,
#                  0x2F/0x6F/0xAF/0xEF o4_ifNotState (object word PARAM_1, state byte
#                  PARAM_2, then a jump word; jumpRelative(getState(a) == b) / (!= b)).
#   script_v5.cpp  0x1D/0x9D o5_ifClassOfIs (object word PARAM_1, then (byte, class word
#                  with that byte's PARAM_1) pairs until 0xFF, then a jump word; a class with
#                  0x80 must be set, one without must be clear), 0x10/0x90 o5_getObjectOwner
#                  and (v5 only) 0x0F/0x8F o5_getObjectState (getResultPos, then the object
#                  word PARAM_1); ScummEngine_v5::jumpRelative (the jump is taken when the
#                  condition is false, so descumm prints ``unless (condition) goto``).
# ---------------------------------------------------------------------------

def _jump_target(body, cursor, limit):
    if cursor + 2 > limit:
        raise ValueError(f"Truncated jump offset at {cursor:#x}")
    return cursor + 2 + int.from_bytes(body[cursor:cursor + 2], "little", signed=True), cursor + 2


def _result_word(body, cursor, limit):
    if cursor + 2 > limit:
        raise ValueError(f"Truncated result variable at {cursor:#x}")
    word = int.from_bytes(body[cursor:cursor + 2], "little")
    return cursor + (4 if word & 0x2000 else 2)


def decode_condition(body, offset, limit, opcode, text, version):
    """An object-state/class test or a getObjectOwner/getObjectState probe, or None.

    Returns the decoded operands, the jump target when there is one, and ``verified``: the bytes
    fill descumm's span exactly and their constants (and jump target) equal descumm's text.
    """
    low = opcode & 0x7F
    row = {"offset": offset, "opcode": opcode, "text": text}
    try:
        if version == 4 and opcode & 0x3F in (0x0F, 0x2F):
            row["test"] = "state"
            row["comparison"] = "==" if opcode & 0x3F == 0x0F else "!="
            row["object"], cursor = object_operand(body, offset + 1, limit, bool(opcode & 0x80), 2)
            row["value"], cursor = object_operand(body, cursor, limit, bool(opcode & 0x40), 1)
            row["target"], cursor = _jump_target(body, cursor, limit)
            found = re.match(r"^unless \(getState\((.*)\) (?:==|!=) (.*)\) goto ([0-9A-Fa-f]+);$", text)
            agrees = bool(found) and int(found[3], 16) == row["target"] \
                and printed_numbers(found[1]) + printed_numbers(found[2]) == operand_constants(
                    {"object": row["object"], "value": row["value"]})
        elif low == 0x1D:
            row["test"] = "class"
            row["object"], cursor = object_operand(body, offset + 1, limit, bool(opcode & 0x80), 2)
            classes = []
            while True:
                if cursor >= limit:
                    raise ValueError(f"Missing ifClassOfIs terminator at {offset:#x}")
                sub = body[cursor]
                cursor += 1
                if sub == 0xFF:
                    break
                value, cursor = object_operand(body, cursor, limit, bool(sub & 0x80), 2)
                classes.append(value)
            row["classes"] = classes
            row["target"], cursor = _jump_target(body, cursor, limit)
            found = re.match(r"^unless \(classOfIs\((.*)\)\) goto ([0-9A-Fa-f]+);$", text)
            agrees = bool(found) and int(found[2], 16) == row["target"] \
                and printed_numbers(found[1]) == operand_constants({"object": row["object"], "classes": classes})
        elif low == 0x10 or (version >= 5 and low == 0x0F):
            row["probe"] = "owner" if low == 0x10 else "state"
            cursor = _result_word(body, offset + 1, limit)
            row["object"], cursor = object_operand(body, cursor, limit, bool(opcode & 0x80), 2)
            found = re.match(r"^\S+ = (?:getObjectOwner|getObjectState)\((.*)\);$", text)
            agrees = bool(found) and printed_numbers(found[1]) == operand_constants({"object": row["object"]})
        else:
            return None
        if cursor != limit:
            raise ValueError(f"consumed {cursor - offset} bytes, descumm placed the next instruction "
                             f"{limit - offset} bytes on")
    except ValueError as exc:
        return dict(row, verified=False, reason=str(exc))
    return dict(row, verified=agrees, reason=None if agrees else "differs from descumm text")


def animation_command(value):
    """Actor::animateActor meaning of a v3-v6 animateActor operand."""
    chore = 0x3F - (value >> 2) + 2
    direction = (270, 90, 180, 0)[value & 3]
    if chore == 2:
        return {"command": "stop_walking"}
    if chore == 3:
        return {"command": "set_direction", "direction": direction}
    if chore == 4:
        return {"command": "turn_to_direction", "direction": direction}
    return {"command": "start_animation", "frame": value}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--descumm", default="descumm")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--script", type=int, action="append")
    selection.add_argument("--room", type=int, action="append")
    selection.add_argument("--room-scripts", action="store_true")
    selection.add_argument("--object-scripts", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        exe = shutil.which(args.descumm)
        if exe is None:
            raise ValueError("descumm executable was not found")
        if args.output.exists():
            raise FileExistsError(args.output)
        if args.object_scripts:
            report = audit_object_scripts(args.archive, exe)
            rows = report["object_scripts"]
        elif args.room or args.room_scripts:
            report = audit_room_scripts(args.archive, exe, args.room)
            rows = report["room_scripts"]
        else:
            report = audit_global_scripts(args.archive, exe, args.script)
            rows = report["scripts"]
        _write_new_verified(args.output, (json.dumps(report, indent=2) + "\n").encode("utf-8"))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Script audit error: {exc}\n")
    failures = sum(row["status"] == "failed" for row in rows)
    print(f"Audited {len(rows)} scripts with {failures} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
