"""Link a self-contained compiled scene to its catalogue room and costumes."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .asset_catalogue import asset_key, validate_catalogue
from .asset_media import confined_path, publish_file
from .compiled_scene import load_scene, portable_member


def scene_references(spec):
    yield spec["background"]
    yield from spec.get("palettes", {}).values()
    yield from spec.get("occlusion_masks", {}).values()
    if "palette_timeline" in spec:
        yield spec["palette_timeline"]
    for sequence in spec["sequences"].values():
        if "costume_tracks" in sequence:
            yield sequence["costume"]
        else:
            yield from sequence["frames"]


def scene_catalogue_keys(spec, catalogue):
    validate_catalogue(catalogue)
    source = spec["source"]
    if source["archive"] != catalogue["sources"]:
        raise ValueError("Scene and catalogue archive provenance differ")
    assets = {asset["key"]: asset["metadata"] for asset in catalogue["assets"]}
    room = asset_key("room", source["room_id"])
    if room not in assets or assets[room]["source_sha256"] != source["room_sha256"]:
        raise ValueError("Scene background provenance differs from its catalogue room")
    keys = {room}
    configuration = source.get("room_configuration")
    if configuration:
        if (configuration["physical_room"], configuration["room_sha256"]) != (
                source["room_id"], source["room_sha256"]):
            raise ValueError("Room configuration does not match the packaged background")
        for component in configuration["components"]:
            key = asset_key("object", component["object"], room=source["room_id"])
            metadata = assets.get(key, {})
            if "source" in metadata:
                # v4 catalogues fingerprint the object image chunk itself.
                if metadata["source"].get("sha256") != component.get("sha256"):
                    raise ValueError(f"Room configuration object provenance differs for {key}")
                continue
            # v5 catalogues record each decoded IMxx state by archive offset; the compiled sequence
            # must come from that same state chunk.
            tags = dict.fromkeys([component["image"],
                                  *(tag for _, tag in component.get("timeline", ()) if tag)])
            for tag in tags:
                state = next((row for row in metadata.get("states", ())
                              if row.get("tag", "").casefold() == tag.casefold()
                              and row.get("status") == "decoded"), None)
                sequence = spec["sequences"].get(f"object-{component['object']}-{tag}", {}).get("provenance", {})
                if (state is None or sequence.get("state_tag") != tag
                        or sequence.get("source_offset") != state.get("source_offset")):
                    raise ValueError(f"Room configuration object provenance differs for {key}")
    for sequence in spec["sequences"].values():
        provenance = sequence["provenance"]
        if "costume_id" not in provenance:
            continue
        key = asset_key("costume", provenance["costume_id"])
        if key not in assets or any(provenance[field] != assets[key][field]
                                    for field in ("source_offset", "source_length", "sha256")):
            raise ValueError(f"Scene costume provenance differs for {key}")
        keys.add(key)
    return sorted(keys)


def package_scene(scene_path, catalogue, output):
    scene_path, output = Path(scene_path).resolve(), Path(output).resolve()
    manifest_bytes = scene_path.read_bytes()
    spec = json.loads(manifest_bytes)
    keys = scene_catalogue_keys(spec, catalogue)
    load_scene(scene_path)
    members = {}
    for ref in scene_references(spec):
        name = portable_member(ref["path"])
        if name == "scene.json" or (name in members and members[name] != ref["sha256"]):
            raise ValueError(f"Conflicting portable scene asset {name}")
        members[name] = ref["sha256"]
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryFile(dir=output) as staged:
        with ZipFile(staged, "w", compression=ZIP_DEFLATED) as archive:
            for name in sorted({*members, "scene.json"}):
                if name == "scene.json":
                    payload = manifest_bytes
                else:
                    payload = confined_path(scene_path.parent, name).read_bytes()
                    if sha256(payload).hexdigest() != members[name]:
                        raise ValueError(f"Scene asset hash differs: {name}")
                archive.writestr(ZipInfo(name), payload, compress_type=ZIP_DEFLATED)
        staged.seek(0)
        checksum = sha256()
        for block in iter(lambda: staged.read(1024 * 1024), b""):
            checksum.update(block)
        expected = checksum.hexdigest()
        filename = f"scene-{expected}.zip"
        role = f"scene_{expected[:16]}"
        staged.seek(0)
        package_status = publish_file(output / filename, staged, expected)
    manifest = {"schema": "scummbucket-media-input/1", "sources": catalogue["sources"],
                "media": [{"key": key, "role": role, "path": filename, "sha256": expected} for key in keys]}
    payload = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_status = publish_file(output / "media.json", BytesIO(payload), sha256(payload).hexdigest())
    return {"package": filename, "sha256": expected, "media_manifest": "media.json",
            "linked_assets": keys, "package_status": package_status, "manifest_status": manifest_status}
