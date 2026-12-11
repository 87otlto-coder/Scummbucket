from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scummbucket.indexed_viewport import IndexedViewport
from scummbucket.viewport_trace import verify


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

    def test_text_composite_is_scored_separately_from_engine_replay(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            indices = bytes(320 * 144)
            backend = bytearray(320 * 200)
            text = bytearray([253]) * len(backend)
            backend[323] = text[323] = 10
            header = (b"R23E1 1 0 0 0 0 1 0 0 0\nscene 7 1\ncamera 160 100 0\n"
                      b"restore 0 0 0 8 144 -1\ntext_plane 320 200 253\nDATA\n")
            (root / "engine-001.bin").write_bytes(
                header + bytes(3072) + indices * 2 + bytes(len(indices) // 8) + backend + text)
            with (patch("scummbucket.viewport_trace.read_archive", return_value=({}, b"")),
                  patch("scummbucket.viewport_trace.linked_costumes", return_value={})):
                report = verify(root, root, 7)
            self.assertEqual(report["summary"]["mismatched_pixels"], 0)
            self.assertEqual(report["summary"]["backend_mismatched_pixels"], 1)
            self.assertEqual(report["summary"]["text_composite_exact_frames"], 1)
            self.assertEqual(report["summary"]["text_composite_mismatched_pixels"], 0)
