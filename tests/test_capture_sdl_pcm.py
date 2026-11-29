import struct
import tempfile
import unittest
from pathlib import Path

from tools.capture_sdl_pcm import capture


class CaptureTests(unittest.TestCase):
    def test_round_trip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "tone.raw"
            raw.write_bytes(struct.pack("<8h", 20, -20, 32767, -32768, 0, 0, 0, 0))
            result = capture(raw, root / "out", 4, 1, 2)
            self.assertEqual(result["duration_seconds"], 2)
            self.assertEqual(result["clipped_sample_fraction"], 0.25)
            self.assertEqual(result["silent_second_offsets"], [1])
            with self.assertRaises(FileExistsError):
                capture(raw, root / "out", 4, 1, 2)

    def test_reject_bad_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "tone.raw"
            for data, message in [
                (b"\x00", "partial"),
                (b"\x00\x00", "Incomplete"),
                (bytes(8), "silent"),
            ]:
                with self.subTest(message=message):
                    raw.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, message):
                        capture(raw, root / "out", 4, 1, 1)
                    self.assertFalse((root / "out").exists())
