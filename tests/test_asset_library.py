from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scummbucket.asset_catalogue import SCHEMA
from scummbucket.asset_library import AssetId, AssetLibrary
from scummbucket.asset_semantics import SCHEMA as OVERLAY_SCHEMA, parse_overlay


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

    def test_semantic_filters_and_regeneration_preserve_scoped_annotations(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            overlay = root / "semantics.json"
            entries = [
                {"game": "example", "edition": "floppy", "key": "costume:57",
                 "classification": "animated_prop", "display_name": "Harbour Cannon",
                 "tags": ["Equipment", "Harbour"], "verification": "suggested",
                 "description": "Possible stationary prop", "evidence": ["Pose sample"]},
                {"game": "example", "edition": "cd", "key": "costume:57",
                 "classification": "creature", "display_name": "Crab", "tags": ["harbour"]},
                {"game": "other", "edition": "floppy", "key": "costume:57",
                 "classification": "character", "display_name": "Sailor"},
            ]
            overlay.write_text(json.dumps({"schema": OVERLAY_SCHEMA, "assets": entries}), encoding="utf-8")

            def mount(generation):
                library = AssetLibrary(semantic_overlay=overlay)
                for item in entries:
                    game, edition = item["game"], item["edition"]
                    path = root / f"{game}-{edition}-{generation}.json"
                    path.write_text(json.dumps({
                        "schema": SCHEMA, "game": game, "edition": edition,
                        "assets": [{"kind": "costume", "key": f"costume:{number}", "references": [],
                                    "metadata": {"id": number, "source_offset": generation}}
                                   for number in (57, 58)]
                    }), encoding="utf-8")
                    library.register(path)
                    self.assertNotIn("semantics", json.loads(path.read_bytes())["assets"][0])
                return library

            before = mount(1)
            [(key, row)] = before.query("example", "floppy", classification="animated_prop",
                                        name=" cAnNoN ", tags=["equipment", "HARBOUR"])
            self.assertEqual(key, AssetId("example", "floppy", "costume:57"))
            self.assertEqual(row["kind"], "costume")
            self.assertEqual(row["semantics"]["verification"], "suggested")
            self.assertEqual(before.query("example", "floppy", tags=["equipment", "seaside"]), [])
            self.assertEqual(before.query("example", "floppy", classification="unclassified")[0][0].key, "costume:58")
            self.assertEqual(before.query("example", "cd", name="crab")[0][0].edition, "cd")
            self.assertEqual(before.query("other", "floppy", classification="character")[0][0].game, "other")
            row["semantics"]["tags"].clear()
            self.assertEqual(before.semantics(key)["tags"], ["equipment", "harbour"])
            after = mount(2)
            self.assertEqual(after.semantics(key), before.semantics(key))
            self.assertEqual(after.query("example", "floppy", key=key.key)[0][1]["metadata"]["source_offset"], 2)

    def test_overlay_rejects_conflicting_scoped_identifiers_and_invalid_evidence(self):
        row = {"game": "example", "edition": "dos", "key": "costume:7", "classification": "creature"}
        with self.assertRaisesRegex(ValueError, "Duplicate semantic asset identifier"):
            parse_overlay({"schema": OVERLAY_SCHEMA, "assets": [row, dict(row, classification="character")]})
        with self.assertRaisesRegex(ValueError, "require evidence"):
            parse_overlay({"schema": OVERLAY_SCHEMA, "assets": [dict(row, verification="verified")]})
        with self.assertRaisesRegex(ValueError, "Invalid semantic overlay fields"):
            parse_overlay({"schema": OVERLAY_SCHEMA, "assets": [dict(row, source_offset=51)]})

    def test_local_annotation_replaces_a_curated_entry_without_changing_its_key(self):
        key = AssetId("monkey", "dos-vga-floppy", "costume:57")
        self.assertEqual(AssetLibrary().semantics(key)["verification"], "suggested")
        with TemporaryDirectory() as temp:
            path = Path(temp) / "local.json"
            path.write_text(json.dumps({"schema": OVERLAY_SCHEMA, "assets": [
                {"game": key.game, "edition": key.edition, "key": key.key,
                 "display_name": "User edit", "classification": "unclassified"}
            ]}), encoding="utf-8")
            edited = AssetLibrary(semantic_overlay=path).semantics(key)
            self.assertEqual((edited["display_name"], edited["classification"]), ("User edit", "unclassified"))
            self.assertEqual(AssetLibrary().semantics(key)["display_name"], "Cannon")
