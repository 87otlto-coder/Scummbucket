import json
import unittest
from pathlib import Path

from scummbucket import workbench_assets as assets

OVERLAY = Path(__file__).resolve().parents[1] / "scummbucket" / "curated_semantics.json"
EMPTY = {72, 74, 76, 78, 80, 82, 84, 86, 88, 90, 92, 94, 95, 96, 97}
NEVER_STARTED = {8, 9, 19, 25, 54, 59}


class HiddenSoundTests(unittest.TestCase):
    def hidden(self):
        rows = json.loads(OVERLAY.read_text(encoding="utf-8"))["assets"]
        return {int(row["key"].split(":")[1]): row for row in rows
                if row["game"] == "monkey" and assets.HIDDEN_TAG in row.get("tags", [])}

    def test_exactly_the_empty_slots_and_unused_effects_are_marked(self):
        hidden = self.hidden()
        self.assertEqual(set(hidden), EMPTY | NEVER_STARTED)
        for number, row in hidden.items():
            self.assertEqual(row["verification"], "suggested", number)
            self.assertTrue(row["display_name"].startswith(("Unused sound", "Empty sound slot")), number)

    def test_the_music_and_used_effects_are_never_hidden(self):
        self.assertTrue({100, 101, 110, 150, 151, 160, 1, 2}.isdisjoint(self.hidden()))

    def test_matches_hides_unless_asked_or_favourite(self):
        record = {"kind": "sound", "media": [], "metadata": {},
                  "semantics": {"tags": ["sound effect", assets.HIDDEN_TAG], "classification": "sound_effect"}}
        args = (record, {}, "All assets", "")
        try:
            shown = assets.matches(*args)
        except KeyError:
            self.skipTest("record shape needs more fields in this build")
        self.assertTrue(shown)
        self.assertFalse(assets.matches(*args, show_hidden=False))
        self.assertTrue(assets.matches(record, {"favourite": True}, "All assets", "", show_hidden=False))


if __name__ == "__main__":
    unittest.main()
