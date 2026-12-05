"""Exhaustive, metadata-only MI1 costume selection review inventory.

This records cold-start decoder evidence, not original gameplay timing or
semantic classifications. It never writes game media or alters an archive.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import lcm
from pathlib import Path

from .archive_v4 import V4Archive
from .classic_costume import ClassicCostume
from .costume_batch import preview_canvas
from .costume_playback import CostumePlayback, DIRECTION_SLOTS, _limb_records


def selection_record(costume, slot):
    animation, facing = divmod(slot, 4)
    facing = tuple(DIRECTION_SLOTS)[facing]
    row = dict(slot=slot, animation=animation, facing=facing, initialization=[],
               initialization_provenance="empty_limb_state",
               timing_provenance="encoded_cursor_ticks",
               original_tick_ms=None, review_status="not_reviewed")
    try:
        entry = costume.table_start + 34 + 2 * slot
        if entry + 2 > len(costume.data):
            raise ValueError("Truncated COST animation table")
        if costume.data[entry:entry + 2] == b"\0\0":
            return dict(row, status="empty", legacy_batch_status="empty")
        records = list(_limb_records(costume, animation, facing))
        row["limb_mask"] = sum(0x8000 >> limb for limb, _, _ in records)
        row["control_limbs"] = [
            limb for limb, start, _ in records
            if start != 65535 and costume.commands + start < len(costume.data)
            and costume.data[costume.commands + start] in (0x79, 0x7a)
        ]
        player = CostumePlayback(costume)
        player.select(animation, facing)
        tracks = [player.cursor_track(limb) for limb in range(16)]
        row["intro_ticks"] = max(repeat for _, _, repeat in tracks)
        row["period_ticks"] = lcm(*(len(draw) - repeat for _, draw, repeat in tracks))
        row["cursor_span_ticks"] = row["intro_ticks"] + row["period_ticks"]
        row["limb_cursor_counts"] = [len(raw) for raw, _, _ in tracks]
        try:
            size, _ = preview_canvas(costume, facing, tracks)
        except ValueError as exc:
            if str(exc) != "Selection has no drawable cels; supply initialization if it inherits limbs":
                raise
            return dict(row, status="no_drawable_standalone", legacy_batch_status="failed",
                        reason=str(exc), initialization_review="unresolved")
        return dict(row, status="drawable_standalone", legacy_batch_status="playable",
                    preview_bounds=list(size), initialization_review="not_exhaustively_traced")
    except ValueError as exc:
        return dict(row, status="decode_failed", legacy_batch_status="failed", reason=str(exc))


def build_review_manifest(archive):
    costumes, selections = [], []
    for entry in sorted((e for e in archive.entries if e["kind"] == "costume"),
                        key=lambda e: e["id"]):
        record = {k: v for k, v in entry.items() if k != "kind"}
        costumes.append(record)
        if entry["status"] != "located":
            continue
        try:
            start = entry["offset"]
            raw = archive.data[entry["source"]][start:start + entry["size"]]
            if len(raw) != entry["size"] or sha256(raw).hexdigest() != entry["sha256"]:
                raise ValueError("Costume resource size or hash mismatch")
            costume = ClassicCostume(raw)
        except (KeyError, ValueError) as exc:
            record.update(status="decode_failed", reason=str(exc))
            continue
        record.update(status="opened", declared_slots=costume.max_animation_slot + 1,
                      colors=costume.colors, force_right=costume.force_right)
        for slot in range(costume.max_animation_slot + 1):
            selections.append(dict(costume=entry["id"], **selection_record(costume, slot)))
    counts = dict(Counter(row["status"] for row in selections))
    return dict(schema="scummbucket-mi1-costume-review/1", game=archive.game,
                edition=archive.edition, sources=archive.sources,
                method="native cold-start cursor and cel-bound audit, no media export",
                limitations=["No runtime selection or original wall-clock timing verified.",
                             "Cursor spans are not counts of unique rendered frames.",
                             "Only empty-limb initialization tested; script-selected variants unresolved.",
                             "Unavailable directory resources have unknown selection counts."],
                costume_counts=dict(Counter(row["status"] for row in costumes)),
                selection_counts=counts,
                legacy_batch_counts=dict(Counter(row["legacy_batch_status"] for row in selections)),
                costumes=costumes, selections=selections)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        archive = V4Archive.open(args.archive)
        if archive is None:
            raise ValueError("Expected supported MI1 DOS VGA floppy archive")
        result = build_review_manifest(archive)
        payload = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8")
        # Exclusive creation: never overwrite a prior report or original input.
        with args.output.open("xb") as stream:
            stream.write(payload)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Costume review audit failed: {exc}\n")
    print(json.dumps({k: result[k] for k in
                      ("costume_counts", "selection_counts", "legacy_batch_counts")}))
    print("Manifest SHA-256:", sha256(payload).hexdigest())
    incomplete = any(result["costume_counts"].get(s, 0) for s in ("unresolved", "decode_failed"))
    incomplete |= bool(result["selection_counts"].get("decode_failed"))
    return 2 if incomplete else 0


if __name__ == "__main__":
    raise SystemExit(main())
