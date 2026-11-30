import unittest

from scummbucket.script_relationships import verified_operands


class ScriptRelationshipTests(unittest.TestCase):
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
