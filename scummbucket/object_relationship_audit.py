"""MI1 v4 and MI2 v5 metadata-only room/object relationship inventory.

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
from .inspector import InspectionError, chunks, inspect_archive
from .object_images import ImageDecodeError, _decode_zplane, decode_object_state_indexed
from .palette_probe import PaletteProbeError, decode_room_background_indexed
from .scene_inventory import _object_header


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


def v5_ref(data, source, offset, size):
    return dict(source=source, offset=offset, size=size, sha256=digest(data[offset:offset + size]))


def v5_planes(data, source, chunks_, width, height):
    planes = []
    for chunk in chunks_:
        row = dict(tag=chunk.tag, **v5_ref(data, source, chunk.offset, chunk.length))
        try:
            plane = _decode_zplane(data, chunk, width=width, height=height)
            row.update(status="decoded", decoded_sha256=digest(plane),
                       set_pixels=len(plane) - plane.count(0))
        except ImageDecodeError as exc:
            row.update(status="decode_failed", diagnostic=exc.code, error=str(exc))
        planes.append(row)
    return planes


def v5_pixels(indexed, alpha, cycles):
    visible = {i for i, a in zip(indexed, alpha) if a}
    return dict(indexed_sha256=digest(indexed), alpha_sha256=digest(alpha),
                palette_indices=sorted(visible), transparent_pixels=alpha.count(0),
                palette_cycle_index_intersections=intersections(visible, cycles))


def v5_headers(data, source, item, children):
    tag = item["tag"]
    header = next((c for c in children if c.tag == ("IMHD" if tag == "OBIM" else "CDHD")), None)
    if header is None:
        return {}
    at = header.offset + 8
    metadata = dict(tag=header.tag, **v5_ref(data, source, header.offset, header.length))
    if tag == "OBCD" and header.length >= 21:
        oid, x, y, w, h, flags, parent, wx, wy, direction = struct.unpack_from("<H6BhhB", data, at)
        metadata.update(object_id=oid, position=[x * 8, y * 8], geometry=[w * 8, h * 8],
                        flags=flags, parent=parent, walk_position=[wx, wy], actor_direction=direction)
    elif tag == "OBIM" and header.length >= 24:
        oid, count = struct.unpack_from("<HH", data, at)
        metadata.update(object_id=oid, declared_image_count=count, flags=data[at + 6],
                        geometry=list(struct.unpack_from("<HH", data, at + 12)))
        if header.length >= 26:
            hotspots, = struct.unpack_from("<H", data, at + 16)
            metadata["declared_hotspots"] = hotspots
            if at + 18 + 4 * hotspots <= header.end:
                metadata["hotspots"] = [list(struct.unpack_from("<hh", data, at + 18 + 4 * i))
                                        for i in range(hotspots)]
            else:
                metadata["diagnostic"] = "hotspot_table_truncated"
    else:
        metadata["diagnostic"] = "header_truncated"
    return metadata


def audit_v5(report, data, *, room_ids=None):
    """Extend the inspector's room/object links with archive-backed pixel evidence."""
    source = report["sources"][1]["label"]
    groups = defaultdict(list)
    for item in report["resources"]["resource_inventory"]:
        groups[item["room_id"]].append(item)
    globals_ = report["index"]["DOBJ"]["initial_objects"]
    rooms, objects, unresolved = [], [], []
    counts = Counter()
    for scene in report["scene_inventory"]["rooms"]:
        rid, start, length = (scene[k] for k in ("room_id", "room_offset", "room_size"))
        if room_ids is not None and rid not in room_ids:
            continue
        cycles = []
        for record in scene["palette_cycles"]:
            rate = record["rate_raw"]
            cycles.append(dict(record, start=record["start_color"], end=record["end_color"],
                               engine_delay=16384 // rate if rate else None,
                               diagnostic="zero_engine_delay" if rate > 16384 else
                               "invalid_zero_rate" if rate == 0 else None))
        room = dict(room=rid, **v5_ref(data, source, start, length), cycles=cycles,
                    local_script_chunks=scene["local_script_chunks"],
                    script_state_candidates=scene.get("script_state_candidates", []),
                    costumes_stored_here=scene["costumes_stored_here"],
                    global_scripts_stored_here=scene["global_scripts_stored_here"])
        rooms.append(room)
        children = chunks(data, start + 8, start + length, source)
        by_tag = {c.tag: c for c in children}
        rmhd = by_tag.get("RMHD")
        if rmhd and rmhd.length >= 14:
            room["width"], room["height"], room["declared_objects"] = struct.unpack_from(
                "<HHH", data, rmhd.offset + 8)
        clut = by_tag.get("CLUT")
        if clut and clut.length == 776:
            room["palette_sha256"] = digest(data[clut.offset + 8:clut.end])
            room["palette"] = v5_ref(data, source, clut.offset, clut.length)
        trns = by_tag.get("TRNS")
        transparent = data[trns.offset + 8] if trns and trns.length >= 9 else None
        room["transparent_index"] = transparent
        try:
            bg = decode_room_background_indexed(data, room_offset=start, room_length=length,
                                                allow_transparency=True)
            im = bg["source"]["im00_offset"]
            end = im + int.from_bytes(data[im + 4:im + 8], "big")
            planes = [c for c in chunks(data, im + 8, end, source) if c.tag.startswith("ZP")]
            room.update(background_status="decoded", background=dict(
                v5_pixels(bg["indexed_pixels"], bg["alpha"], cycles),
                masks=v5_planes(data, source, planes, bg["width"], bg["height"]),
                diagnostics=bg["diagnostics"]))
        except (PaletteProbeError, InspectionError, ImageDecodeError) as exc:
            room.update(background_status="unsupported" if "UNSUPPORTED" in exc.code else "decode_failed",
                        background_diagnostic=exc.code, background_error=str(exc))
        counts["rooms"] += 1
        counts["cycle_chunks"] += sum(c.tag == "CYCL" for c in children)
        counts["cycle_rooms"] += bool(cycles)
        counts["cycles"] += len(cycles)
        counts["zero_engine_delay_records"] += sum(c["engine_delay"] == 0 for c in cycles)
        counts["room_count_mismatches"] += room.get("declared_objects") != len(scene["objects"])
        rows = {}
        for pair in scene["objects"]:
            oid = pair["object_id"]
            row = dict(room=rid, object_id=oid, key=f"room:{rid}:object:{oid}",
                       status=pair["status"], code=[], image=[], states=[],
                       global_initial=globals_[oid] if oid < len(globals_) else None,
                       runtime_membership="unverified", original_animation="unverified")
            rows[oid] = row
            objects.append(row)
        for item in groups[rid]:
            tag, at, size = (item[k] for k in ("tag", "offset", "length"))
            if tag not in ("OBCD", "OBIM"):
                continue
            bucket = "image" if tag == "OBIM" else "code"
            counts["oi" if tag == "OBIM" else "oc"] += 1
            resource = dict(tag=tag, **v5_ref(data, source, at, size))
            header, diagnostics = _object_header(data, item, source)
            if header is None:
                state_refs = []
                if tag == "OBIM" and item.get("image_states"):
                    for child in chunks(data, at + 8, at + size, source):
                        if child.tag in item["image_states"]:
                            state_refs.append(dict(tag=child.tag, status="unresolved",
                                                   **v5_ref(data, source, child.offset, child.length)))
                unresolved.append(dict(resource, room=rid, status="unresolved",
                                       diagnostics=diagnostics, states=state_refs))
                continue
            row = rows[header["object_id"]]
            nested = chunks(data, at + 8, at + size, source)
            resource.update(header=v5_headers(data, source, item, nested), diagnostics=diagnostics)
            row[bucket].append(resource)
            counts["header_diagnostics"] += bool(resource["header"].get("diagnostic"))
            if tag == "OBCD":
                resource["verb_chunks"] = header["verb_chunks"]
                continue
            tags = header["image_state_tags"]
            declared = header["declared_image_count"]
            resource.update(declared_image_count=declared, observed_image_count=len(tags))
            counts["state_count_mismatches"] += declared != len(tags)
            for state_chunk in (c for c in nested if c.tag in tags):
                state = dict(tag=state_chunk.tag,
                             **v5_ref(data, source, state_chunk.offset, state_chunk.length))
                row["states"].append(state)
                try:
                    if transparent is None:
                        raise ImageDecodeError("TRNS_INVALID", "Room transparent index unavailable")
                    meta, indexed, alpha, planes = decode_object_state_indexed(
                        data, obim_offset=at, state_tag=state_chunk.tag, transparent_color=transparent)
                    w, h = meta["width"], meta["height"]
                    state.update(v5_pixels(indexed, alpha, cycles), status="decoded",
                                 geometry=[w, h], palette_sha256=room.get("palette_sha256"),
                                 transparent_index=transparent, strip_codecs=meta["strip_codecs"],
                                 masks=v5_planes(data, source, planes, w, h))
                except (InspectionError, ImageDecodeError) as exc:
                    state.update(status="unsupported" if "UNSUPPORTED" in exc.code else "decode_failed",
                                 diagnostic=exc.code, error=str(exc))
        for row in rows.values():
            states = row["states"]
            row["observed_image_count"] = len(states)
            row["alternate_stored_states"] = len(states) > 1
            row["bitmap_status"] = ("unresolved" if row["status"] != "paired" else
                                    "empty" if not states else
                                    "decoded" if all(s["status"] == "decoded" for s in states) else
                                    "partial" if any(s["status"] == "decoded" for s in states) else
                                    "unsupported" if all(s["status"] == "unsupported" for s in states)
                                    else "decode_failed")
    states = [s for r in objects + unresolved for s in r["states"]]
    backgrounds = [r["background"] for r in rooms if "background" in r]
    planes = [p for r in states + backgrounds for p in r.get("masks", [])]
    counts.update(objects=len(objects), stored_states=len(states), unresolved_chunks=len(unresolved),
                  empty_image_records=sum(not r["states"] and bool(r["image"]) for r in objects),
                  single_state_objects=sum(len(r["states"]) == 1 for r in objects),
                  multistate_objects=sum(r["alternate_stored_states"] for r in objects),
                  states_intersect_cycle_indices=sum(any(r.get("palette_cycle_index_intersections", {}).values())
                                                     for r in states),
                  backgrounds_intersect_cycle_indices=sum(any(r["palette_cycle_index_intersections"].values())
                                                          for r in backgrounds))
    summary = dict(counts, pairing=dict(Counter(r["status"] for r in objects)),
                   bitmaps=dict(Counter(r["bitmap_status"] for r in objects)),
                   states=dict(Counter(r["status"] for r in states)),
                   backgrounds=dict(Counter(r["background_status"] for r in rooms)),
                   masks=dict(Counter(p["status"] for p in planes)))
    return dict(schema="scummbucket-native-mi2-object-relationships/1",
                game="monkey2", edition="dos-vga", edition_detection=report["detected_game"],
                sources=report["sources"], summary=summary, rooms=rooms, objects=objects,
                unresolved_chunks=unresolved, diagnostics=report["diagnostics"],
                limitations=["Storage position and initial state describe archive metadata.",
                             "Depth planes and bitmap alpha are independent.",
                             "Palette overlap and alternate states are structural evidence."])


def v5_incomplete(summary):
    return (summary["unresolved_chunks"] or summary.get("header_diagnostics", 0)
            or summary["room_count_mismatches"]
            or summary["state_count_mismatches"]
            or set(summary["pairing"]) - {"paired"}
            or set(summary["states"]) - {"decoded"}
            or set(summary["backgrounds"]) - {"decoded"}
            or set(summary["masks"]) - {"decoded"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        archive = V4Archive.open(args.archive)
        if archive is None:
            inspection, data = inspect_archive(args.archive)
            if data is None:
                raise ValueError("Expected MI1 DOS VGA floppy or MI2 DOS v5 archive: "
                                 + json.dumps(inspection["diagnostics"]))
            report = audit_v5(inspection, data)
        else:
            report = audit_archive(archive)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Object relationship audit failed: {exc}\n")
    print(json.dumps(report["summary"], sort_keys=True))
    s = report["summary"]
    if archive is None:
        return 2 if v5_incomplete(s) else 0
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
