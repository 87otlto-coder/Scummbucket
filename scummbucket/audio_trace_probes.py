"""Run and resume trace-only jobs from an audio capture checklist."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .audio_boundaries import audit_boundaries
from .audio_media import verified_capture
from .mi2_audio_render import DRIVERS, RATE, render


def run_probes(game, renderer, output, queue, *, runtime_bin=None, rom_dir=None, checklist_sources=None):
    game, renderer, output = Path(game).resolve(), Path(renderer).resolve(), Path(output).resolve()
    sources = audit_boundaries(game)["sources"]
    if checklist_sources is not None and checklist_sources != sources:
        raise ValueError("Checklist and probe archive provenance differ")
    renderer_hash = sha256(renderer.read_bytes()).hexdigest()
    results = []
    for job in queue:
        driver, sound, seconds = job["hardware"], job["sound"], job["seconds"]
        if (driver not in DRIVERS or type(sound) is not int or not 1 <= sound <= 255
                or type(seconds) is not int or not 1 <= seconds <= 600):
            raise ValueError("Invalid trace probe job")
        directory = output / f"{driver}-{sound:03d}-{seconds}s"
        directory.mkdir(parents=True, exist_ok=True)

        def verify(path):
            evidence, wav, _ = verified_capture(path, sources)
            if (wav is not None or evidence["hardware"] != driver or evidence["sound"] != sound
                    or evidence["capture_frames"] != seconds * RATE or evidence["renderer_sha256"] != renderer_hash):
                raise ValueError("Capture does not match the planned trace probe")
            return evidence

        attempts = sorted(directory.glob("attempt-*"))
        row = {"hardware": driver, "sound": sound, "seconds": seconds}
        for attempt in reversed(attempts):
            try:
                evidence = verify(attempt)
            except (KeyError, OSError, TypeError, ValueError):
                continue
            break
        else:
            next_attempt = max((int(path.name.removeprefix("attempt-")) for path in attempts
                                if path.name.removeprefix("attempt-").isdecimal()), default=0) + 1
            attempt = directory / f"attempt-{next_attempt:04d}"
            try:
                render(game, renderer, attempt, seconds=seconds, sound=sound, hardware=driver,
                       runtime_bin=runtime_bin, rom_dir=rom_dir, trace_only=True)
                evidence = verify(attempt)
            except (KeyError, OSError, TypeError, ValueError) as exc:
                results.append(dict(row, status="failed", reason=str(exc), directory=str(attempt)))
                continue
        stop = evidence["observed_stop"]
        status = "natural_end" if evidence["natural_end_verified"] else (
            "other_stop" if stop else "budget_without_stop")
        results.append(dict(row, status=status, directory=str(attempt), observed_stop=stop,
                            trailing_zero_pcm_frames=evidence["trailing_zero_pcm_frames"]))
    return {"schema": "scummbucket-audio-trace-probes/1", "counts": dict(Counter(r["status"] for r in results)),
            "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("renderer", type=Path)
    parser.add_argument("checklist", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--runtime-bin", type=Path)
    parser.add_argument("--rom-dir", type=Path)
    args = parser.parse_args()
    try:
        checklist = json.loads(args.checklist.read_bytes())
        if checklist["schema"] != "scummbucket-audio-capture-checklist/1":
            raise ValueError("Expected an audio capture checklist")
        results = run_probes(args.game, args.renderer, args.output_dir, checklist["trace_queue"],
                             runtime_bin=args.runtime_bin, rom_dir=args.rom_dir,
                             checklist_sources=checklist.get("sources"))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"Trace probe run failed: {exc}\n")
    print(json.dumps(results, indent=2))
    return 2 if results["counts"].get("failed") else 0


if __name__ == "__main__":
    raise SystemExit(main())
