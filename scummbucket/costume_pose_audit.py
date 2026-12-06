"""Bounded anchored-pose audit using the existing classic COST playback engine.

Archive cursor recurrence is not a claim about original script selection, game
timing or runtime palette. A signature retains placement and transparency.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
from struct import pack
from types import SimpleNamespace

from .archive_v4 import V4Archive
from .inspector import inspect_archive
from .classic_costume import ClassicCostume, compose
from .costume_batch import preview_canvas
from .costume_playback import CostumePlayback, DIRECTION_SLOTS, sample_cursor

NO_DRAWABLE = "Selection has no drawable cels; supply initialization if it inherits limbs"
DEFAULT_TICK_CAP = 100_000


def anchored_pose_signature(costume, facing, cursors, size, origin):
    """Hash visible mapped indices, alpha and bounds relative to actor anchor.

    Two background sentinels distinguish untouched pixels even when a visible
    costume color maps to index 0 or 255. Transparent pixels are canonicalized
    to index zero. Transparent margins are removed, not actor displacement.
    """
    width, height = size
    area = width * height
    first, _ = compose(costume, bytes(area), width, *origin, facing, cursors)
    second, _ = compose(costume, bytes([255]) * area, width, *origin, facing, cursors)
    visible = [i for i, (a, b) in enumerate(zip(first, second)) if a == b]
    if not visible:
        return sha256(pack("<4i", 0, 0, 0, 0)).hexdigest(), False
    left = min(i % width for i in visible)
    right = max(i % width for i in visible) + 1
    top = visible[0] // width
    bottom = visible[-1] // width + 1
    indices, alpha = bytearray(), bytearray()
    for y in range(top, bottom):
        start, end = y * width + left, y * width + right
        for a, b in zip(first[start:end], second[start:end]):
            indices.append(a if a == b else 0)
            alpha.append(255 if a == b else 0)
    header = pack("<4i", left - origin[0], top - origin[1],
                  right - left, bottom - top)
    return sha256(header + indices + alpha).hexdigest(), True


def shortest_period(values):
    """Return the shortest exact repeating period of a nonempty sequence."""
    if not values:
        raise ValueError("Expected a nonempty cursor period")
    # Prefix-function (linear time), including nonperiodic sequences.
    prefix = [0] * len(values)
    for i in range(1, len(values)):
        k = prefix[i - 1]
        while k and values[k] != values[i]:
            k = prefix[k - 1]
        if values[k] == values[i]:
            k += 1
        prefix[i] = k
    candidate = len(values) - prefix[-1]
    return candidate if len(values) % candidate == 0 else len(values)


def audit_selection(costume, slot, *, tick_cap=DEFAULT_TICK_CAP):
    if type(slot) is not int or not 0 <= slot <= costume.max_animation_slot:
        raise ValueError("Selection is outside declared costume slots")
    if type(tick_cap) is not int or tick_cap < 2:
        raise ValueError("Tick cap must be an integer of at least two")
    animation, direction_slot = divmod(slot, 4)
    facing = tuple(DIRECTION_SLOTS)[direction_slot]
    row = dict(slot=slot, animation=animation, facing=facing,
               initialization="empty_limb_state", original_tick_ms=None)
    try:
        pointer = costume.table_start + 34 + 2 * slot
        if pointer + 2 > len(costume.data):
            raise ValueError("Truncated COST animation table")
        if costume.data[pointer:pointer + 2] == b"\0\0":
            return dict(row, behavior="empty")
        player = CostumePlayback(costume)
        player.select(animation, facing)
        tracks = [player.cursor_track(limb) for limb in range(16)]
        intro = max(repeat for _, _, repeat in tracks)
        period = lcm(*(len(draw) - repeat for _, draw, repeat in tracks))
        row.update(intro_ticks=intro, cursor_period_ticks=period)
        span = intro + period
        if span + period > tick_cap:
            return dict(row, behavior="bounded_unexamined", reason="tick cap")
        try:
            size, origin = preview_canvas(costume, facing, tracks)
        except ValueError as exc:
            if str(exc) != NO_DRAWABLE:
                raise
            return dict(row, behavior="no_drawable_cold_start", reason=str(exc))
        cache, cel_cache, pose_cache = {}, {}, {}

        def cel_value(limb, cursor):
            key = limb, cursor
            if key not in cel_cache:
                decoded = costume.limb(limb, cursor)
                cel_cache[key] = None if decoded is None else decoded[1]
            return cel_cache[key]

        signatures, blank_ticks = [], []
        for tick in range(span + period):
            cursors = tuple(sample_cursor(draw, repeat, tick)
                            for _, draw, repeat in tracks)
            if cursors not in cache:
                # Cel is immutable and includes geometry, relative placement,
                # cumulative movement and local palette slots. Within a single
                # costume/facing, an equal ordered cel tuple yields identical
                # anchored indexed/alpha output, even at different cursors.
                cells = tuple(cel_value(limb, cursor)
                              for limb, cursor in enumerate(cursors))
                if cells not in pose_cache:
                    pose_cache[cells] = anchored_pose_signature(
                        costume, facing, cursors, size, origin)
                cache[cursors] = pose_cache[cells]
            signature, drawable = cache[cursors]
            signatures.append(signature)
            if tick < span and not drawable:
                blank_ticks.append(tick)
        if len(blank_ticks) == span:
            return dict(row, behavior="no_drawable_cold_start", reason=NO_DRAWABLE)
        if signatures[intro:span] != signatures[span:]:
            return dict(row, behavior="recurrence_failed",
                        reason="Second cursor period did not reproduce poses")
        visual = shortest_period(signatures[intro:span])
        distinct = len(set(signatures[:span]))
        behavior = ("static_pose" if distinct == 1 else
                    "changing_then_hold" if visual == 1 else
                    "intro_then_cycle" if intro else "repeating_visual_sequence")
        return dict(row, behavior=behavior, visual_period_ticks=visual,
                    distinct_anchored_poses=distinct, ticks_examined=span,
                    blank_ticks=blank_ticks, pose_sha256=signatures[:span],
                    recurrence_verified=True)
    except ValueError as exc:
        return dict(row, behavior="decode_failed", reason=str(exc))


def v5_costume_archive(report, data):
    """Adapt existing v5 inspector links; preserve all directory outcomes.

    Unlinked physical COST chunks are reported by offset, never assigned IDs.
    The edition label follows the existing MI2 catalogue; it is not a new
    retail-edition determination.
    """
    if data is None or (report.get("detected_game") or {}).get("id") != "monkey2":
        raise ValueError("Expected a readable MI2 SCUMM v5 archive")
    entries, linked_offsets = [], set()
    source = "MONKEY2.001"
    inventory = report["resources"]["resource_inventory"]
    physical = {r["offset"]: r for r in inventory if r["tag"] == "COST"}
    for link in report["directory_links"]["entries"]:
        if link["directory"] != "DCOS":
            continue
        entry = dict(kind="costume", id=link["id"],
                     location=link["room_number_raw"],
                     relative_offset=link["room_relative_offset"],
                     directory_link=dict(link))
        if link["status"] == "unused":
            entry["status"] = "unused"
        elif link["status"] == "linked":
            offset, size = link["source_offset"], link["byte_length"]
            item = physical.get(offset)
            if (item is None or item["length"] != size
                    or item["room_id"] != link["room_id"]
                    or not 0 <= offset <= len(data) - size or size < 8
                    or data[offset:offset + 4] != b"COST"
                    or int.from_bytes(data[offset + 4:offset + 8], "big") != size):
                entry.update(status="unresolved", reason="Linked COST bounds or tag mismatch")
            else:
                entry.update(status="located", source=source, offset=offset,
                             size=size, sha256=sha256(data[offset:offset + size]).hexdigest())
                linked_offsets.add(offset)
        else:
            entry.update(status="unresolved", reason="Inspector directory link failed")
        entries.append(entry)
    if not entries or len({e["id"] for e in entries}) != len(entries):
        raise ValueError("Missing or duplicate DCOS directory entries")
    if len(entries) != report["index"]["DCOS"]["slots"]:
        raise ValueError("Incomplete DCOS directory inventory")
    unlinked = []
    for offset, item in sorted(physical.items()):
        if offset in linked_offsets:
            continue
        size = item["length"]
        if not 0 <= offset <= len(data) - size or size < 8:
            raise ValueError("Unlinked COST bounds invalid")
        unlinked.append(dict(room=item["room_id"], source=source, offset=offset,
                             size=size, sha256=sha256(data[offset:offset + size]).hexdigest(),
                             status="unlinked_physical_costume"))
    return SimpleNamespace(game="monkey2", edition="dos-vga", sources=report["sources"],
                           data={source: data}, entries=entries,
                           unlinked_physical_costumes=unlinked,
                           edition_confidence=(report["detected_game"].get("edition_confidence")))


def open_costume_archive(path):
    archive = V4Archive.open(path)
    if archive is not None:
        return archive
    report, data = inspect_archive(path)
    return v5_costume_archive(report, data)


def audit_archive(archive, *, costume_ids=(), tick_cap=DEFAULT_TICK_CAP):
    if type(tick_cap) is not int or tick_cap < 2:
        raise ValueError("Tick cap must be an integer of at least two")
    directory = sorted((entry for entry in archive.entries if entry["kind"] == "costume"),
                       key=lambda entry: entry["id"])
    selected = set(costume_ids)
    if selected - {entry["id"] for entry in directory}:
        raise ValueError("Requested costume ID is outside directory")
    resources, selections = [], []
    for entry in directory:
        if selected and entry["id"] not in selected:
            continue
        resource = dict(entry)
        resources.append(resource)
        if entry["status"] != "located":
            continue
        try:
            start = entry["offset"]
            raw = archive.data[entry["source"]][start:start + entry["size"]]
            if len(raw) != entry["size"] or sha256(raw).hexdigest() != entry["sha256"]:
                raise ValueError("Costume resource size or hash mismatch")
            costume = ClassicCostume(raw)
        except (ValueError, KeyError) as exc:
            resource.update(status="decode_failed", reason=str(exc))
            continue
        resource.update(status="opened", declared_slots=costume.max_animation_slot + 1)
        for slot in range(costume.max_animation_slot + 1):
            selections.append(dict(costume=entry["id"],
                                   **audit_selection(costume, slot, tick_cap=tick_cap)))
    return dict(schema="scummbucket-native-costume-pose-audit/1",
                game=archive.game, edition=archive.edition, sources=archive.sources,
                tick_cap=tick_cap, resources=resources, selections=selections,
                unlinked_physical_costumes=getattr(archive, "unlinked_physical_costumes", []),
                edition_confidence=getattr(archive, "edition_confidence", None),
                counts=dict(Counter(row["behavior"] for row in selections)),
                resource_counts=dict(Counter(row["status"] for row in resources)),
                signature_format="sha256(le-i32 x,y,w,h + row-major indices + alpha)",
                limitations=["Cold-start cursor evidence only; no gameplay triggers or wall-clock timing.",
                             "Original runtime palette and inherited initialization are unverified.",
                             "The tick cap includes the second verification period."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--costume", type=int, action="append", default=[])
    parser.add_argument("--tick-cap", type=int, default=DEFAULT_TICK_CAP)
    args = parser.parse_args()
    try:
        archive = open_costume_archive(args.archive)
        result = audit_archive(archive, costume_ids=args.costume, tick_cap=args.tick_cap)
        payload = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
        with args.output.open("xb") as stream:
            stream.write(payload)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Costume pose audit failed: {exc}\n")
    print(json.dumps({key: result[key] for key in ("counts", "resource_counts")}))
    print("Manifest SHA-256:", sha256(payload).hexdigest())
    incomplete = bool(result["unlinked_physical_costumes"]) or any(result["resource_counts"].get(key, 0)
                     for key in ("unresolved", "decode_failed"))
    incomplete |= any(result["counts"].get(key, 0)
                      for key in ("decode_failed", "bounded_unexamined", "recurrence_failed"))
    return 2 if incomplete else 0


if __name__ == "__main__":
    raise SystemExit(main())
