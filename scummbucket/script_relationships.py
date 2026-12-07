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
            if called[2] is not None and not opcode & 0x80:
                row["script"] = int(called[2])
            events.append(row)
            continue
        events.append(dict(base, kind="other"))
    return events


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
