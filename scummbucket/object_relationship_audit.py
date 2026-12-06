"""MI1 v4 metadata-only room/object relationship inventory.

Uses the native archive and bitmap decoders. No scripts are executed and no
runtime visibility, animation or foreground role is inferred from storage.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import struct

from .archive_v4 import V4Archive, decode_bitmap
from .object_images import ImageDecodeError


def digest(data):
    return sha256(data).hexdigest()


def payload(archive, entry):
    start, size = entry["offset"], entry["size"]
    raw = archive.data[entry["source"]][start:start + size]
    if len(raw) != size or digest(raw) != entry["sha256"]:
        raise ValueError("Resource size or hash mismatch")
    return raw


def mask_metadata(masks):
    return {name: {"sha256": digest(mask), "set_pixels": mask.count(255)}
            for name, mask in masks.items()}


def intersections(indices, cycles):
    return {str(c["id"]): sorted(indices.intersection(range(c["start"], c["end"] + 1)))
            for c in cycles}


def compare_background(indices, alpha, geometry, position, background, room_size):
    """Compare visible in-bounds pixels; do not crop the actual asset."""
    w, h = geometry
    x, y = position
    rw, rh = room_size
    compared = changed = 0
    for j in range(h):
        if not 0 <= y + j < rh:
            continue
        for i in range(max(0, -x), min(w, rw - x)):
            k = j * w + i
            if alpha[k]:
                compared += 1
                changed += indices[k] != background[(y + j) * rw + x + i]
    return {"opaque_in_bounds": compared, "different_indices": changed,
            "scope": "raw_room_bitmap_at_stored_position"}


def verb_table(raw):
    entries, pos, diagnostic = [], 19, None
    while pos < len(raw) and raw[pos]:
        if pos + 3 > len(raw):
            diagnostic = "truncated verb"
            break
        verb, offset = struct.unpack_from("<BH", raw, pos)
        entries.append([verb, offset])
        pos += 3
    if pos >= len(raw):
        diagnostic = "missing terminator"
    elif diagnostic is None and any(not pos < offset < len(raw)
                                    for _, offset in entries):
        diagnostic = "entrypoint outside code after table"
    return {"entries": entries, "diagnostic": diagnostic}


def audit_archive(archive):
    """Keep every room-scoped OC/OI key, including malformed or missing pairs."""
    groups = defaultdict(lambda: defaultdict(list))
    globals_ = {}
    for entry in archive.entries:
        kind = entry["kind"]
        if kind == "global_object":
            globals_[entry["id"]] = {k: entry[k] for k in ("object_class", "owner", "state")}
        elif kind in ("object_code", "object_image"):
            groups[(entry["room"], entry["id"])][kind].append(entry)
    rooms, contexts = [], {}
    for entry in sorted((e for e in archive.entries if e["kind"] == "room"),
                        key=lambda e: e["id"]):
        if entry["status"] != "located":
            continue
        rid = entry["id"]
        row = {"room": rid, **{k: entry[k] for k in ("source", "offset", "size", "sha256")},
               "cycles": []}
        rooms.append(row)
        try:
            payload(archive, entry)
            data = archive.data[entry["source"]]
            children = archive.room_children[rid]
            def child(tag):
                matches = [c for c in children if c.tag == tag]
                if len(matches) != 1:
                    raise ValueError(f"Expected one {tag} chunk")
                c = matches[0]
                return data[c.offset + 6:c.end]
            w, h = struct.unpack_from("<HH", child("HD"))
            row.update(width=w, height=h)
            palette = child("PA")
            if len(palette) != 770 or palette[:2] != bytes([0, 3]):
                raise ValueError("Invalid v4 palette")
            row["palette_sha256"] = digest(palette[2:])
            cc = child("CC")
            if len(cc) != 64:
                raise ValueError("Invalid v4 palette-cycle table")
            row["cycles"] = [dict(id=i, delay=delay, start=a, end=b)
                             for i, (delay, a, b) in enumerate(struct.iter_unpack(">HBB", cc), 1)
                             if delay not in (0, 0x0aaa) and 0 < a < b]
            contexts[rid] = (w, h, row["cycles"], None)
            decoded = decode_bitmap(child("BM"), w, h, tolerate_mask_error=True)
            background = decoded["indexed_pixels"]
            err = decoded.get("mask_error")
            row.update(background_status="mask_failed" if err else "decoded",
                       background_mask_error=err, background_masks=mask_metadata(decoded["masks"]),
                       background_indices_sha256=digest(background),
                       background_cycle_indices=intersections(set(background), row["cycles"]))
            contexts[rid] = (w, h, row["cycles"], background)
        except (ValueError, KeyError, struct.error, ImageDecodeError) as exc:
            row.update(background_status="decode_failed", background_error=str(exc))
    objects = []
    for (rid, oid), parts in sorted(groups.items()):
        codes, images = parts["object_code"], parts["object_image"]
        ref = lambda e: {k: e[k] for k in ("source", "offset", "size", "sha256") if k in e}
        row = dict(room=rid, object_id=oid, key=f"room:{rid}:object:{oid}",
                   global_initial=globals_.get(oid), code=list(map(ref, codes)),
                   image=list(map(ref, images)), runtime_membership="unverified",
                   original_animation="unverified")
        objects.append(row)
        if len(codes) != 1 or len(images) != 1:
            row.update(status="ambiguous_or_unpaired", bitmap_status="unpaired")
            continue
        row["status"] = "paired"
        try:
            raw, image = payload(archive, codes[0]), payload(archive, images[0])
            if len(raw) < 18 or len(image) < 8:
                raise ValueError("Truncated object header")
            if raw[4:6] != b"OC" or image[4:6] != b"OI" or any(
                    int.from_bytes(b[6:8], "little") != oid for b in (raw, image)):
                raise ValueError("Object chunk tag or ID mismatch")
            x, y, w, h = raw[9] * 8, (raw[10] & 127) * 8, raw[11] * 8, raw[17] & 248
            row.update(position=[x, y], geometry=[w, h], verb_table=verb_table(raw))
            rw, rh, cycles, background = contexts.get(rid, (None, None, [], None))
            row["bounds_relation"] = ("unknown" if rw is None else
                "inside" if x + w <= rw and y + h <= rh else
                "outside" if x >= rw or y >= rh else "crosses")
            if len(image) == 8:
                row["bitmap_status"] = "empty"
                continue
            d = decode_bitmap(image[8:], w, h, tolerate_mask_error=True)
            ix, alpha, masks = d["indexed_pixels"], d["alpha"], d["masks"]
            err = d.get("mask_error")
            row.update(bitmap_status="decoded", indexed_sha256=digest(ix),
                       alpha_sha256=digest(alpha), opaque_pixels=alpha.count(255),
                       transparent_pixels=alpha.count(0), masks=mask_metadata(masks),
                       mask_status="failed" if err else "decoded" if masks else "absent",
                       mask_error=err, palette_cycle_index_intersections=intersections(
                           {v for v, a in zip(ix, alpha) if a}, cycles))
            if background is not None:
                row["background_comparison"] = compare_background(
                    ix, alpha, (w, h), (x, y), background, (rw, rh))
        except (ValueError, KeyError, struct.error, ImageDecodeError) as exc:
            row.update(bitmap_status="decode_failed", bitmap_error=str(exc))
    room_counts = defaultdict(Counter)
    for row in objects:
        room_counts[row["room"]][row["bitmap_status"]] += 1
    for row in rooms:
        row["counts"] = dict(room_counts[row["room"]])
        row["object_records"] = sum(row["counts"].values())
    summary = dict(rooms=len(rooms), objects=len(objects),
        oc=sum(len(r["code"]) for r in objects), oi=sum(len(r["image"]) for r in objects),
        pairing=dict(Counter(r["status"] for r in objects)),
        bitmaps=dict(Counter(r["bitmap_status"] for r in objects)),
        masks=dict(Counter(r.get("mask_status", "not_applicable") for r in objects)),
        mask_planes=sum(len(r.get("masks", {})) for r in objects),
        backgrounds=dict(Counter(r["background_status"] for r in rooms)),
        background_masks=sum(len(r.get("background_masks", {})) for r in rooms),
        cycle_rooms=sum(bool(r["cycles"]) for r in rooms),
        cycles=sum(len(r["cycles"]) for r in rooms),
        objects_intersect_cycle_indices=sum(any(r.get("palette_cycle_index_intersections", {}).values()) for r in objects),
        backgrounds_intersect_cycle_indices=sum(any(r.get("background_cycle_indices", {}).values()) for r in rooms),
        global_state_counts=dict(Counter(r["global_initial"]["state"] if r["global_initial"] else "unknown" for r in objects)),
        bounds_decoded=dict(Counter(r["bounds_relation"] for r in objects if r["bitmap_status"] == "decoded")),
        verb_diagnostics=sum(bool(r.get("verb_table", {}).get("diagnostic")) for r in objects),
        unique_object_ids=len({r["object_id"] for r in objects}),
        objects_with_nonzero_mask=sum(any(v["set_pixels"] for v in r.get("masks", {}).values()) for r in objects),
        objects_with_transparency=sum(r.get("transparent_pixels", 0) > 0 for r in objects),
        global_count=len(globals_))
    return dict(schema="scummbucket-native-mi1-object-relationships/1",
                game=archive.game, edition=archive.edition, sources=archive.sources,
                room_directory_diagnostics=[e for e in archive.entries
                    if e["kind"] == "room" and e["status"] != "located"],
                summary=summary, rooms=rooms, objects=objects,
                limitations=["Storage position and initial flags are not runtime visibility.",
                             "Mask planes are separate from alpha.",
                             "Palette intersections are not proof of animation playback."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        archive = V4Archive.open(args.archive)
        if archive is None:
            raise ValueError("Expected supported MI1 DOS VGA floppy archive")
        report = audit_archive(archive)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Object relationship audit failed: {exc}\n")
    print(json.dumps(report["summary"], sort_keys=True))
    s = report["summary"]
    incomplete = (s["pairing"].get("ambiguous_or_unpaired", 0)
                  or s["bitmaps"].get("decode_failed", 0)
                  or s["masks"].get("failed", 0)
                  or s["backgrounds"].get("decode_failed", 0)
                  or s["backgrounds"].get("mask_failed", 0)
                  or s["verb_diagnostics"]
                  or any(e["status"] != "unused" for e in report["room_directory_diagnostics"]))
    return 2 if incomplete else 0


if __name__ == "__main__":
    raise SystemExit(main())
