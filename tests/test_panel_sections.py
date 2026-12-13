"""Create side-panel sections: defaults, accordion rule and preferences (pure)."""

import json
import unittest

from scummbucket import panel_sections as ps


class PanelSectionTests(unittest.TestCase):
    def test_defaults_per_scene_kind(self):
        state = ps.load({})
        self.assertTrue(state["accordion"])
        self.assertEqual(state["open"]["picture"], ["layer"])
        self.assertEqual(state["open"]["audio"], ["audio"])
        self.assertEqual(ps.scene_kind(True), "audio")
        self.assertEqual(ps.scene_kind(False), "picture")

    def test_accordion_opens_one_and_closes_the_rest(self):
        self.assertEqual(ps.toggle(["layer"], "camera", True), ["camera"])
        self.assertEqual(ps.toggle(["camera"], "camera", True), [])
        self.assertEqual(ps.toggle(["layer"], "audio", False), ["layer", "audio"])
        self.assertEqual(ps.toggle(["layer", "audio"], "layer", False), ["audio"])
        self.assertEqual(ps.ensure_open(["layer"], "audio", True), ["audio"])
        self.assertEqual(ps.ensure_open(["audio"], "audio", True), ["audio"])
        with self.assertRaises(ValueError):
            ps.toggle([], "timeline", True)

    def test_turning_the_accordion_on_keeps_one_section(self):
        self.assertEqual(ps.set_accordion(["layer", "audio"], True, keep="audio"), ["audio"])
        self.assertEqual(ps.set_accordion(["layer", "audio"], True), ["layer"])
        self.assertEqual(ps.set_accordion(["layer", "audio"], False), ["layer", "audio"])
        state = {"accordion": False, "open": {"picture": ["layer", "camera"], "audio": ["audio", "camera"]}}
        new = ps.update(state, "picture", accordion=True)
        self.assertEqual(new["open"], {"picture": ["layer"], "audio": ["camera"]})

    def test_update_keeps_kinds_apart(self):
        state = ps.update(ps.defaults(), "audio", ["camera"])
        self.assertEqual(state["open"], {"picture": ["layer"], "audio": ["camera"]})

    def test_preferences_round_trip_and_old_files(self):
        old = {"libraries": {}, "show_hidden_assets": False}
        snapshot = json.dumps(old, sort_keys=True)
        self.assertEqual(ps.load(old), ps.defaults())
        self.assertEqual(json.dumps(old, sort_keys=True), snapshot)  # reading never changes it
        state = ps.update(ps.defaults(), "picture", ["camera", "audio"], accordion=False)
        saved = ps.save(old, state)
        self.assertEqual(saved["libraries"], {})
        self.assertEqual(ps.load(json.loads(json.dumps(saved))), state)

    def test_malformed_values_fall_back(self):
        for raw in ("yes", [], {"accordion": "no", "open": "layer"},
                    {"open": {"picture": "layer", "audio": ["nope", 3]}}):
            state = ps.load({ps.PREFERENCE_KEY: raw})
            self.assertIn(state["accordion"], (True,))
            self.assertIn(state["open"]["picture"], (["layer"],))
        self.assertEqual(ps.load({ps.PREFERENCE_KEY: {"open": {"audio": ["nope"]}}})["open"]["audio"], [])
        # Several open sections with the accordion on: the first in panel order is kept.
        state = ps.load({ps.PREFERENCE_KEY: {"accordion": True, "open": {"picture": ["audio", "camera"]}}})
        self.assertEqual(state["open"]["picture"], ["camera"])
        self.assertEqual(ps.load(None), ps.defaults())

    def test_header_text(self):
        self.assertEqual(ps.header_text("audio", True), "▾ Audio tracks")
        self.assertEqual(ps.header_text("layer", False), "▸ Layer properties")


if __name__ == "__main__":
    unittest.main()
