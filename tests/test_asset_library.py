from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scummbucket.asset_catalogue import SCHEMA
from scummbucket.asset_library import AssetId, AssetLibrary


class AssetLibraryTests(unittest.TestCase):
    def test_scopes_local_keys_to_game_and_edition(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            library = AssetLibrary()
            for n, (game, edition) in enumerate(
                    (("monkey", "dos-vga-floppy"), ("monkey", "dos-vga-cd"), ("monkey2", "dos-vga"))):
                folder = root / str(n)
                folder.mkdir()
                content = bytes([n])
                source = folder / "room.png"
                source.write_bytes(content)
                catalogue = folder / "catalogue.json"
                catalogue.write_text(json.dumps({
                    "schema": SCHEMA, "game": game,
                    "assets": [{"kind": "room", "key": "room:7", "metadata": {"id": 7},
                                "references": [], "media": [{"role": "room_layer", "path": "room.png",
                                                             "sha256": sha256(content).hexdigest()}]}],
                }), encoding="utf-8")
                self.assertEqual(library.register(catalogue, edition=edition), (game, edition))
                [(asset_id, record)] = library.query(game, edition, room=7)
                self.assertEqual(asset_id, AssetId(game, edition, "room:7"))
                self.assertEqual(library.media_path(asset_id, "room_layer").read_bytes(), content)
                self.assertEqual(library.capabilities(asset_id)["preview_roles"], ["room_layer"])
                copy = folder / "export.png"
                self.assertEqual(library.export_media(asset_id, "room_layer", copy), "written")
                self.assertEqual(copy.read_bytes(), content)
                record["key"] = "room:8"
                self.assertEqual(library.query(game, edition, room=7)[0][1]["key"], "room:7")
            self.assertEqual(len(library.editions()), 3)
            with self.assertRaises(ValueError):
                library.register(catalogue, edition=edition)
            source.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "Media hash differs"):
                library.media_path(asset_id, "room_layer")
