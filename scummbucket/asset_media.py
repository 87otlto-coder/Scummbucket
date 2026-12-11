"""Package verified local media into a resumable, portable asset catalogue."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

from .asset_catalogue import validate_catalogue


DIGEST = re.compile(r"[0-9a-f]{64}\Z")
ROLE = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
MEDIA_SUFFIXES = {".png", ".gif", ".wav", ".mid", ".mp4", ".json", ".zip"}


def confined_path(root, reference):
    candidate = Path(reference)
    if candidate.is_absolute() or candidate.drive or ".." in candidate.parts:
        raise ValueError("Media paths must be relative to their manifest")
    path = (root / candidate).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Media path escapes its manifest directory")
    return path


def digest_file(path):
    with path.open("rb") as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def publish_file(path, source, expected):
    """Publish a verified file atomically without replacing an existing path."""
    if path.is_symlink():
        raise ValueError(f"Package file is a symlink: {path.name}")
    if path.exists():
        if digest_file(path) != expected:
            raise ValueError(f"Existing package file has a different hash: {path.name}")
        return "reused"
    with NamedTemporaryFile(dir=path.parent, delete=False) as staged:
        temporary = Path(staged.name)
        try:
            digest = sha256()
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
                staged.write(block)
            staged.close()
            if digest.hexdigest() != expected:
                raise ValueError(f"Source media hash differs for {path.name}")
            try:
                if os.name == "nt":
                    temporary.rename(path)
                else:
                    os.link(temporary, path)
            except FileExistsError:
                if digest_file(path) != expected:
                    raise ValueError(f"Concurrent package file differs: {path.name}")
                return "reused"
            return "written"
        finally:
            staged.close()
            temporary.unlink(missing_ok=True)


def media_rows(manifest, catalogue):
    if not isinstance(manifest, dict) or manifest.get("schema") != "scummbucket-media-input/1":
        raise ValueError("Expected a scummbucket-media-input/1 manifest")
    if "sources" in manifest and manifest["sources"] != catalogue["sources"]:
        raise ValueError("Media manifest and catalogue archive provenance differ")
    keys = {asset["key"] for asset in catalogue["assets"]}
    seen = set()
    for item in manifest["media"]:
        key, role, digest = item["key"], item["role"], item["sha256"]
        if key not in keys or not ROLE.fullmatch(role) or not DIGEST.fullmatch(digest):
            raise ValueError("Media entry has an unknown key, invalid role or invalid SHA-256")
        if (key, role) in seen:
            raise ValueError(f"Duplicate media role {role} for {key}")
        seen.add((key, role))
    return sorted(manifest["media"], key=lambda item: (item["key"], item["role"]))


def pack_media(catalogue, manifest, manifest_dir, output):
    return pack_media_manifests(catalogue, [(manifest, manifest_dir)], output)


def pack_media_manifests(catalogue, manifests, output):
    """Stage media and publish the catalogue only when all links are verified."""
    validate_catalogue(catalogue)
    if any(asset.get("media") for asset in catalogue["assets"]):
        raise ValueError("Build a media package from a catalogue without existing media links")
    entries = {}
    failed_exports = []
    for manifest, directory in manifests:
        for item in media_rows(manifest, catalogue):
            key = item["key"], item["role"]
            if key in entries:
                raise ValueError(f"Duplicate media role {key[1]} for {key[0]} across manifests")
            entries[key] = item, Path(directory).resolve()
        if "failed_exports" in manifest:
            failed = manifest["failed_exports"]
            if type(failed) is not int or failed < 0:
                raise ValueError("Manifest failed_exports must be a nonnegative integer")
            failed_exports.append(failed)
    output = Path(output).resolve()
    media_dir = confined_path(output, "media")
    media_dir.mkdir(parents=True, exist_ok=True)
    links = defaultdict(list)
    results = []
    for item, manifest_dir in (entries[key] for key in sorted(entries)):
        key, role, expected = item["key"], item["role"], item["sha256"]
        row = {"key": key, "role": role}
        results.append(row)
        try:
            source = confined_path(manifest_dir, item["path"])
            suffix = source.suffix.lower()
            if suffix not in MEDIA_SUFFIXES:
                raise ValueError(f"Unsupported media extension {suffix}")
            filename = f"{expected}{suffix}"
            relative = f"media/{filename}"
            destination = confined_path(output, relative)
            if destination == source:
                raise ValueError("Source media must be outside its destination path")
            with source.open("rb") as stream:
                # Even on resume, confirm the input manifest still describes
                # the current file. Cached bytes alone cannot prove this.
                if destination.exists() and digest_file(source) != expected:
                    raise ValueError("Source media hash differs")
                row["status"] = publish_file(destination, stream, expected)
            links[key].append({"role": role, "path": relative, "sha256": expected})
        except (OSError, ValueError) as exc:
            row.update(status="failed", reason=str(exc))
    result = {"status": "failed" if any(row["status"] == "failed" for row in results) else "success",
              "media": results}
    if failed_exports:
        result["source_failed_exports"] = sum(failed_exports)
    if result["status"] == "success":
        assets = [dict(asset, media=links[asset["key"]]) if asset["key"] in links else asset
                  for asset in catalogue["assets"]]
        packed = dict(catalogue, assets=assets)
        payload = (json.dumps(packed, indent=2, sort_keys=True) + "\n").encode()
        result["catalogue"] = publish_file(confined_path(output, "catalogue.json"), BytesIO(payload),
                                            sha256(payload).hexdigest())
    return result


def validate_media(catalogue, directory):
    validate_catalogue(catalogue)
    directory = Path(directory).resolve()
    files = {}
    references = 0
    for asset in catalogue["assets"]:
        roles = set()
        for ref in asset.get("media", []):
            role, expected = ref["role"], ref["sha256"]
            if not ROLE.fullmatch(role) or role in roles or not DIGEST.fullmatch(expected):
                raise ValueError(f"Invalid media reference for {asset['key']}")
            roles.add(role)
            source = confined_path(directory, ref["path"])
            if source not in files:
                files[source] = digest_file(source)
            if files[source] != expected:
                raise ValueError(f"Media hash differs for {asset['key']} / {role}")
            references += 1
    return {"references": references, "unique_files": len(files)}


def scene_selections(path, catalogue):
    from .scene_media import scene_catalogue_keys

    try:
        with ZipFile(path) as archive:
            if archive.namelist().count("scene.json") != 1:
                raise ValueError("Expected one scene manifest per portable package")
            spec = json.loads(archive.read("scene.json"))
        scene_catalogue_keys(spec, catalogue)
        selections = defaultdict(set)
        for sequence in spec["sequences"].values():
            source = sequence["provenance"]
            if "costume_id" in source:
                key = f"costume:{source['costume_id']}"
                selections[key].add((source["animation"], source["facing"]))
        return selections
    except (BadZipFile, KeyError, TypeError) as exc:
        raise ValueError(f"Invalid portable scene package: {exc}") from exc


def costume_track_inventory(asset, links, packages):
    selections = defaultdict(list)
    for ref in links:
        for track in packages.get(ref["path"], {}).get(asset["key"], ()):
            selections[track].append(ref["role"])
    rows = asset["metadata"].get("sequences")
    if rows is None:
        # Standalone previews establish playable selections even in catalogues
        # with no archive-side directional audit.
        return [{"animation": animation, "facing": facing, "archive_status": "not_catalogued",
                 "cold_start_status": "drawable", "drawable_cursors": None, "scene_roles": roles}
                for (animation, facing), roles in sorted(selections.items())
                if any(role.startswith("scene_costume_") for role in roles)]
    return [{"animation": row["animation"], "facing": row["facing"],
             "archive_status": row["status"], "cold_start_status": row.get("stateful", {}).get("status"),
             "drawable_cursors": row.get("stateful", {}).get("drawable_cursors"),
             "scene_roles": selections[row["animation"], row["facing"]]}
            for row in rows]


def sound_rendition_inventory(asset, links, directory):
    renditions = [dict(row, evidence_roles=[], wav_roles=[])
                  for row in asset["metadata"].get("renditions", [])]
    wavs = {ref["role"]: ref["sha256"] for ref in links if Path(ref["path"]).suffix.lower() == ".wav"}
    for ref in links:
        if not ref["role"].startswith("audio_evidence_") or Path(ref["path"]).suffix.lower() != ".json":
            continue
        evidence = json.loads(confined_path(Path(ref.get("base", directory)), ref["path"]).read_bytes())
        signature = evidence["rendition_tag"], evidence["catalogue_rendition_sha256"]
        matches = [row for row in renditions if (row["tag"], row["sha256"]) == signature]
        if (evidence.get("schema") != "scummbucket-audio-evidence/1"
                or asset["key"] != f"sound:{evidence['sound']}" or len(matches) != 1):
            raise ValueError(f"Audio evidence provenance differs for {asset['key']}")
        row = matches[0]
        row["evidence_roles"].append(ref["role"])
        audio = evidence.get("audio")
        if audio and wavs.get(audio["role"]) == audio["sha256"]:
            row["wav_roles"].append(audio["role"])
    for row in renditions:
        row["wav_roles"] = sorted(set(row["wav_roles"]))
        row["status"] = ("verified_wav" if row["wav_roles"] else
                         "evidence_only" if row["evidence_roles"] else "missing")
    return renditions


def media_gaps(resources):
    costume = Counter()
    sound = defaultdict(Counter)
    for resource in resources:
        for track in resource.get("tracks", []):
            archive_status = track["archive_status"]
            cold_status = track["cold_start_status"]
            if cold_status == "tick_limit" and track["scene_roles"]:
                status = "drawable_with_scene"
            elif archive_status == "direct_pose_supported" or cold_status == "drawable" or (
                    cold_status == "long_cycle_decoded" and (track["drawable_cursors"] or 0) > 0):
                status = "drawable_with_scene" if track["scene_roles"] else "drawable_without_scene"
            elif archive_status == "empty_slot":
                status = "empty_slot"
            elif cold_status == "no_drawable_cels":
                status = "drawable_playback_unestablished"
            elif archive_status == "failed" or cold_status == "failed":
                status = "archive_decode_failure"
            else:
                status = "drawable_playback_unestablished"
            costume[status] += 1
        for rendition in resource.get("renditions", []):
            sound[rendition["tag"]][rendition["status"]] += 1
    return {"costume_tracks": dict(costume),
            "sound_renditions_by_tag": {tag: dict(sound[tag]) for tag in sorted(sound)}}


def media_inventory(catalogue, directory):
    validation = validate_media(catalogue, directory)
    directory = Path(directory).resolve()
    packages = {}
    counts = defaultdict(lambda: defaultdict(int))
    resources = []
    for asset in catalogue["assets"]:
        kind = asset["kind"]
        links = sorted(asset.get("media", []), key=lambda ref: ref["role"])
        formats = {(ref["role"], Path(ref["path"]).suffix.lower()) for ref in links}
        resource = {"key": asset["key"], "kind": kind, "links": links}
        has_media = any(suffix == ".png" for _, suffix in formats)
        has_evidence = False
        if kind == "costume":
            for ref in links:
                path = ref["path"]
                if ref["role"].startswith("scene_") and Path(path).suffix.lower() == ".zip" and path not in packages:
                    packages[path] = scene_selections(confined_path(directory, path), catalogue)
            resource["tracks"] = costume_track_inventory(asset, links, packages)
            has_media = any(track["scene_roles"] for track in resource["tracks"])
        elif kind == "sound":
            resource["renditions"] = sound_rendition_inventory(asset, links, directory)
            has_media = any(row["status"] == "verified_wav" for row in resource["renditions"])
            has_evidence = any(row["evidence_roles"] for row in resource["renditions"])

        if kind == "script":
            status = "metadata_only"
        elif has_media:
            status = "verified_media"
        elif has_evidence:
            status = "evidence_only"
        else:
            status = "other_links" if links else "missing"
        counts[kind][status] += 1
        resource["status"] = status
        resources.append(resource)

    return {"schema": "scummbucket-media-inventory/1", "validation": validation,
            "counts": {kind: dict(counts[kind]) for kind in sorted(counts)},
            "gaps": media_gaps(resources), "resources": sorted(resources, key=lambda row: row["key"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("pack", "validate", "inventory"):
        command = actions.add_parser(action)
        command.add_argument("catalogue", type=Path)
        if action == "pack":
            command.add_argument("manifest", type=Path, nargs="+")
            command.add_argument("--output", type=Path, required=True)
            command.add_argument("--include-existing", action="store_true",
                                 help="Carry existing verified catalogue media into the new package")
    args = parser.parse_args()
    try:
        catalogue = json.loads(args.catalogue.read_bytes())
        if args.action == "pack":
            manifests = [(json.loads(path.read_bytes()), path.parent) for path in args.manifest]
            if args.include_existing:
                inherited = [dict(ref, key=asset["key"]) for asset in catalogue["assets"]
                             for ref in asset.get("media", [])]
                manifests.insert(0, ({"schema": "scummbucket-media-input/1", "sources": catalogue["sources"],
                                      "media": inherited}, args.catalogue.parent))
                catalogue["assets"] = [{key: value for key, value in asset.items() if key != "media"}
                                       for asset in catalogue["assets"]]
            result = pack_media_manifests(catalogue, manifests, args.output)
        elif args.action == "inventory":
            result = media_inventory(catalogue, args.catalogue.parent)
        else:
            result = validate_media(catalogue, args.catalogue.parent)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"Media package failed: {exc}\n")
    print(json.dumps(result, indent=2))
    return 2 if result.get("status") == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
