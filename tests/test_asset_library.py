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

    def test_character_groups_are_scoped_and_provisional(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            group = {"id": "hero", "name": "Hero", "verification": "suggested",
                     "evidence": ["Visual resemblance"]}
            entries = [{"game": "example", "edition": edition, "key": f"costume:{n}",
                        "classification": "character", "character_group": group}
                       for edition in ("floppy", "cd") for n in (1, 2)]
            entries.append({"game": "example", "edition": "floppy", "key": "costume:3",
                            "classification": "special_purpose_sprite", "display_name": "Text"})
            overlay = root / "overlay.json"
            overlay.write_text(json.dumps({"schema": OVERLAY_SCHEMA, "assets": entries}), encoding="utf-8")
            library = AssetLibrary(semantic_overlay=overlay)
            for edition in ("floppy", "cd"):
                path = root / f"{edition}.json"
                path.write_text(json.dumps({"schema": SCHEMA, "game": "example", "edition": edition,
                    "assets": [{"kind": "costume", "key": f"costume:{n}", "references": [],
                                "metadata": {"id": n}} for n in (1, 2, 3)]}), encoding="utf-8")
                library.register(path)
            matches = library.query("example", "floppy", group_id="hero", name="hero")
            self.assertEqual([key.key for key, _ in matches], ["costume:1", "costume:2"])
            self.assertEqual({key.edition for key, _ in matches}, {"floppy"})
            self.assertEqual(library.character_groups("example", "cd")["hero"][0][0].edition, "cd")
            self.assertEqual(matches[0][1]["semantics"]["character_group"]["verification"], "suggested")
            self.assertEqual(library.query("example", "floppy", classification="special_purpose_sprite")[0][0].key,
                             "costume:3")
            for invalid in (dict(group, evidence=[]), dict(group, id=""), dict(group, verification="unknown")):
                with self.assertRaises(ValueError):
                    parse_overlay({"schema": OVERLAY_SCHEMA, "assets": [dict(entries[0], character_group=invalid)]})
            with self.assertRaises(ValueError):
                parse_overlay({"schema": OVERLAY_SCHEMA, "assets": [dict(entries[0], classification="animated_prop")]})

    def test_any_kind_of_asset_can_share_a_group(self):
        from scummbucket.asset_intelligence import migrate_v1_overlay
        from scummbucket.workbench_assets import inspector_sections, matches

        with TemporaryDirectory() as temp:
            path = Path(temp) / "catalogue.json"
            group = {"id": "hero", "name": "Hero", "verification": "suggested", "evidence": ["Stated by the producer"]}
            kinds = {"object:1:1": ("object", "character"), "object:1:2": ("object", "prop"),
                     "object:1:3": ("object", "unclassified"), "sound:1": ("sound", "sound_effect"),
                     "room:1": ("room", "unclassified")}
            path.write_text(json.dumps({"schema": SCHEMA, "game": "example", "edition": "any", "assets": [
                {"kind": kind, "key": key, "references": ["room:1"] if kind == "object" else [],
                 "metadata": {"id": int(key.rsplit(":", 1)[1]), **({"room": 1} if kind == "object" else {})}}
                for key, (kind, _) in kinds.items()]}), encoding="utf-8")
            rows = [{"game": "example", "edition": "any", "key": key, "classification": classification,
                     "asset_group": group} for key, (_, classification) in kinds.items()]
            overlay = {"schema": OVERLAY_SCHEMA, "assets": rows}
            local = Path(temp) / "overlay.json"
            local.write_text(json.dumps(overlay), encoding="utf-8")
            library = AssetLibrary(semantic_overlay=local)
            library.register(path)
            members = library.asset_groups("example", "any")["hero"]
            self.assertEqual({asset.key for asset, _ in members}, set(kinds))
            self.assertEqual(len(library.query("example", "any", group_id="hero", name="hero")), len(kinds))
            # Membership does not change what an asset is.
            self.assertEqual([asset.key for asset, _ in library.query("example", "any", classification="prop")],
                             ["object:1:2"])
            asset, record = next(row for row in members if row[0].key == "sound:1")
            self.assertTrue(matches(record, {}, "Sound effects", "hero"))
            self.assertIn(("Group", "Hero"), dict(inspector_sections(asset, record, {}))["Catalogue"])
            claims = [claim for row in migrate_v1_overlay(overlay)["assets"].values() for claim in row["claims"]
                      if claim["facet"] == "asset_group"]
            self.assertEqual({(c["value"], c["status"]) for c in claims}, {("hero", "suggested")})
            self.assertEqual(len(claims), len(kinds))
            for invalid in (dict(group, evidence=[]), dict(group, name=" x"), {"id": "hero"}, "hero"):
                with self.assertRaises(ValueError):
                    parse_overlay({"schema": OVERLAY_SCHEMA, "assets": [dict(rows[0], asset_group=invalid)]})

    def test_asset_group_is_listed_before_the_character_group(self):
        from scummbucket.asset_semantics import group_of

        character, any_asset = {"id": "a", "name": "A"}, {"id": "b", "name": "B"}
        self.assertEqual(group_of({}), {})
        self.assertEqual(group_of({"character_group": character}), character)
        self.assertEqual(group_of({"character_group": character, "asset_group": any_asset}), any_asset)

    def test_contact_sheet_prefers_larger_drawable_pose_across_selections(self):
        from unittest.mock import Mock, patch
        from PIL import Image
        from scummbucket.costume_contact_sheet import sample_costume
        library = Mock()
        roles = [f"scene_costume_{n}_180" for n in range(16)]
        library.capabilities.return_value = {"scene_roles": roles}
        library.media_path.side_effect = lambda asset_id, role: role
        def load(role):
            scene = Mock(duration_ms=400)
            def frame(time):
                image = Image.new("RGBA", (12, 12))
                if role == roles[-1] and time == 200:
                    image.paste((255, 0, 0, 255), (2, 2, 10, 10))
                else:
                    image.putpixel((0, 0), (255, 255, 255, 255))
                return image
            scene.frame_at.side_effect = frame
            return scene
        with patch("scummbucket.costume_contact_sheet.load_scene", side_effect=load) as loader:
            image, role = sample_costume(library, AssetId("example", "dos", "costume:1"))
        self.assertEqual(role, roles[-1])
        self.assertEqual(image.size, (8, 8))
        self.assertEqual(loader.call_count, 12)
