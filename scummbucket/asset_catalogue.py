"""Build and query a portable metadata catalogue from a native coverage report."""

import argparse
import json
from pathlib import Path


SCHEMA = "mi2-asset-catalogue/1"
KINDS = ("room", "object", "costume", "font", "script", "sound")


def asset_key(kind, resource_id, room=None):
    if kind == "object":
        return f"object:{room}:{resource_id}"
    return f"{kind}:{resource_id}"


def room_references(kind, metadata):
    room = metadata.get("room") if kind == "object" else metadata.get("source_room")
    return [] if room is None else [asset_key("room", room)]


def build_catalogue(report):
    if report.get("schema") != "mi2-asset-coverage/1":
        raise ValueError("Expected a native mi2-asset-coverage/1 report")
    assets = []
    for kind in KINDS:
        for row in report[kind + "s"]:
            key = asset_key(kind, row["id"], row.get("room"))
            references = room_references(kind, row)
            # Coverage PNG paths are relative to a separate export directory.
            metadata = {k: v for k, v in row.items() if k not in ("png", "png_sha256")}
            assets.append(dict(key=key, kind=kind, references=references, metadata=metadata))
    catalogue = dict(schema=SCHEMA, game="monkey2", sources=report["sources"],
                     coverage=report["summary"], assets=sorted(assets, key=lambda a: a["key"]))
    validate_catalogue(catalogue)
    return catalogue


def validate_catalogue(catalogue):
    if catalogue.get("schema") != SCHEMA:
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("build", "inspect", "validate"):
        command = commands.add_parser(action)
        command.add_argument("input", type=Path)
        if action == "build":
            command.add_argument("--output", type=Path, required=True)
        if action == "inspect":
            command.add_argument("--kind", choices=KINDS)
            command.add_argument("--room", type=int)
            command.add_argument("--key")
    args = parser.parse_args(argv)
    try:
        contents = json.loads(args.input.read_text(encoding="utf-8"))
        if args.action == "build":
            catalogue = build_catalogue(contents)
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(catalogue, stream, indent=2, sort_keys=True)
                stream.write("\n")
            return
        validate_catalogue(contents)
        if args.action == "inspect":
            print(json.dumps(query_catalogue(contents, kind=args.kind, room=args.room, key=args.key), indent=2))
        else:
            print(f"Validated {len(contents['assets'])} catalogue records")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Catalogue error: {exc}\n")


if __name__ == "__main__":
    main()
