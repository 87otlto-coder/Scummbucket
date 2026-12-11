"""Check a deterministic catalogue sample against the archive without exporting assets."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from scummbucket.asset_catalogue import KINDS, validate_catalogue
from scummbucket.inspector import chunks
from scummbucket.scene_compile import read_archive


DIRECTORIES = {"costume": ("DCOS", b"COST"), "font": ("DCHR", b"CHAR"),
               "script": ("DSCR", b"SCRP"), "sound": ("DSOU", b"SOUN")}


def select_assets(catalogue, seed):
    """Select by identifier and a predeclared seed, independently of decoder status."""
    selected = {}
    for asset in catalogue["assets"]:
        kind = asset["kind"]
        rank = sha256(f"{seed}\n{asset['key']}".encode()).digest()
        if kind not in selected or rank < selected[kind][0]:
            selected[kind] = rank, asset
    if set(selected) != set(KINDS):
        raise ValueError("Sample requires all six asset categories")
    return [selected[kind][1] for kind in KINDS]


def verify_sample(archive_path, catalogue, seed):
    validate_catalogue(catalogue)
    selected = select_assets(catalogue, seed)
    archive, data = read_archive(archive_path)
    if catalogue["sources"] != archive["sources"]:
        raise ValueError("Catalogue and archive provenance differ")
    rooms = {r["room_id"]: r for r in archive["scene_inventory"]["rooms"]}
    links = {(row["directory"], row["id"]): row for row in archive["directory_links"]["entries"]
             if row["status"] == "linked"}
    results = []
    for asset in selected:
        kind, key, meta = asset["kind"], asset["key"], asset["metadata"]
        rid = meta["id"]
        if kind == "object":
            room = rooms[meta["room"]]
            obj = next(obj for obj in room["objects"] if obj["object_id"] == rid)
            code = obj["code"]
            if code is None:
                raise ValueError(f"{key} has no uniquely linked OBCD")
            start, end = code["source_offset"], code["source_offset"] + code["byte_length"]
            children = chunks(data, start + 8, end, key)
            header, = (part for part in children if part.tag == "CDHD")
            if int.from_bytes(data[header.offset + 8:header.offset + 10], "little") != rid:
                raise ValueError(f"{key} object ID differs")
            verbs = [{"tag": part.tag, "source_offset": part.offset, "byte_length": part.length}
                     for part in children if part.tag == "VERB"]
            if meta["verb_chunks"] != verbs:
                raise ValueError(f"{key} verb chunk inventory differs")
            results.append({"key": key, "checks": ["OBCD_ID", "VERB_CHUNK_LOCATIONS"]})
            continue
        if kind == "room":
            room = rooms[rid]
            start, length = room["room_offset"], room["room_size"]
            expected_hash, tag = meta["source_sha256"], b"ROOM"
        else:
            directory, tag = DIRECTORIES[kind]
            link = links[directory, rid]
            start, length = link["source_offset"], link["byte_length"]
            if length != meta["source_length"] or link["room_id"] != meta["source_room"]:
                raise ValueError(f"{key} directory metadata differs")
            expected_hash = meta["sha256"]
        raw = data[start:start + length]
        if (start != meta["source_offset"] or raw[:4] != tag
                or int.from_bytes(raw[4:8], "big") != length or sha256(raw).hexdigest() != expected_hash):
            raise ValueError(f"{key} archive offset, tag, declared length or hash differs")
        results.append({"key": key, "checks": ["OFFSET", "TAG", "LENGTH", "SHA256"]})
    return {"seed": seed, "records": results,
            "scope": "archive provenance, record locations and raw bytes"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("--seed", required=True)
    args = parser.parse_args()
    try:
        catalogue = json.loads(args.catalogue.read_bytes())
        print(json.dumps(verify_sample(args.archive, catalogue, args.seed), indent=2))
    except (KeyError, OSError, StopIteration, TypeError, ValueError) as exc:
        parser.exit(2, f"Catalogue sample verification failed: {exc}\n")


if __name__ == "__main__":
    main()
