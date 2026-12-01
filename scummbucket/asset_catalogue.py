"""Build and query a portable metadata catalogue from a native coverage report."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from .extraction import _write_new_verified


SCHEMA = "mi2-asset-catalogue/1"
KINDS = ("room", "object", "costume", "font", "script", "sound")
COVERAGE_FIELDS = {
    "room": ("rooms", "room_masks", "palette_cycle_records", "rooms_with_palette_cycles", "local_script_chunks"),
    "object": ("objects", "object_states", "object_masks_decoded"),
    "costume": ("costumes", "costume_directional_entries", "costumes_with_direct_pose",
                "costumes_with_multitick_pose", "costume_stateful_cold_start"),
    "font": ("fonts", "glyph_references_decoded"),
    "script": ("scripts",),
    "sound": ("sounds", "sound_containers", "sound_renditions"),
}


def asset_key(kind, resource_id, room=None):
    if kind == "object":
        return f"object:{room}:{resource_id}"
    return f"{kind}:{resource_id}"


def room_references(kind, metadata):
    room = metadata.get("room") if kind == "object" else metadata.get("source_room")
    return [] if room is None else [asset_key("room", room)]


def verify_chunk_evidence(key, chunks, evidence):
    expected = {(item["tag"], item["source_offset"], item["byte_length"]) for item in chunks}
    audited = {(item["tag"], item["source_offset"], item["source_length"]) for item in evidence}
    if len(audited) != len(evidence) or not audited.issubset(expected):
        raise ValueError(f"Script audit provenance mismatch for {key}")


def build_catalogue(report, *, previous=None, kinds=KINDS, script_audit=None):
    if not isinstance(report, dict) or report.get("schema") != "mi2-asset-coverage/1":
        raise ValueError("Expected a native mi2-asset-coverage/1 report")
    selected = set(kinds)
    if not selected or selected.difference(KINDS):
        raise ValueError("Select at least one known asset kind")
    if previous is None and selected != set(KINDS):
        raise ValueError("A partial catalogue update requires a previous catalogue")
    if previous is not None:
        validate_catalogue(previous)
        if previous["sources"] != report["sources"] or previous.get("game") != "monkey2":
            raise ValueError("Coverage report and previous catalogue have different archive provenance")
    script_rows = {}
    room_script_rows = defaultdict(list)
    object_script_rows = defaultdict(list)
    if script_audit is not None:
        if (not isinstance(script_audit, dict)
                or script_audit.get("schema") != "mi2-script-relationships/1"
                or script_audit["sources"] != report["sources"]):
            raise ValueError("Script audit requires matching archive sources")
        if "scripts" in script_audit and "script" not in selected:
            raise ValueError("Global script audit requires a script catalogue update")
        if "room_scripts" in script_audit and "room" not in selected:
            raise ValueError("Room script audit requires a room catalogue update")
        if "object_scripts" in script_audit and "object" not in selected:
            raise ValueError("Object script audit requires an object catalogue update")
        for row in script_audit.get("scripts", []):
            if row["id"] in script_rows:
                raise ValueError(f"Duplicate script audit record {row['id']}")
            script_rows[row["id"]] = row
        for row in script_audit.get("room_scripts", []):
            room_script_rows[row["source_room"]].append(row)
        for row in script_audit.get("object_scripts", []):
            object_script_rows[row["source_room"], row["id"]].append(row)
    assets = [] if previous is None else [a for a in previous["assets"] if a["kind"] not in selected]
    for kind in sorted(selected):
        for row in report[kind + "s"]:
            key = asset_key(kind, row["id"], row.get("room"))
            references = room_references(kind, row)
            # Coverage PNG paths are relative to a separate export directory.
            metadata = {k: v for k, v in row.items() if k not in ("png", "png_sha256", "exports")}
            if kind == "room" and "masks" in row:
                metadata["masks"] = [{k: v for k, v in mask.items() if k != "export"}
                                     for mask in row["masks"]]
            if kind == "object" and "states" in row:
                metadata["states"] = [{k: v for k, v in state.items() if k != "exports"}
                                      for state in row["states"]]
            if kind == "script" and row["id"] in script_rows:
                evidence = script_rows.pop(row["id"])
                if any(evidence[field] != row[field] for field in ("sha256", "source_offset", "source_length")):
                    raise ValueError(f"Script audit provenance mismatch for {key}")
                metadata["operand_audit"] = evidence
                metadata["disassembler"] = script_audit["disassembler"]
            if kind == "room" and row["id"] in room_script_rows:
                evidence = room_script_rows.pop(row["id"])
                verify_chunk_evidence(key, row["local_script_chunks"], evidence)
                metadata["room_script_audit"] = evidence
                metadata["disassembler"] = script_audit["disassembler"]
            if kind == "object" and (row["room"], row["id"]) in object_script_rows:
                evidence = object_script_rows.pop((row["room"], row["id"]))
                verify_chunk_evidence(key, row["verb_chunks"], evidence)
                metadata["object_script_audit"] = evidence
                metadata["disassembler"] = script_audit["disassembler"]
            assets.append(dict(key=key, kind=kind, references=references, metadata=metadata))
    if script_rows:
        raise ValueError("Script audit contains scripts missing from the coverage report")
    if room_script_rows:
        raise ValueError("Script audit contains rooms missing from the coverage report")
    if object_script_rows:
        raise ValueError("Script audit contains objects missing from the coverage report")
    coverage = report["summary"]
    if selected != set(KINDS):
        fields = {field for kind in selected for field in COVERAGE_FIELDS[kind]}
        coverage = {field: value for field, value in previous["coverage"].items() if field not in fields}
        coverage.update({field: value for field, value in report["summary"].items() if field in fields})
    catalogue = dict(schema=SCHEMA, game="monkey2", sources=report["sources"],
                     coverage=coverage, assets=sorted(assets, key=lambda a: a["key"]))
    validate_catalogue(catalogue)
    return catalogue


def validate_catalogue(catalogue):
    if not isinstance(catalogue, dict) or catalogue.get("schema") != SCHEMA:
        raise ValueError(f"Expected {SCHEMA}")
    keys = set()
    for asset in catalogue["assets"]:
        kind, key, metadata = asset["kind"], asset["key"], asset["metadata"]
        if kind not in KINDS or key != asset_key(kind, metadata["id"], metadata.get("room")):
            raise ValueError(f"Invalid asset key {key}")
        if key in keys:
            raise ValueError(f"Duplicate asset key {key}")
        keys.add(key)
    for asset in catalogue["assets"]:
        expected = room_references(asset["kind"], asset["metadata"])
        if asset["references"] != expected:
            raise ValueError(f"Invalid references for {asset['key']}")
        for reference in expected:
            if reference not in keys:
                raise ValueError(f"{asset['key']} references missing {reference}")


def query_catalogue(catalogue, *, kind=None, room=None, key=None):
    """Return records matching the supplied kind, room and stable identifier."""
    room_key = asset_key("room", room) if room is not None else None
    return [
        asset for asset in catalogue["assets"]
        if (kind is None or asset["kind"] == kind)
        and (key is None or asset["key"] == key)
        and (room_key is None or room_key == asset["key"] or room_key in asset["references"])
    ]


def inventory_candidates(catalogue):
    """Find graphical objects targeted by a static pickup with an explicit room."""
    pickup_evidence = defaultdict(list)
    for asset in catalogue["assets"]:
        metadata = asset["metadata"]
        audits = metadata.get("room_script_audit", []) + metadata.get("object_script_audit", [])
        if "operand_audit" in metadata:
            audits = [metadata["operand_audit"], *audits]
        for audit in audits:
            for instruction in audit.get("relationships", []):
                if instruction["operation"] != "pickupObject":
                    continue
                operands = instruction["operands"]
                obj, room = operands["object_id"], operands["room_id"]
                if obj["mode"] != "constant" or room["mode"] != "constant" or room["value"] == 0:
                    continue
                key = asset_key("object", obj["value"], room["value"])
                pickup_evidence[key].append({
                    "script_asset": asset["key"], "script_source_offset": audit["source_offset"],
                    "instruction_offset": instruction["body_offset"],
                })
    return [
        {"key": asset["key"], "decoded_states": states, "pickup_evidence": pickup_evidence[asset["key"]],
         "runtime_verified": False}
        for asset in catalogue["assets"] if asset["key"] in pickup_evidence
        if (states := [state["tag"] for state in asset["metadata"]["states"] if state["status"] == "decoded"])
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("build", "inspect", "validate", "inventory"):
        command = commands.add_parser(action)
        command.add_argument("input", type=Path)
        if action == "build":
            command.add_argument("--output", type=Path, required=True)
            command.add_argument("--previous", type=Path)
            command.add_argument("--kind", choices=KINDS, action="append")
            command.add_argument("--script-audit", type=Path)
        if action == "inspect":
            command.add_argument("--kind", choices=KINDS)
            command.add_argument("--room", type=int)
            command.add_argument("--key")
    args = parser.parse_args(argv)
    try:
        contents = json.loads(args.input.read_text(encoding="utf-8"))
        if args.action == "build":
            previous = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous else None
            if args.previous and previous is None:
                raise ValueError("Previous catalogue is empty")
            script_audit = json.loads(args.script_audit.read_text(encoding="utf-8")) if args.script_audit else None
            catalogue = build_catalogue(contents, previous=previous, kinds=args.kind or KINDS,
                                        script_audit=script_audit)
            payload = json.dumps(catalogue, indent=2, sort_keys=True) + "\n"
            _write_new_verified(args.output, payload.encode("utf-8"))
            return
        validate_catalogue(contents)
        if args.action == "inspect":
            print(json.dumps(query_catalogue(contents, kind=args.kind, room=args.room, key=args.key), indent=2))
        elif args.action == "inventory":
            print(json.dumps(inventory_candidates(contents), indent=2))
        else:
            print(f"Validated {len(contents['assets'])} catalogue records")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Catalogue error: {exc}\n")


if __name__ == "__main__":
    main()
