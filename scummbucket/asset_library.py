"""Browse independently installed, edition-scoped asset catalogues."""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from .asset_catalogue import query_catalogue, validate_catalogue
from .asset_semantics import CLASSIFICATIONS, parse_overlay, read_overlay
from .asset_media import (
    DIGEST, confined_path, digest_file, publish_file, sound_rendition_inventory, validate_media,
)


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
            group = semantic.get("character_group", {})
            if group_id is not None and group.get("id") != group_id:
                continue
            if name is not None and not any(
                    name in value.casefold() for value in
                    (semantic.get("display_name", ""), group.get("name", ""))):
                continue
            if not required_tags.issubset(semantic["tags"]):
                continue
            matches.append((asset_id, dict(deepcopy(asset), semantics=semantic)))
        return matches

    def character_groups(self, game, edition):
        """Return group IDs and individual catalogue records in this edition."""
        groups = {}
        for asset_id, record in self.query(game, edition, kind="costume"):
            group = record["semantics"].get("character_group")
            if group is not None:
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
            raise KeyError((asset_id, role))
        if len(references) != 1 or not DIGEST.fullmatch(references[0]["sha256"]):
            raise ValueError(f"Invalid media reference for {asset_id} / {role}")
        reference = references[0]
        path = confined_path(catalogue.path.parent, reference["path"])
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
