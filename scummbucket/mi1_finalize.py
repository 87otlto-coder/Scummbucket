"""Audit MI1 delivery exceptions and link verified recovered opening music."""

import argparse
from collections import Counter
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from hashlib import sha256

from .archive_v4 import V4Archive
from .asset_catalogue import validate_catalogue
from .asset_media import confined_path, pack_media_manifests, publish_file, validate_media
from .audio_media import export_audio_manifest, json_payload, verified_capture


def audit_offsets(archive):
    """Classify invalid directory pointers without guessing replacement offsets."""
    kinds = {"room", "script", "sound", "costume"}
    located = [row for row in archive.entries
               if row["kind"] in kinds and row["status"] == "located"]
    rows = []
    for entry in archive.entries:
        if entry["status"] != "unresolved":
            continue
        row = dict(entry, disposition="unresolved_no_remapping")
        room = archive.rooms.get(entry["location"]) if entry["kind"] != "room" else None
        if room:
            source, base, _ = room
            position = base + entry["relative_offset"]
            row.update(candidate_source=source, candidate_offset=position)
            containers = [item for item in located if item["source"] == source and
                          item["offset"] < position < item["offset"] + item["size"]]
            if containers:
                container = min(containers, key=lambda item: item["size"])
                row.update(disposition="pointer_inside_linked_resource",
                           containing_resource={key: container[key] for key in
                                                ("kind", "id", "tag", "offset", "size")})
        rows.append(row)
    return {"count": len(rows), "by_kind": dict(Counter(row["kind"] for row in rows)),
            "by_disposition": dict(Counter(row["disposition"] for row in rows)),
            "entries": rows}


def audit_costumes(report):
    """Keep exact failure reasons; a no-cel result is not a verified missing asset."""
    if report.get("schema") != "scummbucket-costume-batch/1":
        raise ValueError("Expected a costume batch report")
    rows = []
    for item in report["selections"]:
        if item["status"] != "failed":
            continue
        reason = item["reason"]
        if reason.startswith("Selection has no drawable cels"):
            category = "no_drawable_cels_initialization_unestablished"
        elif "empty animation slot" in reason or "unavailable direction" in reason:
            category = "invalid_initializer_target"
        else:
            category = "decode_or_export_failure"
        rows.append(dict(item, disposition=category))
    return {"statuses": dict(Counter(row["status"] for row in report["selections"])),
            "by_reason": dict(Counter(row["reason"] for row in rows)),
            "by_disposition": dict(Counter(row["disposition"] for row in rows)),
            "entries": rows}


def finalize(archive, catalogue_path, batch_path, captures, output):
    catalogue_path, batch_path, output = map(lambda p: Path(p).resolve(),
                                             (catalogue_path, batch_path, output))
    catalogue = json.loads(catalogue_path.read_bytes())
    validate_catalogue(catalogue)
    if (catalogue.get("game"), catalogue.get("edition"), catalogue["sources"]) != (
            archive.game, archive.edition, archive.sources):
        raise ValueError("Catalogue does not match the supplied MI1 archive")
    before = validate_media(catalogue, catalogue_path.parent)
    batch = json.loads(batch_path.read_bytes())
    costumes = audit_costumes(batch)
    batch_manifest = json.loads(confined_path(batch_path.parent, batch["media_manifest"]).read_bytes())
    if batch_manifest.get("sources") != archive.sources:
        raise ValueError("Costume batch archive provenance differs")
    inherited = [dict(ref, key=asset["key"]) for asset in catalogue["assets"]
                 for ref in asset.get("media", [])]
    indexed = {(ref["key"], ref["role"]): ref["sha256"] for ref in inherited}
    for ref in batch_manifest["media"]:
        if indexed.get((ref["key"], ref["role"])) != ref["sha256"]:
            raise ValueError("Costume batch media differs from the portable catalogue")
    offsets = audit_offsets(archive)

    patched = deepcopy(catalogue)
    source, = [row for row in archive.entries if row["kind"] == "sound" and
               row["id"] == 110 and row["status"] == "located"]
    recovered = archive.sound_renditions(source, allow_bounded_prefix=True)
    recovered = [row for row in recovered if row.get("recovery")]
    if {row["hardware"] for row in recovered} != {"adlib", "pcspk"} or len(recovered) != 2:
        raise ValueError("Expected exactly the two documented recovered opening renditions")
    target, = [asset for asset in patched["assets"] if asset["key"] == "sound:110"]
    if target["metadata"]["source"] != source:
        raise ValueError("Sound 110 catalogue source differs")
    existing = target["metadata"].get("renditions", [])
    if existing and existing != recovered:
        raise ValueError("Refusing to replace different existing sound 110 metadata")
    target["metadata"]["renditions"] = recovered

    captures = [Path(path).resolve() for path in captures]
    seen = set()
    for path in captures:
        evidence, wav, _ = verified_capture(path, archive.sources)
        hardware = evidence["hardware"]
        row = next((row for row in recovered if row["hardware"] == hardware), None)
        if (evidence["sound"] != 110 or row is None or wav is None or hardware in seen or
                evidence.get("rendition_recovery") != row["recovery"]):
            raise ValueError("Expected distinct verified recovered Sound 110 captures")
        seen.add(hardware)
    if seen != {"adlib", "pcspk"}:
        raise ValueError("Supply both recovered Sound 110 native captures")

    output.mkdir(parents=True, exist_ok=False)
    audio_dir = output / "recovered-audio"
    export_audio_manifest(patched, captures, audio_dir)
    audio = json.loads((audio_dir / "media.json").read_bytes())
    added = []
    for ref in audio["media"]:
        previous = indexed.get((ref["key"], ref["role"]))
        if previous is not None and previous != ref["sha256"]:
            raise ValueError("New audio media role conflicts with existing media")
        if previous is None:
            added.append(ref)
    audio["media"] = added
    for asset in patched["assets"]:
        asset.pop("media", None)
    base = {"schema": "scummbucket-media-input/1", "sources": archive.sources,
            "media": inherited}
    result = pack_media_manifests(patched, [(base, catalogue_path.parent), (audio, audio_dir)],
                                  output / "library")
    if result["status"] != "success":
        raise ValueError("Portable package failed media verification")
    final_path = output / "library" / "catalogue.json"
    final = json.loads(final_path.read_bytes())
    after = validate_media(final, final_path.parent)
    report = {"schema": "scummbucket-mi1-finalization/1", "sources": archive.sources,
              "offsets": offsets, "costumes": costumes, "previous_media": before,
              "final_media": after, "recovered_renditions": recovered,
              "added_media_roles": len(added),
              "remaining_delivery_failures": catalogue.get("coverage", {}).get("failures", [])}
    payload = json_payload(report)
    publish_file(output / "report.json", BytesIO(payload), sha256(payload).hexdigest())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "catalogue", "costume_batch", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--capture", type=Path, action="append", required=True)
    args = parser.parse_args()
    try:
        archive = V4Archive.open(args.archive)
        if archive is None:
            raise ValueError("Expected the supported MI1 archive")
        report = finalize(archive, args.catalogue, args.costume_batch, args.capture, args.output)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"MI1 finalization failed: {exc}\n")
    print(json.dumps({"offsets": {key: value for key, value in report["offsets"].items()
                                 if key != "entries"},
                      "costumes": {key: value for key, value in report["costumes"].items()
                                   if key != "entries"},
                      "previous_media": report["previous_media"],
                      "final_media": report["final_media"],
                      "added_media_roles": report["added_media_roles"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
