#!/usr/bin/env python3
"""Evidence-first segmentation helper for original MI2 DOS Woodtick tour captures.

The nine proposed room-change times are AUDIO-INFERRED CANDIDATES, not verified
iMUSE event timestamps. The source WAV is never changed. The optional split
command requires an explicitly reviewed boundary CSV before exporting segments.

Requires Python >= 3.10 and numpy. No game resources or recordings are bundled.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import wave
from pathlib import Path

try:
    import numpy as np
except ImportError as exc:
    raise SystemExit("numpy is required: python -m pip install numpy") from exc


ROOMS = (
    "Woodtick",
    "Carpenter",
    "Woodtick",
    "Tavern",
    "Woodtick",
    "Wally",
    "Woodtick",
    "Laundromat",
    "Woodtick",
    "Inn",
)
PCM_SHA256_FOR_UPLOADED_TOUR = "9fe1ac7110f67f693781ad13bf0e6349c3f129e4c62271629ab2fd63f28a8984"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def wav_metadata(path: Path) -> dict:
    with wave.open(str(path), "rb") as src:
        if src.getcomptype() != "NONE" or src.getsampwidth() != 2:
            raise ValueError("Only uncompressed signed 16-bit PCM WAV is supported")
        if src.getnchannels() not in (1, 2):
            raise ValueError("Only mono or stereo PCM WAV is supported")
        return {
            "sample_rate": src.getframerate(),
            "channels": src.getnchannels(),
            "sample_width_bytes": src.getsampwidth(),
            "frames": src.getnframes(),
            "duration_seconds": src.getnframes() / src.getframerate(),
        }


def extract_features(path: Path, step_seconds: float = 0.5) -> tuple[np.ndarray, np.ndarray, str, dict]:
    """Read only small windows; report timbral changes without inventing musical labels."""
    meta = wav_metadata(path)
    sample_rate = meta["sample_rate"]
    channels = meta["channels"]
    step_frames = max(1, round(step_seconds * sample_rate))
    # Decimate only for coarse analysis. WAV splitting always uses original PCM.
    stride = max(1, sample_rate // 12000)
    reduced_rate = sample_rate / stride
    nfft = 4096
    freqs = np.fft.rfftfreq(nfft, d=1.0 / reduced_rate)
    valid = (freqs >= 65) & (freqs <= min(5100, reduced_rate * 0.46))
    band_edges = np.geomspace(65, min(5100, reduced_rate * 0.46), num=25)
    band_ids = np.searchsorted(band_edges, freqs, side="right") - 1
    chroma_ids = (np.rint(69 + 12 * np.log2(np.maximum(freqs, 1e-6) / 440)).astype(int) % 12)
    window = np.hanning(nfft)
    features = []
    seconds = []
    digest = hashlib.sha256()

    with wave.open(str(path), "rb") as src:
        consumed = 0
        while consumed < meta["frames"]:
            actual = min(step_frames, meta["frames"] - consumed)
            chunk = src.readframes(actual)
            if len(chunk) != actual * channels * 2:
                raise ValueError("Truncated WAV data")
            digest.update(chunk)
            samples = np.frombuffer(chunk, dtype="<i2")
            if channels == 2:
                mono = samples.reshape(-1, 2).astype(np.float32).mean(axis=1)
            else:
                mono = samples.astype(np.float32)
            x = mono[::stride]
            # This is a coarse timbral fingerprint, NOT a music transcription.
            if len(x) < nfft:
                x = np.pad(x, (0, nfft - len(x)))
            offset = (len(x) - nfft) // 2
            spectrum = np.abs(np.fft.rfft(x[offset:offset + nfft] * window)) ** 2
            logbands = np.zeros(24, dtype=np.float64)
            for k in range(24):
                mask = valid & (band_ids == k)
                logbands[k] = spectrum[mask].sum()
            chroma = np.bincount(chroma_ids[valid], weights=spectrum[valid], minlength=12)[:12]
            # Log compress; normalize magnitude so room changes matter more than volume.
            spectral = np.concatenate((np.log1p(logbands), np.log1p(chroma)))
            norm = np.linalg.norm(spectral)
            if norm:
                spectral /= norm
            rms = float(np.sqrt(np.mean(mono * mono))) / 32768.0
            features.append(np.concatenate((spectral, [math.log1p(50 * rms) / 10])))
            seconds.append((consumed + actual / 2) / sample_rate)
            consumed += actual

    return np.array(seconds), np.asarray(features), digest.hexdigest(), meta


def novelty_scores(features: np.ndarray, context_frames: int = 6) -> np.ndarray:
    """Cosine contrast between adjacent multi-second windows."""
    count = len(features)
    scores = np.zeros(count, dtype=np.float64)
    for idx in range(context_frames, count - context_frames):
        before = features[idx - context_frames:idx].mean(axis=0)
        after = features[idx:idx + context_frames].mean(axis=0)
        denominator = np.linalg.norm(before) * np.linalg.norm(after)
        if denominator:
            scores[idx] = max(0.0, 1.0 - float(before @ after / denominator))
    return scores


def candidate_peaks(times: np.ndarray, scores: np.ndarray, min_seconds: float = 9.0) -> list[int]:
    """List candidate peaks by novelty, not by room identity."""
    margin = max(1, round(3 / float(np.median(np.diff(times)))))
    peaks = []
    for idx in range(margin, len(times) - margin):
        if times[idx] < min_seconds or times[-1] - times[idx] < min_seconds:
            continue
        local = scores[idx - margin:idx + margin + 1]
        if scores[idx] > 0 and scores[idx] >= local.max():
            peaks.append(idx)
    return sorted(peaks, key=lambda i: (-scores[i], times[i]))


def choose_nine(times: np.ndarray, scores: np.ndarray, min_section_seconds: float) -> list[int]:
    """Provisional nine changes. Reject if the signal lacks nine separated peaks."""
    peaks = candidate_peaks(times, scores, min_section_seconds)
    selected = []
    for idx in peaks:
        if all(abs(times[idx] - times[other]) >= min_section_seconds for other in selected):
            selected.append(idx)
            if len(selected) == 9:
                break
    if len(selected) != 9:
        raise ValueError(
            "Could not propose nine separated change points; leave the audio intact "
            "and inspect candidates.csv instead"
        )
    return sorted(selected)


def copy_wav_frames(source: Path, destination: Path, start_frame: int, end_frame: int) -> None:
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite: {destination}")
    with wave.open(str(source), "rb") as src:
        if not (0 <= start_frame < end_frame <= src.getnframes()):
            raise ValueError("Invalid WAV frame boundaries")
        with wave.open(str(destination), "wb") as dst:
            dst.setparams(src.getparams())
            src.setpos(start_frame)
            remaining = end_frame - start_frame
            while remaining:
                block = src.readframes(min(65536, remaining))
                frames_read = len(block) // (src.getnchannels() * src.getsampwidth())
                if frames_read == 0:
                    raise EOFError("Unexpected end of source PCM")
                dst.writeframesraw(block)
                remaining -= frames_read


def write_rows(path: Path, rows: list[dict], columns: list[str]) -> None:
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def validate_expected(path: Path, pcm_sha: str) -> dict | None:
    if path is None:
        return None
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    expected = data.get("pcm_sha256")
    if expected and expected.lower() != pcm_sha.lower():
        raise ValueError(
            "PCM SHA-256 differs from validation.json: "
            f"expected {expected}, observed {pcm_sha}"
        )
    return data


def analyze(args: argparse.Namespace) -> None:
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite existing directory: {args.output}")
    times, features, pcm_sha, meta = extract_features(args.wav)
    evidence = validate_expected(args.validation, pcm_sha)
    if args.expected_pcm_sha and pcm_sha != args.expected_pcm_sha.lower():
        raise ValueError(f"Input PCM hash does not match supplied hash: {pcm_sha}")
    scores = novelty_scores(features, context_frames=args.context)
    peaks = candidate_peaks(times, scores, args.min_section_seconds)
    # Create output only after source validation succeeds.
    args.output.mkdir(parents=True, exist_ok=False)
    preview_dir = args.output / "previews"
    preview_dir.mkdir()

    peak_rows = [
        {"rank": rank, "time_seconds": round(float(times[i]), 3),
         "novelty": round(float(scores[i]), 6), "status": "audio_inferred_candidate"}
        for rank, i in enumerate(peaks[:50], 1)
    ]
    write_rows(args.output / "candidate_peaks.csv", peak_rows,
               ["rank", "time_seconds", "novelty", "status"])

    try:
        selected = choose_nine(times, scores, args.min_section_seconds)
    except ValueError as exc:
        (args.output / "selection_warning.txt").write_text(str(exc), encoding="utf-8")
        selected = []

    boundaries = []
    for number, i in enumerate(selected, 1):
        timestamp = float(times[i])
        label = f"{ROOMS[number-1]}_to_{ROOMS[number]}"
        preview_name = f"{number:02d}_{label}.wav"
        begin = max(0, round((timestamp - args.preview_seconds) * meta["sample_rate"]))
        end = min(meta["frames"], round((timestamp + args.preview_seconds) * meta["sample_rate"]))
        copy_wav_frames(args.wav, preview_dir / preview_name, begin, end)
        boundaries.append({
            "transition_number": number,
            "from": ROOMS[number - 1],
            "to": ROOMS[number],
            "boundary_seconds": round(timestamp, 3),
            "novelty": round(float(scores[i]), 6),
            "status": "PROVISIONAL_AUDIO_INFERENCE_REVIEW_REQUIRED",
            "preview": f"previews/{preview_name}",
        })
    write_rows(
        args.output / "review_boundaries.csv", boundaries,
        ["transition_number", "from", "to", "boundary_seconds",
         "novelty", "status", "preview"]
    )
    report = {
        "schema": "scummbucket.mi2.woodtick.tour_analysis.v1",
        "source_wav": str(args.wav.resolve()),
        "source_wav_sha256": sha256_file(args.wav),
        "pcm_sha256": pcm_sha,
        "known_capture_pcm_sha256_matches": pcm_sha == PCM_SHA256_FOR_UPLOADED_TOUR,
        "metadata": meta,
        "validation_supplied": evidence is not None,
        "source_recording_order": list(ROOMS),
        "proposed_transitions": boundaries,
        "method": {
            "description": "spectral cosine novelty; 3 second comparison windows by default",
            "status": "audio_inferred_unverified",
            "warning": "Novelties may mark chord changes or sound effects rather than room transitions",
        },
        "master_modified": False,
        "exported_sections": False,
    }
    (args.output / "analysis.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "source_seconds": round(meta["duration_seconds"], 3),
        "pcm_sha256": pcm_sha,
        "candidate_peaks": len(peaks),
        "provisional_boundaries": len(boundaries),
        "output": str(args.output),
    }, indent=2))


def split(args: argparse.Namespace) -> None:
    """No guessed splits: require nine reviewed, explicitly approved times."""
    meta = wav_metadata(args.wav)
    with args.boundaries.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 9:
        raise ValueError("Reviewed CSV must contain exactly nine transitions")
    if any(row.get("status") != "REVIEWED" for row in rows):
        raise ValueError("Set status=REVIEWED for every manually confirmed cut")
    cuts = [float(row["boundary_seconds"]) for row in rows]
    if not all(math.isfinite(t) for t in cuts):
        raise ValueError("Boundary times must be finite")
    if not (0 < cuts[0] and cuts[-1] < meta["duration_seconds"]):
        raise ValueError("Boundary out of range")
    if not all(a < b for a, b in zip(cuts, cuts[1:])):
        raise ValueError("Boundary times must be strictly ascending")
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite: {args.output}")
    args.output.mkdir(parents=True, exist_ok=False)
    frames = [0] + [round(t * meta["sample_rate"]) for t in cuts] + [meta["frames"]]
    if any(a >= b for a, b in zip(frames, frames[1:])):
        raise ValueError("Frame-rounded sections must have positive length")
    parts = []
    for i in range(10):
        safe_name = re.sub(r"[^A-Za-z0-9]+", "_", ROOMS[i]).strip("_")
        name = f"{i+1:02d}_{safe_name}.wav"
        path = args.output / name
        copy_wav_frames(args.wav, path, frames[i], frames[i+1])
        parts.append({
            "room": ROOMS[i],
            "file": name,
            "start_seconds": frames[i] / meta["sample_rate"],
            "end_seconds": frames[i+1] / meta["sample_rate"],
            "sha256": sha256_file(path),
        })
    report = {
        "schema": "scummbucket.mi2.woodtick.reviewed_sections.v1",
        "source_file_sha256": sha256_file(args.wav),
        "recording_order": list(ROOMS),
        "cuts": cuts,
        "review_status": "user_reviewed_not_runtime_trace_verified",
        "format": meta,
        "sections": parts,
        "source_preserved": True,
        "effects_removed": False,
        "synthetic_crossfades": False,
    }
    (args.output / "segments_manifest.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Exported {len(parts)} byte-preserving WAV sections to {args.output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    analyze_p = sub.add_parser("analyze", help="Produce tentative transition candidates + previews")
    analyze_p.add_argument("wav", type=Path)
    analyze_p.add_argument("--output", type=Path, required=True)
    analyze_p.add_argument("--validation", type=Path, help="Previously captured PCM validation JSON")
    analyze_p.add_argument("--expected-pcm-sha", type=str)
    analyze_p.add_argument("--context", type=int, default=6, help="half-second frames per context")
    analyze_p.add_argument("--preview-seconds", type=float, default=6.0)
    analyze_p.add_argument("--min-section-seconds", type=float, default=12.0)
    split_p = sub.add_parser("split", help="Export ten exact sections from REVIEWED cuts only")
    split_p.add_argument("wav", type=Path)
    split_p.add_argument("--boundaries", type=Path, required=True)
    split_p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "analyze":
        if args.context <= 0 or args.min_section_seconds <= 0 or args.preview_seconds <= 0:
            parser.error("analysis window and duration arguments must be positive")
        analyze(args)
    else:
        split(args)


if __name__ == "__main__":
    main()
