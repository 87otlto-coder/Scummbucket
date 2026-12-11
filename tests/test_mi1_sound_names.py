import json
import unittest
from pathlib import Path

OVERLAY = Path(__file__).resolve().parents[1] / "scummbucket" / "curated_semantics.json"
EFFECTS = range(1, 72)
MUSIC = [*range(100, 119), *range(150, 169)]
EMPTY = (72, 74, 76, 78, 80, 82, 84, 86, 88, 90, 92, 94, 95, 96, 97)


class Mi1SoundNameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads(OVERLAY.read_text(encoding="utf-8"))["assets"]
        cls.rows = {row["key"]: row for row in rows if row["game"] == "monkey" and row["key"].startswith("sound:")}

    def test_every_mi1_sound_slot_has_a_name(self):
        for sound in [*EFFECTS, *MUSIC, *EMPTY]:
            row = self.rows.get(f"sound:{sound}")
            self.assertIsNotNone(row, sound)
            self.assertTrue(row["display_name"].strip(), sound)
            self.assertTrue(row["evidence"], sound)

    def test_classes(self):
        for sound in EFFECTS:
            self.assertEqual(self.rows[f"sound:{sound}"]["classification"], "sound_effect", sound)
        for sound in MUSIC:
            self.assertEqual(self.rows[f"sound:{sound}"]["classification"], "music", sound)
        for sound in EMPTY:
            self.assertEqual(self.rows[f"sound:{sound}"]["classification"], "unclassified", sound)

    def test_adlib_and_mt32_partners_share_a_name(self):
        for sound in range(100, 119):
            self.assertEqual(self.rows[f"sound:{sound}"]["display_name"],
                             self.rows[f"sound:{sound + 50}"]["display_name"], sound)

    def test_owner_verified_main_theme_is_kept(self):
        for sound in (110, 160):
            row = self.rows[f"sound:{sound}"]
            self.assertEqual(row["verification"], "verified")
            self.assertIn("Main theme", row["display_name"])

    def test_only_owner_entries_are_verified(self):
        verified = sorted(key for key, row in self.rows.items() if row["verification"] == "verified")
        self.assertEqual(verified, ["sound:110", "sound:160"])


if __name__ == "__main__":
    unittest.main()
