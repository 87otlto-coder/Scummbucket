"""Wrap signed 16-bit little-endian SDL mixer PCM and report signal quality."""

import argparse
from array import array
import hashlib
import json
from pathlib import Path
import sys
import wave


def capture(raw, output, rate, channels, seconds):
    pcm = raw.read_bytes()
    frame_bytes = 2 * channels
    if len(pcm) % frame_bytes:
        raise ValueError("PCM ends with a partial audio frame")
    frames = len(pcm) // frame_bytes
    if frames < rate * seconds:
        raise ValueError(f"Incomplete capture: {frames / rate:.3f} seconds")
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    peak = max(abs(sample) for sample in samples)
    if not peak:
        raise ValueError("Capture is silent")
    clipped = sum(sample in (-32768, 32767) for sample in samples)
    silent_seconds = [
        start // (rate * channels)
        for start in range(0, len(samples), rate * channels)
        if not any(samples[start:start + rate * channels])
    ]
    report = {
        "source": str(raw.resolve()),
        "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
        "sample_rate": rate,
        "channels": channels,
        "sample_width_bytes": 2,
        "frames": frames,
        "duration_seconds": frames / rate,
        "peak": peak,
        "clipped_sample_fraction": clipped / len(samples),
        "silent_second_offsets": silent_seconds,
    }
    output.mkdir(parents=True, exist_ok=False)
    with wave.open(str(output / "capture.wav"), "wb") as wav:
        wav.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)
    with wave.open(str(output / "capture.wav"), "rb") as wav:
        if wav.readframes(wav.getnframes()) != pcm:
            raise ValueError("WAV round-trip verification failed")
    (output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rate", type=int, required=True)
    parser.add_argument("--channels", type=int, choices=(1, 2), required=True)
    parser.add_argument("--minimum-seconds", type=float, required=True)
    args = parser.parse_args()
    if args.rate <= 0 or not 0 < args.minimum_seconds < float("inf"):
        parser.error("Rate and minimum duration must be positive and finite")
    try:
        print(json.dumps(capture(args.raw, args.output, args.rate, args.channels, args.minimum_seconds)))
    except (OSError, ValueError, wave.Error) as error:
        parser.exit(1, f"Capture validation failed: {error}\n")
