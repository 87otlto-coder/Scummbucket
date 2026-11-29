"""Export reviewed sample ranges from a 16-bit PCM WAV without resampling."""

import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import sys
import wave


def read_pcm(path):
    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getcomptype() != "NONE":
            raise ValueError("Expected signed 16-bit PCM WAV")
        rate, channels, frames = wav.getframerate(), wav.getnchannels(), wav.getnframes()
        pcm = wav.readframes(frames)
    if len(pcm) != frames * channels * 2:
        raise ValueError("Truncated PCM frames")
    return rate, channels, frames, pcm


def samples_from_pcm(pcm):
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    return samples


def taper_tail(pcm, channels, frames):
    """Apply a raised-cosine gain to the last frames, reaching digital zero."""
    if not frames:
        return pcm
    sample_count = frames * channels
    split = len(pcm) - sample_count * 2
    tail = samples_from_pcm(pcm[split:])
    for frame in range(frames):
        gain = 0.5 * (1 + math.cos(math.pi * frame / (frames - 1))) if frames > 1 else 0
        for channel in range(channels):
            i = frame * channels + channel
            tail[i] = round(tail[i] * gain)
    if sys.byteorder != "little":
        tail.byteswap()
    return pcm[:split] + tail.tobytes()


def export(source, output, manifest):
    rate, channels, total_frames, pcm = read_pcm(source)
    if hashlib.sha256(pcm).hexdigest() != manifest["pcm_sha256"]:
        raise ValueError("Source PCM SHA-256 mismatch")
    filenames = set()
    for item in manifest["exports"]:
        filename = item["filename"]
        first, last = item["start_frame"], item["end_frame"]
        tail = item.get("tail_taper_frames", 0)
        if Path(filename).name != filename or not filename.lower().endswith(".wav"):
            raise ValueError(f"Expected a WAV filename without directories: {filename}")
        if filename.casefold() in filenames or not 0 <= first < last <= total_frames:
            raise ValueError(f"Duplicate filename or invalid frame interval: {filename}")
        if not 0 <= tail <= last - first:
            raise ValueError(f"Invalid taper length: {filename}")
        filenames.add(filename.casefold())

    output.mkdir(parents=True, exist_ok=False)
    results = []
    stride = channels * 2
    for item in manifest["exports"]:
        path = output / item["filename"]
        first, last = item["start_frame"], item["end_frame"]
        tail = item.get("tail_taper_frames", 0)
        payload = taper_tail(pcm[first * stride:last * stride], channels, tail)
        with path.open("xb") as destination, wave.open(destination, "wb") as wav:
            wav.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
            wav.writeframes(payload)
        expected = (rate, channels, last - first, payload)
        if read_pcm(path) != expected:
            raise ValueError(f"WAV round trip failed: {path}")
        samples = samples_from_pcm(payload)
        peak = max(map(abs, samples))
        clipped = sum(sample in (-32768, 32767) for sample in samples)
        results.append({
            **item,
            "sample_rate": rate,
            "channels": channels,
            "sample_width_bytes": 2,
            "frames": last - first,
            "duration_seconds": (last - first) / rate,
            "pcm_sha256": hashlib.sha256(payload).hexdigest(),
            "peak": peak,
            "clipped_samples": clipped,
            "first_sample_by_channel": list(samples[:channels]),
            "last_sample_by_channel": list(samples[-channels:]),
        })
    if read_pcm(source)[3] != pcm:
        raise ValueError("Source PCM changed during export")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    print(json.dumps(export(args.source, args.output, manifest), indent=2))


if __name__ == "__main__":
    main()
