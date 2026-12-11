import math
import struct
import tempfile
import json
import unittest
import wave
from pathlib import Path

from scummbucket import mi1_music_loops, native_audio
from scummbucket.asset_catalogue import SCHEMA
from scummbucket.asset_library import AssetId, AssetLibrary

RATE = 8000


def tone(path, seconds, period_seconds, channels=2):
    """A pure tone whose waveform repeats exactly every ``period_seconds``."""
    frames = bytearray()
    for index in range(round(seconds * RATE)):
        value = round(12000 * math.sin(2 * math.pi * index / (period_seconds * RATE)))
        frames += struct.pack("<" + "h" * channels, *([value] * channels))
    with wave.open(str(path), "wb") as target:
        target.setnchannels(channels)
        target.setsampwidth(2)
        target.setframerate(RATE)
        target.writeframes(bytes(frames))


def read(path):
    with wave.open(str(path), "rb") as source:
        raw = source.readframes(source.getnframes())
        return struct.unpack("<" + "h" * (len(raw) // 2), raw), source.getnchannels()


class LoopTableTests(unittest.TestCase):
    def test_every_looping_piece_is_listed_once_per_hardware(self):
        adlib = sorted(sound for sound, row in mi1_music_loops.LOOPS.items() if "adlib" in row)
        mt32 = sorted(sound for sound, row in mi1_music_loops.LOOPS.items() if "mt32" in row)
        self.assertEqual(len(adlib), 12)
        self.assertEqual(len(mt32), 12)
        for row in mi1_music_loops.LOOPS.values():
            for start, end, digest in row.values():
                self.assertLess(start, end)
                self.assertEqual(len(digest), 64)

    def test_scumm_bar_loops_back_to_the_start(self):
        start, end, digest = mi1_music_loops.LOOPS[151]["mt32"]
        self.assertEqual(start, 0.0)
        self.assertAlmostEqual(end, 22.446, places=3)
        self.assertEqual(mi1_music_loops.loop_for(151, "mt32", digest), (start, end))

    def test_a_different_rendition_does_not_match(self):
        self.assertIsNone(mi1_music_loops.loop_for(151, "mt32", "0" * 64))
        self.assertIsNone(mi1_music_loops.loop_for(151, "adlib", "0" * 64))

    def test_play_once_pieces_are_not_listed(self):
        for sound in (102, 110, 117, 152, 160, 167, 104, 154):
            self.assertNotIn(sound, mi1_music_loops.LOOPS)

    def test_loop_points_come_from_the_catalogue_record(self):
        digest = mi1_music_loops.LOOPS[101]["adlib"][2]
        metadata = {"id": 101, "renditions": [{"hardware": "adlib", "sha256": digest}]}
        self.assertEqual(native_audio.loop_points("monkey", metadata, "audio_adlib_ab12"),
                         mi1_music_loops.LOOPS[101]["adlib"][:2])
        self.assertIsNone(native_audio.loop_points("monkey2", metadata, "audio_adlib_ab12"))
        self.assertIsNone(native_audio.loop_points("monkey", metadata, "music_midi_x"))
        self.assertIsNone(native_audio.loop_points(
            "monkey", {"id": 101, "renditions": [{"hardware": "adlib", "sha256": "f" * 64}]}, "audio_adlib_ab12"))


class LibraryLookupTests(unittest.TestCase):
    def test_loop_points_through_a_real_library(self):
        digest = mi1_music_loops.LOOPS[151]["mt32"][2]
        with tempfile.TemporaryDirectory() as folder:
            catalogue = Path(folder, "catalogue.json")
            catalogue.write_text(json.dumps({
                "schema": SCHEMA, "game": "monkey", "edition": "dos-vga-floppy",
                "sources": [{"label": "monkey/000.LFL", "size": 1, "sha256": "a" * 64, "xor_key": "0x00"}],
                "assets": [{"kind": "sound", "key": "sound:151", "references": [],
                            "metadata": {"id": 151, "renditions": [{"hardware": "mt32", "sha256": digest}]}},
                           {"kind": "sound", "key": "sound:152", "references": [], "metadata": {"id": 152}},
                           {"kind": "room", "key": "room:7", "references": [], "metadata": {"id": 7}}]}), encoding="utf-8")
            library = AssetLibrary()
            library.register(catalogue, edition="dos-vga-floppy")
            asset = AssetId("monkey", "dos-vga-floppy", "sound:151")
            self.assertEqual(native_audio.library_loop_points(library, asset, "audio_mt32_0123"),
                             mi1_music_loops.LOOPS[151]["mt32"][:2])
            self.assertIsNone(native_audio.library_loop_points(library, asset, "audio_adlib_0123"))
            self.assertIsNone(native_audio.library_loop_points(
                library, AssetId("monkey", "dos-vga-floppy", "sound:152"), "audio_mt32_0123"))
            self.assertIsNone(native_audio.library_loop_points(
                library, AssetId("monkey", "dos-vga-floppy", "room:7"), "audio_mt32_0123"))
            self.assertIsNone(native_audio.library_loop_points(
                library, AssetId("monkey", "dos-vga-floppy", "sound:999"), "audio_mt32_0123"))


class LoopWavTests(unittest.TestCase):
    def test_loop_has_the_loop_length_and_a_continuous_seam(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder, "in.wav"), Path(folder, "out.wav")
            tone(source, 3.0, 0.5)
            length = native_audio.loop_wav(source, 0.0, 2.0, target, fade_ms=40)
            self.assertAlmostEqual(length, 2.0)
            samples, channels = read(target)
            self.assertEqual(channels, 2)
            self.assertEqual(len(samples) // 2, 2 * RATE)
            # A repeating tone: the last sample and the first must be neighbours on the same wave.
            step = 2 * math.pi / (0.5 * RATE) * 12000
            self.assertLess(abs(samples[-2] - samples[0]), step * 1.5)

    def test_start_after_zero_and_range_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "in.wav")
            tone(source, 3.0, 0.5)
            self.assertAlmostEqual(native_audio.loop_wav(source, 0.25, 2.25, Path(folder, "a.wav")), 2.0)
            with self.assertRaises(ValueError):
                native_audio.loop_wav(source, 0.0, 2.99, Path(folder, "b.wav"))
            with self.assertRaises(ValueError):
                native_audio.loop_wav(source, 1.0, 1.0, Path(folder, "c.wav"))

    def test_cached_loop_is_built_once(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "in.wav")
            tone(source, 3.0, 0.5)
            first = native_audio.cached_loop(source, (0.0, 2.0), Path(folder, "cache"))
            stamp = first.stat().st_mtime_ns
            second = native_audio.cached_loop(source, (0.0, 2.0), Path(folder, "cache"))
            self.assertEqual(first, second)
            self.assertEqual(second.stat().st_mtime_ns, stamp)


if __name__ == "__main__":
    unittest.main()
