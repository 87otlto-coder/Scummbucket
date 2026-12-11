import copy
import json
from pathlib import Path
import unittest

from scummbucket.asset_intelligence import (
    SCHEMA,
    migrate_v1_overlay,
    parse_intelligence_overlay,
)
from scummbucket.asset_semantics import SCHEMA as V1_SCHEMA, parse_overlay


class AssetIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.room = {"game": "monkey", "edition": "dos-vga-floppy", "key": "room:39"}
        self.object = {"game": "monkey", "edition": "dos-vga-floppy", "key": "object:39:638"}
        self.config = {
            "game": "monkey", "edition": "dos-vga-floppy",
            "key": "room:39/config:9",
        }
        self.document = {
            "schema": SCHEMA,
            "assets": [
                dict(self.room, claims=[]),
                dict(self.object, claims=[
                    {"facet": "role", "value": "structural_scenery",
                     "status": "inferred", "evidence_ids": ["ev-object"]},
                    {"facet": "role", "value": "foreground_scenery",
                     "status": "suggested", "evidence_ids": []},
                ]),
                dict(self.config, parent=self.room, claims=[]),
            ],
            "relationships": [{
                "from": self.object,
                "predicate": "component_of",
                "to": self.config,
                "status": "verified",
                "evidence_ids": ["ev-layout"],
                "attributes": {"layout_id": 9},
            }],
            "evidence": [
                {"id": "ev-object", "type": "archive_structure",
                 "source": {"archive_sha256": "a" * 64, "tag": "OBIM",
                            "resource_id": 638, "offset": 100, "length": 200},
                 "method": "Synthetic archive inventory",
                 "observation": "A decoded object image header exists.",
                 "scope": self.object},
                {"id": "ev-layout", "type": "reference_render",
                 "source": {"capture_id": "synthetic-room-39-layout-9"},
                 "method": "Synthetic pixel and mask comparison",
                 "observation": "The object is present in the verified layout.",
                 "scope": self.config},
            ],
        }

    def test_accepts_multiple_roles_and_verified_room_relationship(self):
        parsed = parse_intelligence_overlay(self.document)
        object_id = ("monkey", "dos-vga-floppy", "object:39:638")
        self.assertEqual(
            [claim["value"] for claim in parsed["assets"][object_id]["claims"]],
            ["structural_scenery", "foreground_scenery"],
        )
        self.assertEqual(parsed["relationships"][0]["predicate"], "component_of")
        self.assertEqual(parsed["relationships"][0]["to"], (
            "monkey", "dos-vga-floppy", "room:39/config:9"
        ))

    def test_same_local_key_is_scoped_by_game_and_edition(self):
        document = copy.deepcopy(self.document)
        document["assets"].extend([
            {"game": "monkey2", "edition": "dos-vga", "key": "costume:1", "claims": []},
            {"game": "monkey", "edition": "dos-vga-cd", "key": "costume:1", "claims": []},
        ])
        parsed = parse_intelligence_overlay(document)
        self.assertIn(("monkey2", "dos-vga", "costume:1"), parsed["assets"])
        self.assertIn(("monkey", "dos-vga-cd", "costume:1"), parsed["assets"])

    def test_rejects_duplicate_asset_identity(self):
        document = copy.deepcopy(self.document)
        document["assets"].append(dict(self.object, claims=[]))
        with self.assertRaisesRegex(ValueError, "Duplicate asset identity"):
            parse_intelligence_overlay(document)

    def test_rejects_unknown_semantic_class_and_role(self):
        for facet, value in (("semantic_class", "pirate-ish"), ("role", "room_decorationish")):
            document = copy.deepcopy(self.document)
            document["assets"][1]["claims"] = [{
                "facet": facet, "value": value, "status": "suggested", "evidence_ids": []
            }]
            with self.subTest(facet=facet), self.assertRaisesRegex(ValueError, "Invalid"):
                parse_intelligence_overlay(document)

    def test_verified_claim_requires_evidence(self):
        document = copy.deepcopy(self.document)
        document["assets"][1]["claims"] = [{
            "facet": "semantic_class", "value": "character",
            "status": "verified", "evidence_ids": []
        }]
        with self.assertRaisesRegex(ValueError, "Verified claims require evidence"):
            parse_intelligence_overlay(document)

    def test_rejects_dangling_evidence_reference(self):
        document = copy.deepcopy(self.document)
        document["assets"][1]["claims"][0]["evidence_ids"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "references missing evidence"):
            parse_intelligence_overlay(document)

    def test_rejects_dangling_relationship_endpoint(self):
        document = copy.deepcopy(self.document)
        document["relationships"][0]["to"]["key"] = "room:39/config:404"
        document["evidence"][1]["scope"] = self.object
        with self.assertRaisesRegex(ValueError, "Relationship endpoint is missing"):
            parse_intelligence_overlay(document)

    def test_rejects_relationship_without_verified_evidence(self):
        document = copy.deepcopy(self.document)
        document["relationships"][0]["evidence_ids"] = []
        with self.assertRaisesRegex(ValueError, "Verified relationships require evidence"):
            parse_intelligence_overlay(document)

    def test_rejects_missing_parent_and_self_parent(self):
        document = copy.deepcopy(self.document)
        document["assets"][2]["parent"]["key"] = "room:404"
        with self.assertRaisesRegex(ValueError, "references missing parent"):
            parse_intelligence_overlay(document)
        document = copy.deepcopy(self.document)
        document["assets"][2]["parent"] = self.config
        with self.assertRaisesRegex(ValueError, "own parent"):
            parse_intelligence_overlay(document)

    def test_rejects_duplicate_relationship(self):
        document = copy.deepcopy(self.document)
        document["relationships"].append(copy.deepcopy(document["relationships"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate relationship"):
            parse_intelligence_overlay(document)

    def test_rejects_duplicate_evidence_ids(self):
        document = copy.deepcopy(self.document)
        document["evidence"].append(copy.deepcopy(document["evidence"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate evidence ID"):
            parse_intelligence_overlay(document)

    def test_rejects_unhashable_status_and_evidence_type_as_value_errors(self):
        document = copy.deepcopy(self.document)
        document["assets"][1]["claims"][0]["status"] = []
        with self.assertRaisesRegex(ValueError, "status must be nonempty"):
            parse_intelligence_overlay(document)
        document = copy.deepcopy(self.document)
        document["evidence"][0]["type"] = {}
        with self.assertRaisesRegex(ValueError, "type must be nonempty"):
            parse_intelligence_overlay(document)

    def test_parser_does_not_mutate_input(self):
        document = copy.deepcopy(self.document)
        original = copy.deepcopy(document)
        parse_intelligence_overlay(document)
        self.assertEqual(document, original)


    def test_supports_kind_specific_room_sound_and_font_facets(self):
        physical = {"game": "monkey", "edition": "dos-vga-floppy", "key": "room:58"}
        logical = {
            "game": "monkey", "edition": "dos-vga-floppy", "key": "room:58/logical:201",
        }
        sound = {"game": "monkey", "edition": "dos-vga-floppy", "key": "sound:110"}
        font = {"game": "monkey", "edition": "dos-vga-floppy", "key": "font:4"}
        document = {
            "schema": SCHEMA,
            "assets": [
                dict(physical, claims=[{
                    "facet": "room_role", "value": "physical_room",
                    "status": "verified", "evidence_ids": ["ev-room"],
                }]),
                dict(logical, parent=physical, claims=[{
                    "facet": "room_role", "value": "logical_location",
                    "status": "verified", "evidence_ids": ["ev-location"],
                }]),
                dict(sound, claims=[{
                    "facet": "sound_role", "value": "music",
                    "status": "suggested", "evidence_ids": ["ev-sound"],
                }]),
                dict(font, claims=[{
                    "facet": "font_role", "value": "dialogue",
                    "status": "suggested", "evidence_ids": ["ev-font"],
                }]),
            ],
            "relationships": [{
                "from": logical, "predicate": "logical_location_maps_to", "to": physical,
                "status": "verified", "evidence_ids": ["ev-location"],
            }],
            "evidence": [
                {"id": "ev-room", "type": "archive_structure", "source": {"room_id": 58},
                 "method": "Synthetic room inventory", "observation": "Physical room resource exists."},
                {"id": "ev-location", "type": "static_disassembly", "source": {"script_id": 1},
                 "method": "Synthetic script audit", "observation": "Logical room maps to physical room."},
                {"id": "ev-sound", "type": "visual_review", "source": {"preview": "synthetic"},
                 "method": "Synthetic audio review", "observation": "Candidate music role."},
                {"id": "ev-font", "type": "visual_review", "source": {"preview": "synthetic"},
                 "method": "Synthetic font review", "observation": "Candidate dialogue font role."},
            ],
        }
        parsed = parse_intelligence_overlay(document)
        self.assertEqual(
            parsed["assets"][("monkey", "dos-vga-floppy", "sound:110")]["claims"][0]["value"],
            "music",
        )
        self.assertEqual(
            parsed["assets"][("monkey", "dos-vga-floppy", "font:4")]["claims"][0]["value"],
            "dialogue",
        )
        self.assertEqual(parsed["relationships"][0]["predicate"], "logical_location_maps_to")

    def test_v1_migration_preserves_identity_status_tags_and_legacy_evidence(self):
        evidence = "Boot script 1 initializes actor 1 with costume 1 and Name(Gu ybrush)."
        group_evidence = "The script assigns the display name Guybrush."
        v1 = {
            "schema": V1_SCHEMA,
            "assets": [{
                "game": "monkey",
                "edition": "dos-vga-floppy",
                "key": "costume:1",
                "classification": "character",
                "display_name": "Guybrush",
                "description": "Main player character",
                "tags": ["Actor", "Player"],
                "verification": "verified",
                "evidence": [evidence],
                "character_group": {
                    "id": "guybrush",
                    "name": "Guybrush Threepwood",
                    "verification": "verified",
                    "evidence": [group_evidence],
                },
            }, {
                "game": "monkey",
                "edition": "dos-vga-floppy",
                "key": "costume:57",
                "classification": "animated_prop",
                "display_name": "Cannon",
                "tags": ["possible-cannon"],
                "verification": "suggested",
                "evidence": ["Visual review of animation 3 facing 180."],
            }],
        }
        migrated = migrate_v1_overlay(v1)
        guybrush = migrated["assets"][("monkey", "dos-vga-floppy", "costume:1")]
        self.assertEqual(guybrush["display_name"], "Guybrush")
        self.assertEqual(guybrush["description"], "Main player character")
        self.assertEqual(guybrush["tags"], ["actor", "player"])
        class_claim = next(c for c in guybrush["claims"] if c["facet"] == "semantic_class")
        group_claim = next(c for c in guybrush["claims"] if c["facet"] == "character_group")
        self.assertEqual((class_claim["value"], class_claim["status"]), ("character", "verified"))
        self.assertEqual((group_claim["value"], group_claim["status"]), ("guybrush", "verified"))
        self.assertEqual(group_claim["attributes"]["name"], "Guybrush Threepwood")
        self.assertIn(evidence, [e["observation"] for e in migrated["evidence"].values()])
        self.assertIn(group_evidence, [e["observation"] for e in migrated["evidence"].values()])
        cannon = migrated["assets"][("monkey", "dos-vga-floppy", "costume:57")]
        cannon_claim = cannon["claims"][0]
        self.assertEqual((cannon_claim["value"], cannon_claim["status"]), ("animated_prop", "suggested"))


    def test_bundled_v1_semantics_migrate_without_loss_or_status_change(self):
        path = Path(__file__).parents[1] / "scummbucket" / "curated_semantics.json"
        source = json.loads(path.read_text(encoding="utf-8"))
        migrated = migrate_v1_overlay(source)
        self.assertEqual(len(migrated["assets"]), len(source["assets"]))
        self.assertEqual(migrated["relationships"], [])
        all_legacy_text = {
            evidence["observation"] for evidence in migrated["evidence"].values()
        }
        for row in source["assets"]:
            identity = (row["game"], row["edition"], row["key"])
            migrated_row = migrated["assets"][identity]
            self.assertEqual(migrated_row.get("display_name"), row.get("display_name"))
            self.assertEqual(migrated_row.get("description"), row.get("description"))
            self.assertEqual(migrated_row["tags"], [tag.casefold() for tag in row.get("tags", [])])
            class_claim = next(
                claim for claim in migrated_row["claims"] if claim["facet"] == "semantic_class"
            )
            self.assertEqual(
                (class_claim["value"], class_claim["status"]),
                (row.get("classification", "unclassified"), row.get("verification", "unverified")),
            )
            self.assertTrue(set(row.get("evidence", [])).issubset(all_legacy_text))
            if "character_group" in row:
                group_claim = next(
                    claim for claim in migrated_row["claims"] if claim["facet"] == "character_group"
                )
                self.assertEqual(group_claim["value"], row["character_group"]["id"])
                self.assertEqual(group_claim["status"], row["character_group"]["verification"])


    def test_real_mi1_pilot_evidence_register_validates_claims_and_preserves_legacy_statuses(self):
        root = Path(__file__).parents[1]
        pilot_path = root / "docs" / "research" / "MI1_C1_PILOT_EVIDENCE.json"
        pilot_source = json.loads(pilot_path.read_text(encoding="utf-8"))
        pilot = parse_intelligence_overlay(pilot_source)
        self.assertEqual(len(pilot["assets"]), 18)
        self.assertEqual(len(pilot["evidence"]), 33)
        self.assertIn(
            "source_code_reference",
            {row["type"] for row in pilot["evidence"].values()},
        )
        self.assertEqual(
            {row["predicate"] for row in pilot["relationships"]},
            {"stored_in", "image_of", "code_for", "component_of"},
        )
        component_edge = next(
            row for row in pilot["relationships"] if row["predicate"] == "component_of"
        )
        self.assertEqual(
            (component_edge["from"][2], component_edge["to"][2], component_edge["status"]),
            ("object:39:539", "room:39", "verified"),
        )

        def claim(asset_key, facet):
            row = pilot["assets"][("monkey", "dos-vga-floppy", asset_key)]
            return next(item for item in row["claims"] if item["facet"] == facet)

        self.assertEqual(
            (claim("costume:57", "semantic_class")["value"],
             claim("costume:57", "semantic_class")["status"]),
            ("animated_prop", "suggested"),
        )
        self.assertEqual(
            (claim("costume:57/animation:3/facing:180", "behavior")["value"],
             claim("costume:57/animation:3/facing:180", "behavior")["status"]),
            ("frame_sequence", "verified"),
        )
        self.assertEqual(
            (claim("costume:89", "semantic_class")["value"],
             claim("costume:89", "semantic_class")["status"]),
            ("special_purpose_sprite", "suggested"),
        )
        self.assertEqual(claim("sound:110", "sound_role")["value"], "music")
        self.assertEqual(claim("sound:160", "sound_role")["value"], "music")
        self.assertEqual(
            (claim("object:39:539", "role")["value"],
             claim("object:39:539", "role")["status"]),
            ("interactive_scenery", "verified"),
        )
        self.assertEqual(
            (claim("object:39:539", "behavior")["value"],
             claim("object:39:539", "behavior")["status"]),
            ("conditional_visibility", "verified"),
        )
        object_claims = pilot["assets"][("monkey", "dos-vga-floppy", "object:39:539")]["claims"]
        self.assertEqual(
            next(c["status"] for c in object_claims
                 if c["facet"] == "behavior" and c["value"] == "interaction_triggered"),
            "verified",
        )
        self.assertEqual(
            next((c["value"], c["status"]) for c in object_claims
                 if c["facet"] == "role" and c["value"] == "room_variant_component"),
            ("room_variant_component", "verified"),
        )
        self.assertEqual(
            next((c["value"], c["status"]) for c in object_claims
                 if c["facet"] == "behavior" and c["value"] == "randomized"),
            ("randomized", "verified"),
        )
        script210 = pilot["evidence"]["ev-object539-script210"]
        self.assertIn("unreachable", script210["observation"])
        script213 = pilot["evidence"]["ev-object539-script213"]
        self.assertIn("below 320", script213["observation"])
        layout_scripts = pilot["evidence"]["ev-room39-layout-scripts"]
        self.assertIn("drawObject(539,11,13)", layout_scripts["observation"])
        opcodes = pilot["evidence"]["ev-object539-entrypoint-opcodes"]["source"]["entrypoint_opcodes"]
        self.assertEqual(
            [(row["verb_id"], row["opcode_hex"], row["mnemonic"]) for row in opcodes],
            [(9, "0x0A", "o5_startScript"), (10, "0x00", "o5_stopObjectCode"),
             (90, "0x1A", "o5_move"), (255, "0xD8", "o5_printEgo")],
        )
        verb_table = pilot["evidence"]["ev-object539-verb-table"]["source"]
        self.assertEqual(
            [(row["verb_id"], row["entrypoint_offset"]) for row in verb_table["verb_entries"]],
            [(9, 58), (10, 65), (90, 52), (255, 66)],
        )
        self.assertEqual(opcodes[2]["operation"], "variable assignment (result variable receives a direct/variable word)")
        script_candidates = pilot["evidence"]["ev-room39-script-byte-candidates"]["source"]["candidates"]
        self.assertEqual(
            [(row["script_id"], row["body_offset"]) for row in script_candidates],
            [(200, 302), (200, 1264), (201, 347)],
        )
        image_child = pilot["assets"][("monkey", "dos-vga-floppy", "object:39:539/image:bitmap")]
        self.assertEqual(image_child["parent"], ("monkey", "dos-vga-floppy", "object:39:539"))
        self.assertEqual(
            next(r["predicate"] for r in pilot["relationships"] if r["from"][2] == "object:39:539/image:bitmap"),
            "image_of",
        )
        self.assertNotIn(("monkey", "dos-vga-floppy", "object:39:539/image:im01"), pilot["assets"])
        self.assertEqual(
            pilot["assets"][("monkey", "dos-vga-floppy", "object:39:539/state:initial")]["parent"],
            ("monkey", "dos-vga-floppy", "object:39:539"),
        )

        font = pilot["assets"][("monkey", "dos-vga-floppy", "font:4")]
        text_sprite = pilot["assets"][("monkey", "dos-vga-floppy", "costume:89")]
        self.assertNotEqual(font, text_sprite)
        self.assertEqual(
            pilot["assets"][("monkey", "dos-vga-floppy", "font:4/glyph:65")]["parent"],
            ("monkey", "dos-vga-floppy", "font:4"),
        )

        legacy_path = root / "scummbucket" / "curated_semantics.json"
        legacy = parse_overlay(json.loads(legacy_path.read_text(encoding="utf-8")))
        for key in ("costume:1", "costume:57", "costume:89"):
            identity = ("monkey", "dos-vga-floppy", key)
            previous = legacy[identity]
            current = claim(key, "semantic_class")
            self.assertEqual(
                (current["value"], current["status"]),
                (previous["classification"], previous["verification"]),
            )
        self.assertEqual(claim("costume:1", "character_group")["status"], "verified")

    def test_v1_migration_does_not_invent_a_classification_or_upgrade_status(self):
        v1 = {
            "schema": V1_SCHEMA,
            "assets": [{
                "game": "monkey", "edition": "dos-vga-floppy", "key": "costume:120",
                "verification": "unverified", "evidence": [],
            }],
        }
        migrated = migrate_v1_overlay(v1)
        row = migrated["assets"][("monkey", "dos-vga-floppy", "costume:120")]
        self.assertEqual(row["claims"][0]["value"], "unclassified")
        self.assertEqual(row["claims"][0]["status"], "unverified")
        self.assertEqual(row["claims"][0]["evidence_ids"], [])


if __name__ == "__main__":
    unittest.main()
