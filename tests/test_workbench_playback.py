import unittest
from scummbucket.workbench_assets import natural_key
from scummbucket.workbench_playback import MODES, Playback


class WorkbenchPlaybackTests(unittest.TestCase):
    def test_intro_and_repeat_modes(self):
        timing = Playback("repeating", 500, 100, 200, 300)
        self.assertEqual(timing.advance(525, MODES[0]), (225, True))
        self.assertEqual(timing.advance(525, MODES[1]), (25, True))
        self.assertEqual(timing.advance(525, MODES[2]), (225, True))
        self.assertEqual(timing.advance(525, MODES[3]), (499, False))

    def test_natural_nested_sort(self):
        keys = ["object:10:1", "object:2:11", "object:2:9", "room:70", "room:7"]
        self.assertEqual(sorted(keys, key=natural_key),
                         ["object:2:9", "object:2:11", "object:10:1", "room:7", "room:70"])
        self.assertLess(natural_key("Animation 2 · Facing 90"), natural_key("Animation 2 · Facing 180"))
