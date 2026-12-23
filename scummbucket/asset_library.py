"""Browse independently installed, edition-scoped asset catalogues."""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from .asset_catalogue import query_catalogue, validate_catalogue
from .asset_semantics import CLASSIFICATIONS, group_of, parse_overlay, read_overlay
from .asset_media import (
    DIGEST, ROLE, confined_path, digest_file, publish_file, sound_rendition_inventory, validate_media,
)


class AudioDeliveryMismatch(ValueError):
    """The audio delivery was rendered from different original files than any registered library."""


@dataclass(frozen=True)
class AssetId:
    """Version 1 identity using a catalogue's existing local asset key."""

    game: str
    edition: str
    key: str


@dataclass
class InstalledCatalogue:
    path: Path
    document: dict
    sha256: str


class AssetLibrary:
    def __init__(self, *, semantic_overlay=None, generated_overlays=()):
        self._catalogues = {}
        # Rendered audio attached from delivery folders: (game, edition) -> key -> [reference].
        self._attached = {}
        # Generated overlays (for example local music labels) fill gaps only:
        # curated and explicitly supplied overlays take precedence.
        self._semantics = {}
        for document in generated_overlays:
            self._semantics.update(parse_overlay(document))
        self._semantics.update(read_overlay(Path(__file__).with_name("curated_semantics.json")))
        if semantic_overlay is not None:
            self._semantics.update(read_overlay(Path(semantic_overlay)))

    def semantics(self, asset_id):
        """Return semantic metadata independently of the technical record."""
        return deepcopy(self._semantics.get(
            (asset_id.game, asset_id.edition, asset_id.key),
            {"classification": "unclassified", "verification": "unverified", "tags": [], "evidence": []},
        ))

    def register(self, path, *, edition=None, replace=False, verify=False):
        """Mount a catalogue. Legacy catalogues need an explicit edition."""
        path = Path(path).resolve(strict=True)
        raw = path.read_bytes()
        document = json.loads(raw)
        validate_catalogue(document)
        declared = document.get("edition")
        if declared is not None and edition is not None and declared != edition:
            raise ValueError("Requested edition conflicts with catalogue edition")
        identity = document["game"], edition if edition is not None else declared
        if any(not isinstance(part, str) or not part.strip() for part in identity):
            raise ValueError("Catalogue requires a game and edition identifier")
        if identity in self._catalogues and not replace:
            raise ValueError(f"Catalogue already registered for {identity}")
        if verify:
            source_fingerprints(document["sources"])
            validate_media(document, path.parent)
            checked = {}
            for asset in document["assets"]:
                if asset["kind"] == "sound":
                    sound_rendition_inventory(asset, asset.get("media", []), path.parent)
                if asset["kind"] != "room":
                    continue
                for ref in asset.get("media", []):
                    if ref["role"].startswith("scene_") and Path(ref["path"]).suffix.lower() == ".zip":
                        if ref["path"] not in checked:
                            checked[ref["path"]], _ = read_scene_package(document, confined_path(path.parent, ref["path"]))
                        if checked[ref["path"]] != asset["key"]:
                            raise ValueError(f"Compiled scene provenance differs from linked room {asset['key']}")
        self._catalogues[identity] = InstalledCatalogue(path, document, sha256(raw).hexdigest())
        return identity

    def attach_audio(self, folder):
        """Attach a rendered-audio delivery (``media.json`` plus its WAV and evidence files).

        The delivery must name the same original archives as one registered catalogue and every
        file must match its recorded hash; nothing is attached otherwise. The catalogue itself is
        never changed, so compiled scenes and its digest stay valid. A role the catalogue already
        has wins over an attached one. Returns ``((game, edition), newly attached, already present)`` reference counts.
        """
        folder = Path(folder).resolve(strict=True)
        manifest = json.loads((folder / "media.json").read_bytes())
        if not isinstance(manifest, dict) or manifest.get("schema") != "scummbucket-media-input/1":
            raise ValueError("Expected a scummbucket-media-input/1 media.json")
        wanted = source_fingerprints(manifest.get("sources"))
        identity = next((key for key, found in self._catalogues.items()
                         if source_fingerprints(found.document["sources"]) == wanted), None)
        if identity is None:
            raise AudioDeliveryMismatch("This audio delivery was rendered from different original game "
                                        "files than any registered library")
        catalogue = self._catalogues[identity].document
        sounds = {asset["key"]: asset for asset in catalogue["assets"] if asset["kind"] == "sound"}
        attached, seen, hashed, present = {}, set(), {}, 0
        for item in manifest["media"]:
            key, role, expected = item["key"], item["role"], item["sha256"]
            if key not in sounds or not ROLE.fullmatch(role) or not DIGEST.fullmatch(expected):
                raise ValueError("Audio delivery entry has an unknown sound, invalid role or invalid SHA-256")
            if (key, role) in seen:
                raise ValueError(f"Duplicate audio role {role} for {key}")
            seen.add((key, role))
            path = confined_path(folder, item["path"])
            if path not in hashed:
                try:
                    hashed[path] = digest_file(path)
                except FileNotFoundError as exc:
                    raise ValueError(f"Audio delivery file is missing: {item['path']}") from exc
            if hashed[path] != expected:
                raise ValueError(f"Audio delivery file differs from its recorded hash: {item['path']}")
            if any(ref["role"] == role for ref in sounds[key].get("media", [])):
                present += 1
                continue
            attached.setdefault(key, []).append(
                {"role": role, "path": item["path"], "sha256": expected, "base": str(folder)})
        for key, refs in attached.items():
            sound = dict(sounds[key], media=[*sounds[key].get("media", []), *refs])
            sound_rendition_inventory(sound, sound["media"], self._catalogues[identity].path.parent)
        merged = self._attached.setdefault(identity, {})
        for key, refs in attached.items():
            merged[key] = [ref for ref in merged.get(key, []) if ref["role"] not in {r["role"] for r in refs}] + refs
        return identity, sum(len(refs) for refs in attached.values()), present

    def audio_attached(self, game, edition):
        return sum(len(refs) for refs in self._attached.get((game, edition), {}).values())

    def _with_attached(self, game, edition, asset):
        refs = self._attached.get((game, edition), {}).get(asset["key"])
        if refs:
            asset["media"] = [*asset.get("media", []), *deepcopy(refs)]
        return asset

    def open_scene_package(self, game, edition, path):
        catalogue = self._catalogues[game, edition].document
        room, scene = read_scene_package(catalogue, path)
        if "catalogue_sha256" in scene.source and (
                scene.source["catalogue_sha256"] != self.catalogue_digest(game, edition)
                or (scene.source.get("game"), scene.source.get("edition")) != (game, edition)):
            raise ValueError("Compiled scene belongs to a different room library")
        return AssetId(game, edition, room), scene

    def catalogue_digest(self, game, edition):
        return self._catalogues[game, edition].sha256

    def archive_sources(self, game, edition):
        return deepcopy(self._catalogues[game, edition].document["sources"])

    def coverage(self, game, edition):
        return deepcopy(self._catalogues[game, edition].document.get("coverage", {}))

    def editions(self):
        return tuple(sorted(self._catalogues))

    def query(self, game, edition, *, kind=None, room=None, key=None,
              classification=None, name=None, tags=(), group_id=None):
        """Filter by classification, name, tags and a game/edition-scoped group ID."""
        if classification is not None and classification not in CLASSIFICATIONS:
            raise ValueError(f"Unknown classification {classification!r}")
        if isinstance(tags, str):
            tags = (tags,)
        required_tags = {tag.strip().casefold() for tag in tags}
        name = name.strip().casefold() if name is not None else None
        document = self._catalogues[game, edition].document
        matches = []
        for asset in query_catalogue(document, kind=kind, room=room, key=key):
            asset_id = AssetId(game, edition, asset["key"])
            semantic = self.semantics(asset_id)
            if classification is not None and semantic["classification"] != classification:
                continue
            group = group_of(semantic)
            if group_id is not None and group.get("id") != group_id:
                continue
            if name is not None and not any(
                    name in value.casefold() for value in
                    (semantic.get("display_name", ""), group.get("name", ""))):
                continue
            if not required_tags.issubset(semantic["tags"]):
                continue
            matches.append((asset_id, self._with_attached(
                game, edition, dict(deepcopy(asset), semantics=semantic))))
        return matches

    def character_groups(self, game, edition):
        """Return group IDs and individual catalogue records in this edition."""
        groups = {}
        for asset_id, record in self.query(game, edition, kind="costume"):
            group = record["semantics"].get("character_group")
            if group is not None:
                groups.setdefault(group["id"], []).append((asset_id, record))
        return groups

    def asset_groups(self, game, edition):
        """Return every group ID with its (asset ID, record) members of any kind, in catalogue order."""
        groups = {}
        for asset_id, record in self.query(game, edition):
            group = group_of(record["semantics"])
            if group:
                groups.setdefault(group["id"], []).append((asset_id, record))
        return groups

    def capabilities(self, asset_id):
        """Discover available operations from metadata and packaged media."""
        matches = self.query(asset_id.game, asset_id.edition, key=asset_id.key)
        if not matches:
            raise KeyError(asset_id)
        _, record = matches[0]
        media = record.get("media", [])
        metadata = record["metadata"]
        previews = [ref["role"] for ref in media if Path(ref["path"]).suffix in {".png", ".gif"}]
        scenes = [ref["role"] for ref in media if
                  ref["role"].startswith("scene_") and Path(ref["path"]).suffix == ".zip"]
        wavs = [ref["role"] for ref in media if Path(ref["path"]).suffix == ".wav"]
        renditions = []
        if record["kind"] == "sound":
            root = self._catalogues[asset_id.game, asset_id.edition].path.parent
            renditions = sound_rendition_inventory(record, media, root)
        return {
            "preview_roles": previews, "scene_roles": scenes, "audio_roles": wavs,
            "export_roles": [ref["role"] for ref in media],
            "native_renditions": renditions,
            "palette_cycles": deepcopy(metadata.get("palette_cycles", [])),
            "depth_masks": [ref["role"] for ref in media if ref["role"].startswith("zp") or "_zp" in ref["role"]],
        }

    def export_media(self, asset_id, role, output):
        """Export existing media under a new filename with hash verification."""
        source = self.media_path(asset_id, role)
        with source.open("rb") as stream:
            return publish_file(Path(output), stream, digest_file(source))

    def media_path(self, asset_id, role):
        """Resolve and hash-check one media reference without scanning archives."""
        catalogue = self._catalogues[asset_id.game, asset_id.edition]
        matches = query_catalogue(catalogue.document, key=asset_id.key)
        if not matches:
            raise KeyError(asset_id)
        references = [ref for ref in matches[0].get("media", []) if ref["role"] == role]
        if not references:
            references = [ref for ref in self._attached.get(
                (asset_id.game, asset_id.edition), {}).get(asset_id.key, ()) if ref["role"] == role]
        if not references:
            raise KeyError((asset_id, role))
        if len(references) != 1 or not DIGEST.fullmatch(references[0]["sha256"]):
            raise ValueError(f"Invalid media reference for {asset_id} / {role}")
        reference = references[0]
        path = confined_path(Path(reference.get("base", catalogue.path.parent)), reference["path"])
        try:
            checksum = digest_file(path)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Missing media for {asset_id.key} / {role}: {path}. "
                                    "Restore the original file in the registered catalogue folder.") from exc
        if checksum != reference["sha256"]:
            raise ValueError(f"Media hash differs for {asset_id.key} / {role}: {path}. "
                             "Restore the original file in the registered catalogue folder.")
        return path

    def validate(self, game, edition):
        catalogue = self._catalogues[game, edition]
        return validate_media(catalogue.document, catalogue.path.parent)


def source_fingerprints(sources):
    """Validate archive provenance records and compare their content across locations."""
    if not isinstance(sources, list) or not sources:
        raise ValueError("Catalogue needs original archive provenance")
    fingerprints = []
    labels = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("Invalid archive provenance record")
        label, size, checksum = source.get("label"), source.get("size"), source.get("sha256")
        if (not isinstance(label, str) or not label.strip() or label.casefold() in labels or
                type(size) is not int or size <= 0 or not isinstance(checksum, str)
                or not DIGEST.fullmatch(checksum)):
            raise ValueError("Invalid or duplicate archive provenance record")
        labels.add(label.casefold())
        fingerprints.append((size, checksum))
    return sorted(fingerprints)


def read_scene_package(catalogue, path):
    from zipfile import ZipFile

    from .compiled_scene import load_scene_spec, portable_member
    from .scene_media import scene_catalogue_keys

    with ZipFile(path) as package:
        if len(set(package.namelist())) != len(package.namelist()):
            raise ValueError("Compiled scene package has duplicate member names")
        spec = json.loads(package.read("scene.json"))
        source = spec["source"]
        if source_fingerprints(source["archive"]) != source_fingerprints(catalogue["sources"]):
            raise ValueError("Scene archive fingerprints differ from the selected library")
        # Archive labels can change when a library is moved.
        scene_catalogue_keys(dict(spec, source=dict(source, archive=catalogue["sources"])), catalogue)
        scene = load_scene_spec(spec, lambda name: package.read(portable_member(name)))
    return f"room:{source['room_id']}", scene
