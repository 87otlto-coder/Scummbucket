"""Transparency audit of every decoded object image state (MI1 DOS VGA floppy, MI2 DOS VGA).

For each object state it reports how many pixels use the room's transparent palette index, how
many become see-through after decoding, and whether the strip codecs that carry those pixels
signal transparency. It exists to test one hypothesis: that object images show holes because
palette colours are wrongly treated as transparent.

Evidence levels:
* Pixel counts, strip codecs and the transparent index are ARCHIVE DECODED (the same decoders the
  Workbench uses: ``archive_v4.decode_bitmap`` and ``object_images.decode_object_state_indexed``).
* Which codecs are transparent, and that a room without a TRNS block uses index 255, are
  ENGINE-SOURCE BACKED (read in ScummVM's gfx.cpp / room.cpp as a reference; no code copied).
* Whether the result matches the original's screen is NOT established here: that needs a
  reference screenshot or capture of the same moment.

The report holds numbers and object/room ids only, never pixels or palettes, so it can be kept in
the repository.
"""

from collections import Counter
import struct

SCHEMA = "scummbucket-object-transparency-audit/1"
V4_TRANSPARENT_INDEX = 255  # rooms without TRNS (every v4 room): ENGINE-SOURCE BACKED

# Outlier thresholds. AUTHORED: chosen so that ordinary sprites with transparent margins pass
# and near-empty or mostly-hidden images stand out for a look.
SEE_THROUGH_OUTLIER = 0.5
INDEX_HEAVY_OUTLIER = 0.25


def state_stats(indices, alpha, width, height, strip_transparent, transparent_index):
    """Counts for one decoded state. `strip_transparent[k]` says whether strip k's codec is transparent."""
    total = width * height
    with_index = see_through = opaque_with_index = 0
    strips = width // 8
    for row in range(height):
        base = row * width
        for column in range(width):
            value = indices[base + column]
            if value != transparent_index:
                if not alpha[base + column]:
                    raise ValueError("a pixel without the transparent index decoded as see-through")
                continue
            with_index += 1
            if alpha[base + column]:
                opaque_with_index += 1
            else:
                see_through += 1
    transparent_strips = sum(1 for flag in strip_transparent if flag)
    stats = {
        "width": width, "height": height, "pixels": total,
        "transparent_index": transparent_index,
        "pixels_with_transparent_index": with_index,
        "see_through_pixels": see_through,
        "see_through_share": round(see_through / total, 4) if total else 0.0,
        "transparent_index_share": round(with_index / total, 4) if total else 0.0,
        "opaque_pixels_with_transparent_index": opaque_with_index,
        "strips": strips, "transparent_codec_strips": transparent_strips,
    }
    flags = []
    if total and see_through / total >= SEE_THROUGH_OUTLIER:
        flags.append("mostly_see_through")
    if total and with_index / total >= INDEX_HEAVY_OUTLIER:
        flags.append("transparent_index_heavy")
    if opaque_with_index:
        # Correctly opaque per the codec, but a colour-keyed renderer would punch holes here.
        flags.append("transparent_index_in_opaque_strips")
    if 0 < transparent_strips < strips and with_index:
        flags.append("mixed_strip_transparency")
    stats["flags"] = flags
    return stats


def _v4_rows(archive):
    from .archive_v4 import decode_bitmap

    for room in sorted(archive.rooms):
        for number in sorted(set(archive.objects(room))):
            rows = [entry for entry in archive.entries if entry.get("room") == room and entry["id"] == number]
            images = [entry for entry in rows if entry["kind"] == "object_image"]
            codes = [entry for entry in rows if entry["kind"] == "object_code"]
            base = {"room": room, "object": number, "state": "IM01"}
            if len(images) != 1 or len(codes) != 1:
                yield dict(base, status="failed", reason="object image or code not unique")
                continue
            image, code = images[0], codes[0]
            if image["size"] == 8:
                yield dict(base, status="empty", reason="no image data (8-byte OI)")
                continue
            header = archive.data[code["source"]][code["offset"]:code["offset"] + code["size"]]
            try:
                if len(header) < 18:
                    raise ValueError("Truncated OC placement header")
                width, height = header[11] * 8, header[17] & 0xF8
                bitmap = archive.data[image["source"]][image["offset"] + 8:image["offset"] + image["size"]]
                decoded = decode_bitmap(bitmap, width, height, tolerate_mask_error=True)
                strips = width // 8
                offsets = struct.unpack_from(f"<{strips}I", bitmap, 4)
                codecs = Counter(bitmap[offset] for offset in offsets)
                flags = [column in decoded["transparent_strips"] for column in range(strips)]
                stats = state_stats(decoded["indexed_pixels"], decoded["alpha"], width, height, flags,
                                    V4_TRANSPARENT_INDEX)
            except (ValueError, struct.error) as exc:
                yield dict(base, status="failed", reason=str(exc))
                continue
            yield dict(base, status="decoded", codecs={str(k): v for k, v in sorted(codecs.items())},
                       transparent_index_source="engine default 255 (v4 rooms have no TRNS block)", **stats)


def _v5_rows(archive):
    from .inspector import chunks
    from .object_images import ImageDecodeError, _subchunks, decode_object_state_indexed

    report, data = archive.report, archive.data
    for room in sorted(report["scene_inventory"]["rooms"], key=lambda row: row["room_id"]):
        offset, size = room["room_offset"], room["room_size"]
        trns = [chunk for chunk in chunks(data, offset + 8, offset + size, "ROOM") if chunk.tag == "TRNS"]
        transparent = data[trns[0].offset + 8] if trns else None
        for entry in sorted(room["objects"], key=lambda row: row["object_id"]):
            base = {"room": room["room_id"], "object": entry["object_id"]}
            image = entry.get("image")
            if not image:
                continue
            if transparent is None:
                yield dict(base, state=None, status="failed", reason="room has no TRNS block")
                continue
            try:
                children = _subchunks(data, image["source_offset"], image["byte_length"])
            except (ValueError, ImageDecodeError) as exc:
                yield dict(base, state=None, status="failed", reason=str(exc))
                continue
            tags = [child.tag for child in children if child.tag.startswith("IM") and child.tag != "IMHD"]
            if not tags:
                yield dict(base, state=None, status="empty", reason="no IMxx states")
            for tag in tags:
                try:
                    meta, indices, alpha, _ = decode_object_state_indexed(
                        data, obim_offset=image["source_offset"], state_tag=tag, transparent_color=transparent)
                except (ValueError, ImageDecodeError) as exc:
                    yield dict(base, state=tag, status="failed", reason=f"{getattr(exc, 'code', 'ERROR')}: {exc}")
                    continue
                strip_flags = [record["transparent_codec"] for record in meta["strip_codecs"]]
                codecs = Counter(record["codec"] for record in meta["strip_codecs"])
                stats = state_stats(indices, alpha, meta["width"], meta["height"], strip_flags, transparent)
                yield dict(base, state=tag, status="decoded",
                           codecs={str(k): v for k, v in sorted(codecs.items())},
                           transparent_index_source="room TRNS block", **stats)


def audit_archive(archive):
    """Audit rows for every object state of an opened V4Archive or V5Archive."""
    from .archive_v4 import V4Archive

    rows = list(_v4_rows(archive) if isinstance(archive, V4Archive) else _v5_rows(archive))
    return {"schema": SCHEMA, "game": archive.game, "edition": archive.edition,
            "evidence": {"counts": "ARCHIVE DECODED",
                         "codec transparency and default index": "ENGINE-SOURCE BACKED (ScummVM read as reference)",
                         "match with the original screen": "UNKNOWN (needs a reference capture)"},
            "thresholds": {"mostly_see_through": SEE_THROUGH_OUTLIER,
                           "transparent_index_heavy": INDEX_HEAVY_OUTLIER, "note": "AUTHORED"},
            "summary": summarise(rows), "rows": rows}


def summarise(rows):
    decoded = [row for row in rows if row["status"] == "decoded"]
    flags = Counter(flag for row in decoded for flag in row["flags"])
    return {"states": len(rows), "decoded": len(decoded),
            "failed": sum(1 for row in rows if row["status"] == "failed"),
            "empty": sum(1 for row in rows if row["status"] == "empty"),
            "with_transparent_codec_strips": sum(1 for row in decoded if row["transparent_codec_strips"]),
            "with_any_see_through_pixel": sum(1 for row in decoded if row["see_through_pixels"]),
            "flags": dict(sorted(flags.items()))}


def room_rows(audit, room):
    return [row for row in audit["rows"] if row["room"] == room]


def markdown(audit, *, rooms=None, title=None):
    """A readable report: summary, outliers, and (for `rooms`) every state of those rooms."""
    lines = [f"# {title or 'Object transparency audit'}: {audit['game']} / {audit['edition']}", ""]
    summary = audit["summary"]
    lines += [f"- Object states: {summary['states']} ({summary['decoded']} decoded, {summary['failed']} failed, "
              f"{summary['empty']} empty).",
              f"- States with at least one transparent-codec strip: {summary['with_transparent_codec_strips']}.",
              f"- States with at least one see-through pixel: {summary['with_any_see_through_pixel']}.",
              f"- Flags: {', '.join(f'{name} {count}' for name, count in summary['flags'].items()) or 'none'}.",
              f"- Evidence: counts ARCHIVE DECODED; codec transparency ENGINE-SOURCE BACKED; "
              f"match with the original UNKNOWN.", ""]
    failed = [row for row in audit["rows"] if row["status"] == "failed"]
    if failed:
        lines += ["## Decode failures", "", "| Room | Object | State | Reason |", "| --- | --- | --- | --- |"]
        lines += [f"| {row['room']} | {row['object']} | {row.get('state') or ''} | {row['reason']} |" for row in failed]
        lines.append("")
    outliers = [row for row in audit["rows"] if row["status"] == "decoded" and row["flags"]]
    lines += ["## Outliers", ""]
    if outliers:
        lines += ["| Room | Object | State | Size | See-through | Transparent index | Opaque px with index | Flags |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for row in sorted(outliers, key=lambda row: (-row["see_through_share"], row["room"], row["object"])):
            lines.append(f"| {row['room']} | {row['object']} | {row['state']} | {row['width']}x{row['height']} | "
                         f"{row['see_through_share']:.0%} | {row['transparent_index_share']:.0%} | "
                         f"{row['opaque_pixels_with_transparent_index']} | {', '.join(row['flags'])} |")
    else:
        lines.append("None.")
    lines.append("")
    for room in rooms or ():
        rows = room_rows(audit, room)
        lines += [f"## Room {room}: every object state", "",
                  "| Object | State | Size | Codecs (strips) | Transparent strips | Index | Px with index | "
                  "See-through | Flags |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for row in rows:
            if row["status"] != "decoded":
                lines.append(f"| {row['object']} | {row.get('state') or ''} | | | | | | | {row['status']}: "
                             f"{row['reason']} |")
                continue
            codecs = ", ".join(f"{codec}×{count}" for codec, count in row["codecs"].items())
            lines.append(f"| {row['object']} | {row['state']} | {row['width']}x{row['height']} | {codecs} | "
                         f"{row['transparent_codec_strips']}/{row['strips']} | {row['transparent_index']} | "
                         f"{row['pixels_with_transparent_index']} | {row['see_through_share']:.0%} | "
                         f"{', '.join(row['flags']) or ''} |")
        lines.append("")
    return "\n".join(lines)
