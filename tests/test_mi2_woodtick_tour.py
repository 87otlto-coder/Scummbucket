"""Synthetic tests for the MI2 DOS Woodtick tour analyzer; no copyrighted fixtures."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import math
import tempfile
import unittest
import wave
from pathlib import Path

try:
    import numpy as np
except ImportError:
    np = None

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "mi2_woodtick_tour.py"
if np is not None:
    spec = importlib.util.spec_from_file_location("mi2_woodtick_tour", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)


@unittest.skipIf(np is None, "numpy is not installed")
class WoodtickTourTests(unittest.TestCase):
    def make_fixture(self, path: Path) -> None:
        sample_rate = 12000
        # 10 distinct timbral periods, 12 s each, with recurring Woodtick at
        # even indices. No game resources are used in the test.
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            for index in range(10):
                base = 440.0 if index % 2 == 0 else 250.0 + 60.0 * index
                t = np.arange(12 * sample_rate) / sample_rate
                signal = (
                    9200 * np.sin(2 * np.pi * base * t)
                    + 3400 * np.sin(2 * np.pi * 1.5 * base * t)
                )
                wav.writeframes(np.round(signal).astype("<i2").tobytes())

    def test_evidence_and_provisional_novelty(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "synthetic.wav"
            self.make_fixture(wav)
            times, vectors, checksum, meta = module.extract_features(wav)
            self.assertEqual(meta["duration_seconds"], 120)
            self.assertEqual(meta["sample_rate"], 12000)
            with wave.open(str(wav), "rb") as reader:
                self.assertEqual(
                    checksum,
                    hashlib.sha256(reader.readframes(reader.getnframes())).hexdigest()
                )
            score = module.novelty_scores(vectors)
            picks = module.choose_nine(times, score, 6)
            predicted = times[picks]
            self.assertEqual(len(picks), 9)
            # Algorithm output is only a candidate, so tolerate neighboring
            # score maxima even in this synthetic, clear-cut test.
            for actual in range(12, 120, 12):
                self.assertTrue(
                    any(abs(float(t) - actual) <= 3.5 for t in predicted),
                    f"No candidate near synthetic transition {actual}: {predicted}"
                )

    def test_split_preserves_every_pcm_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            wav = home / "synthetic.wav"
            self.make_fixture(wav)
            boundaries = home / "reviewed.csv"
            with boundaries.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=("boundary_seconds", "status"))
                writer.writeheader()
                for i in range(1, 10):
                    writer.writerow({"boundary_seconds": 12 * i, "status": "REVIEWED"})
            arguments = type("Args", (), {
                "wav": wav, "boundaries": boundaries, "output": home / "parts"
            })()
            module.split(arguments)
            with wave.open(str(wav), "rb") as source:
                expected = hashlib.sha256(source.readframes(source.getnframes())).hexdigest()
            digest = hashlib.sha256()
            for part in sorted((home / "parts").glob("*.wav")):
                with wave.open(str(part), "rb") as source:
                    digest.update(source.readframes(source.getnframes()))
            self.assertEqual(digest.hexdigest(), expected)
            self.assertEqual(len(list((home / "parts").glob("*.wav"))), 10)


if __name__ == "__main__":
    unittest.main()
