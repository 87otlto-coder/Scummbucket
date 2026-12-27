"""Resume native MI2 audio captures from an established capture checklist."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4
import wave

from .asset_catalogue import validate_catalogue
from .asset_media import digest_file, media_rows
from .audio_media import capture_kind, export_audio_manifest, json_payload, same_archives, verified_capture
from .mi2_audio_render import DRIVERS, RATE, render

CAPTURE_ERRORS = (EOFError, KeyError, OSError, TypeError, ValueError, wave.Error)


def replace_json(path, payload):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        staged = Path(stream.name)
        try:
            stream.write(json_payload(payload))
            stream.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def published_media(output, sources):
    """Rows an earlier run published in ``output`` for the same original files, by (key, role)."""
    try:
        document = json.loads((output / "media.json").read_bytes())
        if not same_archives(document["sources"], sources):
            return {}
        return {(row["key"], row["role"]): row for row in document["media"] if (output / row["path"]).is_file()}
    except (KeyError, OSError, TypeError, ValueError):
        return {}


def parse_sounds(text):
    """Sound IDs from a list such as ``100-118,150-168,5``."""
    found = set()
    for part in text.split(","):
        low, dash, high = part.strip().partition("-")
        if not low.isdecimal() or (dash and not high.isdecimal()):
            raise ValueError(f"Not a sound ID or range: {part!r}")
        low, high = int(low), int(high or low)
        if not 1 <= low <= high <= 255:
            raise ValueError(f"Sound IDs run 1-255 in ascending ranges: {part!r}")
        found.update(range(low, high + 1))
    return found


def music_seconds(labels, *, tail=3):
    """Per-sound capture seconds from a music-labels index: one full pass plus a tail.

    The durations are the MIDI renditions' computed lengths (MI1 AdLib and MT-32 agree within
    a few percent, and the longest rendition of a sound is used). A looping piece is captured
    for one pass; the result is capped at the renderer's 600 s limit.
    """
    seconds = {}
    for number, entry in labels["sounds"].items():
        lengths = [row["duration_seconds"] for row in entry.get("midi", ()) if row.get("duration_seconds")]
        if lengths:
            seconds[int(number)] = min(600, int(max(lengths)) + 1 + tail)
    return seconds


def run(game, renderer, catalogue, checklist, output, *, existing=(), runtime_bin=None,
        rom_dir=None, default_seconds=None, limit=None, workers=1, source_archive=None,
        sounds=None, seconds_by_sound=None, progress=None, cancelled=None):
    """Render the checklist's pending renditions into ``output`` (resumable).

    ``progress(done, total, result)`` is called after each finished rendition; when
    ``cancelled()`` returns true, renditions not yet started are cancelled. A checklist row with
    ``"recovery": true`` is rendered with the MI1 bounded-prefix recovery the catalogue records.
    Renditions that an earlier run published and this one does not cover stay in ``media.json``.
    """
    validate_catalogue(catalogue)
    if checklist["schema"] != "scummbucket-audio-capture-checklist/1" or checklist["sources"] != catalogue["sources"]:
        raise ValueError("Capture checklist and catalogue provenance differ")
    jobs = {}
    for row in checklist["pending"]:
        sound, hardware, tag = row["sound"], row["hardware"], row["tag"]
        key = (sound, hardware)
        if (key in jobs or hardware not in DRIVERS or DRIVERS[hardware][1] != tag
                or type(sound) is not int or not 1 <= sound <= 255):
            raise ValueError(f"Invalid or duplicate checklist rendition: {key}")
        if sounds is None or sound in sounds:
            jobs[key] = row
    output.mkdir(parents=True, exist_ok=True)
    captures = output / "captures"
    captures.mkdir(exist_ok=True)
    report = {"sources": catalogue["sources"], "renditions": [], "rejected_captures": []}
    verified = {}
    candidates = sorted(set(captures.glob("*/manifest.json")) |
                        {path for folder in existing for path in folder.rglob("manifest.json")})
    for path in candidates:
        try:
            manifest = json.loads(path.read_bytes())
            if manifest.get("mode") != "sound" or "rendition_tag" not in manifest:
                continue
            evidence, wav, _ = verified_capture(path.parent, catalogue["sources"])
            if wav is not None:
                key = evidence["sound"], evidence["hardware"]
                verified.setdefault(key, []).append((path.parent, evidence))
        except CAPTURE_ERRORS as exc:
            report["rejected_captures"].append({"capture": str(path.parent), "reason": str(exc)})

    covered = {(f"sound:{sound}", hardware) for sound, hardware in jobs}
    media = {(key, role): row for (key, role), row in published_media(output, catalogue["sources"]).items()
             if (key, role.removeprefix("audio_").removeprefix("evidence_").partition("_")[0]) not in covered}
    attempts = 0
    finished = 0

    def checkpoint():
        replace_json(output / "media.json", {"schema": "scummbucket-media-input/1",
                                             "sources": catalogue["sources"], "media": [media[key] for key in sorted(media)]})
        replace_json(output / "report.json", report)

    def process(key, seconds, directory, evidence, original):
        result = dict(original)
        sound, hardware = key
        try:
            if evidence is None:
                result["capture"] = str(directory)
                render(game, renderer, directory, sound=sound, hardware=hardware, seconds=seconds,
                       runtime_bin=runtime_bin, rom_dir=rom_dir, keep_raw=False, source_archive=source_archive,
                       allow_bounded_prefix=bool(jobs[key].get("recovery")))
                evidence, _, _ = verified_capture(directory, catalogue["sources"])
                status = "rendered"
            else:
                status = "verified_existing"
            token = sha256(json_payload(evidence)).hexdigest()[:16]
            destination = output / "links" / f"{sound:03}-{hardware}" / token
            export_audio_manifest(catalogue, [directory], destination)
            manifest = json.loads((destination / "media.json").read_bytes())
            links = {}
            for link in media_rows(manifest, catalogue):
                source = destination / link["path"]
                if digest_file(source) != link["sha256"]:
                    raise ValueError("Published audio media checksum differs")
                links[link["key"], link["role"]] = dict(link, path=source.relative_to(output).as_posix())
            result.update(capture=str(directory), kind=capture_kind(evidence), status=status)
            return original, result, links
        except CAPTURE_ERRORS as exc:
            result.update(status="failed", reason=str(exc))
            return original, result, {}

    try:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            for budget_phase in (True, False):
                if cancelled is not None and cancelled():
                    break
                futures = []
                for key, row in jobs.items():
                    budget = row.get("capture_budget")
                    if bool(budget) != budget_phase:
                        continue
                    sound, hardware = key
                    seconds = budget["seconds"] if budget else (
                        (seconds_by_sound or {}).get(sound) or default_seconds)
                    result = {
                        "sound": sound, "hardware": hardware, "capture_budget": budget, "status": "pending",
                        "context_capture_needed": row.get("control_flow_capture", {}).get(
                            "context_capture_needed", False),
                    }
                    report["renditions"].append(result)
                    suitable = next(((path, evidence) for path, evidence in verified.get(key, ())
                                     if evidence.get("capture_context") != "saved"
                                     and (capture_kind(evidence) in {"complete_track", "loop"}
                                          or (not budget and not seconds)
                                          or (not budget and evidence["capture_frames"] >= seconds * RATE))), None)
                    if suitable:
                        directory, evidence = suitable
                    elif seconds is None or (limit is not None and attempts >= limit):
                        continue
                    else:
                        attempts += 1
                        directory = captures / f"{sound:03}-{hardware}-{uuid4().hex[:12]}"
                        evidence = None
                    futures.append(executor.submit(process, key, seconds, directory, evidence, result))
                try:
                    for future in as_completed(futures):
                        if future.cancelled():
                            continue
                        original, result, links = future.result()
                        original.update(result)
                        media.update(links)
                        checkpoint()
                        finished += 1
                        if progress is not None:
                            progress(finished, len(jobs), original)
                        if cancelled is not None and cancelled():
                            for other in futures:
                                other.cancel()
                except KeyboardInterrupt:
                    for future in futures:
                        future.cancel()
                    raise
    finally:
        checkpoint()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("game", "renderer", "catalogue", "checklist", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--existing", type=Path, action="append", default=[])
    parser.add_argument("--runtime-bin", type=Path)
    parser.add_argument("--rom-dir", type=Path)
    parser.add_argument("--source-archive", type=Path, help="Original MI1 ZIP for capture provenance")
    parser.add_argument("--default-seconds", type=int, choices=range(1, 601), metavar="1..600")
    parser.add_argument("--limit", type=int, help="Maximum new captures this invocation")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=1, metavar="1..8")
    parser.add_argument("--sounds", help="Only these sound IDs, e.g. 100-118,150-168 (MI1 music)")
    parser.add_argument("--music-labels", type=Path,
                        help="music-labels.json: capture each sound for one full pass plus a 3 s tail")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be nonnegative")
    try:
        sounds = parse_sounds(args.sounds) if args.sounds else None
        seconds = music_seconds(json.loads(args.music_labels.read_bytes())) if args.music_labels else None
        report = run(args.game, args.renderer, json.loads(args.catalogue.read_bytes()),
                     json.loads(args.checklist.read_bytes()), args.output.resolve(), existing=args.existing,
                     runtime_bin=args.runtime_bin, rom_dir=args.rom_dir,
                     default_seconds=args.default_seconds, limit=args.limit, workers=args.workers,
                     source_archive=args.source_archive, sounds=sounds, seconds_by_sound=seconds)
    except CAPTURE_ERRORS as exc:
        parser.exit(2, f"Audio batch failed: {exc}\n")
    print(json.dumps(Counter(row["status"] for row in report["renditions"]), indent=2))
    return 2 if any(row["status"] == "failed" for row in report["renditions"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
