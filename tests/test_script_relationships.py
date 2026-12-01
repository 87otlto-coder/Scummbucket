import unittest

from scummbucket.script_relationships import initialization_pairs, verb_entries, verified_operands


class ScriptRelationshipTests(unittest.TestCase):
    def test_pickup_uses_word_object_and_byte_room(self):
        body = bytes([0x25, 0x34, 0x12, 9, 0x65, 0x78, 0x56, 3, 0, 0])
        output = "[0000] (25) pickupObject(...);\n[0004] (65) pickupObject(...);\n[0009] (00) stop();\nEND"
        direct, dynamic = verified_operands(body, output)
        self.assertEqual(direct["operands"], {"object_id": {"mode": "constant", "value": 0x1234},
                                              "room_id": {"mode": "constant", "value": 9}})
        self.assertEqual(dynamic["operands"]["object_id"]["value"], 0x5678)
        self.assertEqual(dynamic["operands"]["room_id"]["mode"], "runtime_variable")

    def test_later_actor_commands_and_unparsed_name(self):
        body = bytes([0x13, 3, 2, 8, 9, 13, 65, 0, 1, 42, 14, 6, 13, 255, 1, 0, 255, 0])
        output = "[0000] (13) ActorOps(...);\n[0011] (00) stopObjectCode();\nEND"
        costume, initial, unresolved = verified_operands(body, output)
        self.assertEqual(costume["operands"]["costume_id"]["value"], 42)
        self.assertEqual(initial["operands"]["animation_id"]["value"], 6)
        self.assertEqual(unresolved["operation"], "actorOpsUnresolved")
        self.assertEqual(initialization_pairs([costume, initial, unresolved]), [])
        self.assertEqual(initialization_pairs([costume, initial]), [
            {"instruction_offset": 0, "runtime_verified": False, "actor_id": 3,
             "costume_id": 42, "animation_id": 6},
        ])

    def test_verb_entry_offsets_are_checked_against_disassembly(self):
        raw = b"VERB\0\0\0\x0d" + bytes([4, 12, 0, 0, 0])
        self.assertEqual(verb_entries(raw), [{"verb": 4, "chunk_offset": 12}])
        self.assertEqual(verified_operands(raw, "[000C] (00) stopObjectCode();\nEND",
                                           minimum_offset=12, required_offsets=(12,)), [])
        with self.assertRaisesRegex(ValueError, "outside script data"):
            verb_entries(raw[:9] + bytes([10]) + raw[10:])

    def test_costume_assignment_uses_first_actor_subcommand(self):
        body = bytes([0x13, 3, 1, 42, 0xFF, 0x2D, 3, 20, 0x13, 3, 3, 1, 0xFF, 0])
        output = (
            "[0000] (13) ActorOps(3,[Costume(42)]);\n"
            "[0005] (2D) putActorInRoom(3,20);\n"
            "[0008] (13) ActorOps(3,[Sound(1)]);\n"
            "[000D] (00) stopObjectCode();\nEND"
        )
        costume, room = verified_operands(body, output)
        self.assertEqual(costume["operation"], "setActorCostume")
        self.assertEqual(costume["subopcode_body_offset"], 2)
        self.assertEqual(costume["operands"]["costume_id"]["value"], 42)
        self.assertEqual(room["operands"]["room_id"]["value"], 20)

    def test_immediates_and_indexed_variables(self):
        body = bytes([0x1C, 9, 0x91, 0, 0x20, 1, 0, 7, 0x00])
        output = "[0000] (1C) startSound(9);\n[0002] (91) animateActor(VAR[0 + 1],7);\n[0008] (00) stopObjectCode();\nEND"
        sound, actor = verified_operands(body, output)
        self.assertEqual(sound["operands"], {"sound_id": {"mode": "constant", "value": 9}})
        self.assertEqual(actor["operands"], {"actor_id": {"mode": "runtime_variable"},
                                              "animation_command": {"mode": "constant", "value": 7}})
        self.assertFalse(actor["runtime_verified"])

    def test_conflicting_and_truncated_boundaries_are_rejected(self):
        body = bytes([0x1C, 0x00])
        with self.assertRaisesRegex(ValueError, "disagrees with source"):
            verified_operands(body, "[0000] (3C) stopSound(0);\nEND")
        with self.assertRaisesRegex(ValueError, "Truncated immediate"):
            verified_operands(body, "[0000] (1C) startSound(0);\n[0001] (00) stopObjectCode();\nEND")
