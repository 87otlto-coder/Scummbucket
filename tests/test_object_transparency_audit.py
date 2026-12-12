"""Transparency audit counts on synthetic decoded states (no game data)."""

import unittest

from scummbucket.object_transparency_audit import markdown, state_stats, summarise


def state(rows):
    """rows of (index, see_through) per pixel; 8 pixels wide per strip."""
    indices = bytes(value for row in rows for value, _ in row)
    alpha = bytes(0 if hidden else 255 for row in rows for _, hidden in row)
    return indices, alpha, len(rows[0]), len(rows)


class StateStatsTests(unittest.TestCase):
    def test_opaque_strip_keeps_transparent_index_visible_and_flags_it(self):
        # Strip 0 is opaque (its codec has no transparency): index 5 stays visible.
        # Strip 1 is transparent: index 5 becomes see-through.
        row = [(5, False)] * 4 + [(9, False)] * 4 + [(5, True)] * 4 + [(9, False)] * 4
        indices, alpha, width, height = state([row, row])
        stats = state_stats(indices, alpha, width, height, [False, True], 5)
        self.assertEqual(stats["pixels_with_transparent_index"], 16)
        self.assertEqual(stats["see_through_pixels"], 8)
        self.assertEqual(stats["opaque_pixels_with_transparent_index"], 8)
        self.assertEqual(stats["transparent_codec_strips"], 1)
        self.assertIn("transparent_index_in_opaque_strips", stats["flags"])
        self.assertIn("mixed_strip_transparency", stats["flags"])
        self.assertIn("transparent_index_heavy", stats["flags"])
        self.assertNotIn("mostly_see_through", stats["flags"])

    def test_fully_opaque_v4_style_state_has_no_flags(self):
        indices, alpha, width, height = state([[(3, False)] * 8] * 4)
        stats = state_stats(indices, alpha, width, height, [False], 255)
        self.assertEqual(stats["see_through_pixels"], 0)
        self.assertEqual(stats["flags"], [])

    def test_see_through_pixel_without_the_index_is_an_error(self):
        indices, alpha, width, height = state([[(3, True)] + [(3, False)] * 7])
        with self.assertRaises(ValueError):
            state_stats(indices, alpha, width, height, [True], 255)

    def test_report_lists_room_rows_and_outliers(self):
        indices, alpha, width, height = state([[(5, True)] * 8] * 2)
        row = dict(room=28, object=335, state="IM01", status="decoded", codecs={"44": 1},
                   **state_stats(indices, alpha, width, height, [True], 5))
        audit = {"game": "test", "edition": "synthetic", "rows": [row], "summary": summarise([row])}
        text = markdown(audit, rooms=[28])
        self.assertIn("| 28 | 335 | IM01 | 8x2 | 100% |", text)
        self.assertIn("## Room 28: every object state", text)
        self.assertEqual(audit["summary"]["flags"], {"mostly_see_through": 1, "transparent_index_heavy": 1})


if __name__ == "__main__":
    unittest.main()
