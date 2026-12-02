import unittest

from scummbucket.indexed_viewport import IndexedViewport


class IndexedViewportTests(unittest.TestCase):
    def test_scroll_and_restore_retain_untouched_pixels(self):
        viewport = IndexedViewport(4, 2, 8, bytes(range(1, 9)))
        viewport.scroll_to(7)
        self.assertEqual(viewport.pixels, bytes([0, 1, 2, 3, 0, 5, 6, 7]))
        self.assertEqual(viewport.known, bytes([0, 1, 1, 1, 0, 1, 1, 1]))
        background = bytes(range(11, 19))
        viewport.restore(0, 0, 1, 2, -1, background)
        viewport.restore(1, 0, 1, 1, 0, background)
        self.assertEqual(viewport.pixels, bytes([11, 0, 2, 3, 15, 5, 6, 7]))
        self.assertEqual(viewport.known, bytes([1] * 8))
        viewport.scroll_to(11)
        self.assertFalse(any(viewport.known))
        with self.assertRaisesRegex(ValueError, "Invalid indexed background restore"):
            viewport.restore(3, 0, 2, 1, -1, background)
