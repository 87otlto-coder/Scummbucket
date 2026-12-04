"""Browse independently installed, edition-scoped asset catalogues."""

from copy import deepcopy
from dataclasses import dataclass
import json
from pathlib import Path

from .asset_catalogue import query_catalogue, validate_catalogue
from .asset_semantics import CLASSIFICATIONS, read_overlay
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


class AssetLibrary:
    def __init__(self, *, semantic_overlay=None):
        self._catalogues = {}
        self._semantics = read_overlay(Path(__file__).with_name("curated_semantics.json"))
        if semantic_overlay is not None:
            self._semantics.update(read_overlay(Path(semantic_overlay)))

    def semantics(self, asset_id):
        """Return semantic metadata independently of the technical record."""
        return deepcopy(self._semantics.get(
            (asset_id.game, asset_id.edition, asset_id.key),
            {"classification": "unclassified", "verification": "unverified", "tags": [], "evidence": []},
        ))

    def register(self, path, *, edition=None, replace=False):
        """Mount a catalogue. Legacy catalogues need an explicit edition."""
        path = Path(path).resolve(strict=True)
        document = json.loads(path.read_bytes())
        validate_catalogue(document)
        declared = document.get("edition")
        if declared is not None and edition is not None and declared != edition:
            raise ValueError("Requested edition conflicts with catalogue edition")
        identity = document["game"], edition if edition is not None else declared
        if any(not isinstance(part, str) or not part.strip() for part in identity):
            raise ValueError("Catalogue requires a game and edition identifier")
        if identity in self._catalogues and not replace:
            raise ValueError(f"Catalogue already registered for {identity}")
        self._catalogues[identity] = InstalledCatalogue(path, document)
        return identity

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
        if digest_file(path) != reference["sha256"]:
            raise ValueError(f"Media hash differs for {asset_id} / {role}")
        return path

    def validate(self, game, edition):
        catalogue = self._catalogues[game, edition]
        return validate_media(catalogue.document, catalogue.path.parent)
