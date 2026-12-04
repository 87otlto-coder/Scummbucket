"""Audit native sample lengths and static MIDI/iMUSE playback boundaries."""

import argparse
from collections import Counter
import json
from pathlib import Path
import struct

from .extraction import _write_new_verified
from .music import parse_rendition, parse_sbl, sound_rendition_chunks
from .scene_compile import read_archive


def midi_boundaries(metadata, events):
    ends = [{"track": e["track"], "tick": e["tick"], "linear_microseconds": e["linear_microseconds"]}
            for e in events if e["type"] == "end_of_track"]
    controls = [
        {"track": e["track"], "tick": e["tick"], "source_offset": e["offset"], **e["imuse"]}
        for e in events if e.get("imuse", {}).get("type") in ("loop", "end_loop", "jump_hook", "marker", "unknown")
    ]
    categories = {event["type"] for event in controls}
    if categories & {"loop", "end_loop", "jump_hook"}:
        status = "authored_control_flow"
    elif categories & {"marker", "unknown"}:
        status = "runtime_dependency_possible"
    elif metadata["format"] == 2 and len(ends) > 1:
        status = "independent_track_endpoints"
    else:
        status = "linear_end_candidate"
    return {"boundary_status": status, "track_endpoints": ends, "control_events": controls,
            "runtime_end_verified": False}


def audit_boundaries(path):
    archive, data = read_archive(path)
    sounds = []
    for entry in archive["directory_links"]["entries"]:
        if entry["directory"] != "DSOU" or entry["status"] != "linked":
            continue
        start = entry["source_offset"]
        end = start + entry["byte_length"]
        sound = {"id": entry["id"], "source_offset": start, "renditions": []}
        sounds.append(sound)
        try:
            _, renditions = sound_rendition_chunks(data, start, end)
        except ValueError as exc:
            sound.update(boundary_status="invalid_container", reason=str(exc))
            continue
        for tag, first, last in renditions:
            row = {"tag": tag.decode("ascii", errors="replace"), "source_offset": first,
                   "source_length": last - first}
            sound["renditions"].append(row)
            try:
                if tag == b"SBL ":
                    metadata, _ = parse_sbl(data, first, last)
                    row.update(boundary_status="sample_count_exact", sample_count=metadata["sample_count"],
                               sample_rate=metadata["sample_rate"], runtime_end_verified=False)
                else:
                    metadata, _, events = parse_rendition(data, first, last)
                    if metadata["status"] == "midi_parsed":
                        row.update(midi_boundaries(metadata, events))
                    else:
                        row["boundary_status"] = metadata["status"]
            except (ValueError, struct.error) as exc:
                row.update(boundary_status="invalid_or_unsupported", reason=str(exc))
    summary = Counter(row["boundary_status"] for sound in sounds for row in sound["renditions"])
    return {"schema": "mi2-audio-boundaries/1", "sources": archive["sources"], "sounds": sounds,
            "summary": dict(summary)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Report exists; refusing overwrite")
    report = audit_boundaries(args.archive)
    _write_new_verified(args.output, (json.dumps(report, indent=2) + "\n").encode())
    print(json.dumps(report["summary"], indent=2))
    failures = {"invalid_container", "invalid_or_unsupported"}
    return 2 if any(row.get("boundary_status") in failures for row in report["sounds"]) or any(
        status in failures for status in report["summary"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
