"""Verify extraction-relevant operands against v5 SCRIPT bytes and descumm output."""

import argparse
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


def byte_operand(body, cursor, limit, variable):
    if not variable:
        if cursor >= limit:
            raise ValueError(f"Truncated immediate operand at {cursor:#x}")
        return {"mode": "constant", "value": body[cursor]}, cursor + 1
    if cursor + 2 > limit:
        raise ValueError(f"Truncated variable operand at {cursor:#x}")
    word = int.from_bytes(body[cursor:cursor + 2], "little")
    cursor += 4 if word & 0x2000 else 2
    if cursor > limit:
        raise ValueError(f"Truncated indexed operand at {cursor:#x}")
    return {"mode": "runtime_variable"}, cursor


def verified_operands(body, output):
    if len(output) > 4 * 1024 * 1024 or not output.strip().endswith("END"):
        raise ValueError("Incomplete or oversized descumm output")
    if re.search(r"(?im)^\s*(?:error:|unknown opcode|invalid opcode)", output):
        raise ValueError("descumm reported a disassembly error")
    starts, anomalies = _parse_instruction_starts(output)
    if not starts or anomalies:
        raise ValueError("Missing or ambiguous descumm instruction boundaries")
    if any(offset >= len(body) or body[offset] != opcode for offset, opcode in starts.items()):
        raise ValueError("descumm instruction boundary disagrees with source bytes")
    ordered = sorted(starts)
    rows = []
    for index, offset in enumerate(ordered):
        opcode = starts[offset]
        limit = ordered[index + 1] if index + 1 < len(ordered) else len(body)
        sound_name = SOUND_OPS.get(opcode & 0x7F)
        cursor = offset + 1
        operands = {}
        subopcode_offset = None
        if sound_name:
            operation = sound_name
            modes = (bool(opcode & 0x80),)
            names = ("sound_id",)
        elif opcode & 0x3F == 0x11:
            operation = "animateActor"
            modes = (bool(opcode & 0x80), bool(opcode & 0x40))
            names = ("actor_id", "animation_command")
        elif opcode & 0x3F == 0x2D:
            operation = "putActorInRoom"
            modes = (bool(opcode & 0x80), bool(opcode & 0x40))
            names = ("actor_id", "room_id")
        elif opcode in (0x13, 0x53, 0x93, 0xD3):
            operands["actor_id"], cursor = byte_operand(body, cursor, limit, bool(opcode & 0x80))
            if cursor >= limit:
                raise ValueError(f"Missing ActorOps subopcode at {offset:#x}")
            subopcode = body[cursor]
            # Only the first subopcode is independently aligned here. Subsequent
            # suboperations may have variable-width operands.
            if subopcode == 0xFF or subopcode & 0x1F != 1:
                continue
            subopcode_offset = cursor
            cursor += 1
            operation, names, modes = "setActorCostume", ("costume_id",), (bool(subopcode & 0x80),)
        else:
            continue
        for name, variable in zip(names, modes):
            operands[name], cursor = byte_operand(body, cursor, limit, variable)
        row = {"body_offset": offset, "opcode": opcode, "operation": operation,
               "operands": operands, "runtime_verified": False}
        if subopcode_offset is not None:
            row["subopcode_body_offset"] = subopcode_offset
        rows.append(row)
    return rows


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
            if result_key == "room_scripts":
                row["tag"] = tag
                if tag == "LSCR" and length >= body_start:
                    row["id"] = raw[8]
            rows.append(row)
            try:
                if not body_start <= length <= _MAX_SCRIPT_SIZE or len(raw) != length:
                    raise ValueError("Script size is outside descumm limits")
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
                row["relationships"] = verified_operands(raw[body_start:], result.stdout)
                row["status"] = "verified_instruction_operands"
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                row.update(status="failed", reason=str(exc))
    return {"schema": "mi2-script-relationships/1", "sources": report["sources"],
            "disassembler": {"flags": DESCUMM_FLAGS, "sha256": sha256(Path(exe).read_bytes()).hexdigest()},
            result_key: rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--descumm", default="descumm")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--script", type=int, action="append")
    selection.add_argument("--room", type=int, action="append")
    selection.add_argument("--room-scripts", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        exe = shutil.which(args.descumm)
        if exe is None:
            raise ValueError("descumm executable was not found")
        if args.output.exists():
            raise FileExistsError(args.output)
        if args.room or args.room_scripts:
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
