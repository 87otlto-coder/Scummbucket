"""Browse independently installed, edition-scoped asset catalogues."""

from dataclasses import dataclass
import json
from pathlib import Path

from .asset_catalogue import query_catalogue, validate_catalogue
from .asset_media import DIGEST, confined_path, digest_file, validate_media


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
    def __init__(self):
        self._catalogues = {}

    def register(self, path, *, edition=None):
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
        if identity in self._catalogues:
            raise ValueError(f"Catalogue already registered for {identity}")
        self._catalogues[identity] = InstalledCatalogue(path, document)
        return identity

    def editions(self):
        return tuple(sorted(self._catalogues))

    def query(self, game, edition, *, kind=None, room=None, key=None):
        from copy import deepcopy

        document = self._catalogues[game, edition].document
        return [(AssetId(game, edition, asset["key"]), deepcopy(asset))
                for asset in query_catalogue(document, kind=kind, room=room, key=key)]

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
