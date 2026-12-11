"""Read-only MI2 coverage sweep; optional native room-layer PNG export."""

import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from math import lcm
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

from .classic_costume import ClassicCostume, TruncatedCelError
from .asset_catalogue import asset_key
from .asset_media import publish_file
from .costume_playback import CostumePlayback, direct_poses
from .font_decode import decode_font, font_atlas, glyph_png, preview_colors
from .inspector import chunks, inspect_archive
from .music import sound_rendition_chunks
from .object_images import decode_object_state, encode_png, _decode_zplane
from .palette_probe import decode_room_background_indexed


def digest(data):
    return sha256(data).hexdigest()


def failure(row, exc):
    row.update(status="failed", reason=str(exc), error_type=type(exc).__name__)
    if isinstance(exc, TruncatedCelError):
        row.update(exc.details)


def costume_entries(raw):
    costume = ClassicCostume(raw)
    rows = []
    for i in range(costume.max_animation_slot+1):
        a, facing = i//4, (270,90,180,0)[i%4]
        st = {"animation":a, "facing":facing}
        rows.append(st)
        try:
            ptr = struct.unpack_from("<H", raw, costume.table_start+34+2*i)[0]
            if not ptr:
                st.update(status="empty_slot")
                continue
            st["stateful"] = cold_start_coverage(costume, a, facing)
            poses, mode, loop = direct_poses(costume,a,facing)
            active = {(l,p) for pose in poses for l,p in enumerate(pose) if p != 65535}
            if not active:
                st.update(status="empty_pose")
                continue
            cels = [costume.limb(l,p) for l,p in sorted(active)]
            if not any(c is not None and c[1].slots for c in cels):
                st.update(status="hidden_only")
                continue
            st.update(status="direct_pose_supported", ticks=len(poses), playback=mode,
                      loop_start_tick=loop)
        except Exception as exc:
            failure(st, exc)
    return rows


def cold_start_coverage(costume, animation, facing):
    """Measure fresh-state drawable cursors without inferring initialization."""
    player = CostumePlayback(costume)
    try:
        player.select(animation, facing)
        seen = set()
        checked = set()
        drawable = 0
        for tick in range(2048):
            key = tuple(player.limbs)
            if key in seen:
                return {"status": "drawable" if drawable else "no_drawable_cels",
                        "sampled_ticks": tick, "drawable_cursors": drawable}
            seen.add(key)
            for limb, cursor in enumerate(player.pose()):
                if cursor != 65535 and (limb, cursor) not in checked:
                    checked.add((limb, cursor))
                    try:
                        decoded = costume.limb(limb, cursor)
                        drawable += decoded is not None and bool(decoded[1].slots)
                    except ValueError as exc:
                        row = {"limb": limb, "cursor": cursor, "tick": tick}
                        failure(row, exc)
                        return row
            player.tick()
        player = CostumePlayback(costume)
        player.select(animation, facing)
        return measure_long_cycle(player)
    except ValueError as exc:
        return {"status": "failed", "reason": str(exc)}


def measure_long_cycle(player):
    """Prove cursor coverage for independent limbs without enumerating joint poses."""
    periods = []
    for limb, initial in enumerate(player.limbs):
        if initial is None:
            continue
        raw, draw, settles = player.cursor_track(limb)
        drawable = 0
        for tick, cursor in enumerate(draw):
            if cursor == 65535:
                continue
            try:
                decoded = player.costume.limb(limb, cursor)
                drawable += decoded is not None and bool(decoded[1].slots)
            except ValueError as exc:
                row = {"limb": limb, "cursor": cursor, "limb_tick": tick}
                failure(row, exc)
                return row
        periods.append({"limb": limb, "settle_ticks": settles, "period_ticks": len(raw) - settles,
                        "drawable_cursors": drawable})
    return {"status": "long_cycle_decoded", "sampled_ticks": 2048,
            "drawable_cursors": sum(row["drawable_cursors"] for row in periods),
            "joint_cursor_settle_ticks": max((row["settle_ticks"] for row in periods), default=0),
            "joint_cursor_period_ticks": lcm(*(row["period_ticks"] for row in periods)),
            "limb_periods": periods}


def checkpoint_costume(raw, checkpoint_dir):
    if checkpoint_dir is None:
        return costume_entries(raw)
    key = digest(raw)
    path = checkpoint_dir / f"costume-v3-{key}.json"
    if path.exists():
        checkpoint = json.loads(path.read_text(encoding="utf-8"))
        entries = checkpoint["entries"]
        if checkpoint["source_sha256"] != key or checkpoint["entries_sha256"] != digest(
                json.dumps(entries, sort_keys=True).encode("utf-8")):
            raise ValueError(f"Invalid costume checkpoint: {path}")
        return entries
    entries = costume_entries(raw)
    # Failed entries are retried on a later run.
    if any(row["status"] == "failed" or row.get("stateful", {}).get("status") == "failed"
           for row in entries):
        return entries
    checkpoint = {"source_sha256": key, "entries": entries,
                  "entries_sha256": digest(json.dumps(entries, sort_keys=True).encode("utf-8"))}
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=checkpoint_dir, delete=False) as stream:
        staged = Path(stream.name)
        try:
            json.dump(checkpoint, stream)
            stream.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
    return entries


def export_media(directory, name, payload, role):
    result = {"path": name, "role": role, "sha256": digest(payload)}
    try:
        publish_file(directory / name, BytesIO(payload), result["sha256"])
    except (OSError, ValueError) as exc:
        failure(result, exc)
    else:
        result["status"] = "verified"
    return result


def font_media(font, row, individual_glyphs):
    atlas, character_map = font_atlas(font)
    prefix = f"font-{row['id']:03}"
    yield f"{prefix}-atlas.png", atlas, "atlas"
    character_map.update(resource_id=row["id"], source_offset=row["source_offset"],
                         source_sha256=row["sha256"], atlas_role="atlas", atlas_sha256=digest(atlas))
    suffix = "characters"
    if individual_glyphs:
        suffix += "-with-glyphs"
        _, colors = preview_colors(font["bits_per_pixel"])
        for glyph, entry in zip(font["glyphs"], character_map["glyphs"]):
            image = glyph_png(glyph, colors)
            if image is None:
                entry["glyph_image"] = {"status": "zero_area"}
                continue
            role = f"glyph_{glyph['code']:03}"
            entry["glyph_image"] = {"role": role, "sha256": digest(image)}
            yield f"{prefix}-{role.replace('_', '-')}.png", image, role
    yield f"{prefix}-{suffix}.json", (json.dumps(character_map, indent=2) + "\n").encode("utf-8"), "character_map"


def sweep(archive, room_images=None, checkpoint_dir=None, *, resume_room_images=False,
          object_images=None, resume_object_images=False, room_masks=False,
          font_images=None, resume_font_images=False, individual_glyphs=False, inspection=None,
          analyze_costumes=True):
    if room_masks and room_images is None:
        raise ValueError("Room depth-mask export requires a room image directory")
    if individual_glyphs and font_images is None:
        raise ValueError("Individual glyph export requires a font image directory")
    report, data = inspect_archive(archive) if inspection is None else inspection
    if data is None or report["status"] != "success":
        raise ValueError("Archive inspection failed: " + json.dumps(report["diagnostics"]))
    out = {"schema": "mi2-asset-coverage/1", "sources": report["sources"],
           "scope": "archive decoded, not runtime reference verified", "rooms": [],
           "objects": [], "costumes": [], "fonts": [], "scripts": [], "sounds": []}
    if room_images is not None:
        room_images = Path(room_images)
        room_images.mkdir(parents=True, exist_ok=resume_room_images)
    if object_images is not None:
        object_images = Path(object_images)
        object_images.mkdir(parents=True, exist_ok=resume_object_images or object_images == room_images)
    if font_images is not None:
        font_images = Path(font_images)
        font_images.mkdir(parents=True, exist_ok=resume_font_images or font_images in (room_images, object_images))
    if checkpoint_dir is not None:
        checkpoint_dir = Path(checkpoint_dir)
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
    cycles_by_room = {r["id"]: r["palette_cycles"] for r in report["resources"]["rooms"]}
    for room in report["scene_inventory"]["rooms"]:
        rid, off, size = room["room_id"], room["room_offset"], room["room_size"]
        row = {"id": rid, "source_offset": off, "source_sha256": digest(data[off:off+size]),
               "masks": [], "palette_cycles": cycles_by_room[rid],
               "local_script_chunks": room["local_script_chunks"]}
        out["rooms"].append(row)
        pal = None
        try:
            bg = decode_room_background_indexed(data, room_offset=off, room_length=size,
                                                allow_transparency=True)
            pal = bg["initial_palette"]
            w, h = bg["width"], bg["height"]
            row.update(status="decoded_layer", width=w, height=h,
                       transparent_pixels=bg["alpha"].count(0),
                       transparent_strips=bg["transparent_strips"],
                       indexed_sha256=bg["pixel_indices_sha256"], alpha_sha256=bg["alpha_sha256"],
                       source=bg["source"], diagnostics=bg["diagnostics"])
            im = bg["source"]["im00_offset"]
            im_size = int.from_bytes(data[im+4:im+8], "big")
            for plane in chunks(data, im+8, im+im_size, str(archive)):
                if plane.tag.startswith("ZP"):
                    mr = {"tag": plane.tag, "source_offset": plane.offset}
                    try:
                        mask = _decode_zplane(data, plane, width=w, height=h)
                        mr.update(status="decoded", sha256=digest(mask))
                    except Exception as exc:
                        failure(mr, exc)
                    else:
                        if room_masks:
                            role = plane.tag.lower()
                            mr["export"] = export_media(room_images, f"room-{rid:03}-{role}.png",
                                                        encode_png(w, h, mask, rgba=False), role)
                    row["masks"].append(mr)
            if room_images is not None:
                rgba = b"".join(pal[i*3:i*3+3] + bytes([a]) for i,a in
                                zip(bg["indexed_pixels"], bg["alpha"]))
                png = encode_png(w,h,rgba,rgba=True)
                name = f"room-{rid:03}.png"
                result = export_media(room_images, name, png, "room_layer")
                if result["status"] == "verified":
                    row.update(png=name, png_sha256=result["sha256"])
                else:
                    row["png_export"] = result
        except Exception as exc:
            failure(row, exc)
        children = chunks(data, off+8, off+size, str(archive))
        cluts = [p for p in children if p.tag == "CLUT" and p.length == 776]
        trns = [p for p in children if p.tag == "TRNS" and p.length >= 9]
        if len(cluts) == 1:
            pal = data[cluts[0].offset+8:cluts[0].end]
        for obj in room["objects"]:
            image = obj["image"]
            ob = {"room": rid, "id": obj["object_id"], "states": [],
                  "verb_chunks": obj["code"]["verb_chunks"] if obj["code"] else [],
                  "status": "no_separate_images" if image is not None and not image["image_state_tags"]
                            else "present" if image is not None else "missing_image_record"}
            out["objects"].append(ob)
            if image is None:
                continue
            for tag in image["image_state_tags"]:
                st = {"tag": tag}
                try:
                    if pal is None or len(trns) != 1:
                        raise ValueError("Missing room CLUT or TRNS")
                    meta, png, masks = decode_object_state(data, obim_offset=image["source_offset"],
                        state_tag=tag, palette=pal, transparent_color=data[trns[0].offset+8])
                    st.update(status="decoded", source_offset=meta["source_offset"],
                              png_sha256=digest(png), masks={k:digest(v) for k,v in masks.items()})
                    if object_images is not None:
                        prefix = f"object-{rid:03}-{ob['id']:05}-{tag.lower()}"
                        st["exports"] = [export_media(object_images, f"{prefix}.png", png, tag.lower())]
                        for mask_tag, mask in sorted(masks.items()):
                            role = f"{tag.lower()}_{mask_tag.lower()}"
                            st["exports"].append(export_media(
                                object_images, f"{prefix}-{mask_tag.lower()}.png", mask, role))
                except Exception as exc:
                    failure(st, exc)
                ob["states"].append(st)
    for e in report["directory_links"]["entries"]:
        if e["status"] != "linked":
            continue
        directory = e["directory"]
        if directory not in ("DCOS","DCHR","DSCR","DSOU"):
            continue
        off, size = e["source_offset"], e["byte_length"]
        raw = data[off:off+size]
        row = {"id": e["id"], "source_room": e["room_id"], "source_offset": off,
               "source_length": size, "sha256": digest(raw)}
        key = {"DCOS":"costumes","DCHR":"fonts","DSCR":"scripts","DSOU":"sounds"}[directory]
        out[key].append(row)
        if directory == "DSOU":
            try:
                declared, renditions = sound_rendition_chunks(data, off, off + size)
                row.update(structural_status="parsed", sou_declared_payload_bytes=declared,
                           renditions=[{"tag": tag.decode("ascii", errors="replace"),
                                        "source_offset": start, "source_length": end - start,
                                        "sha256": digest(data[start:end])}
                                       for tag, start, end in renditions])
            except ValueError as exc:
                row.update(structural_status="failed", reason=str(exc))
        if directory in ("DSCR","DSOU"):
            row["status"] = "raw_resolved"
            continue
        try:
            if directory == "DCHR":
                f = decode_font(raw)
                gs = f["glyphs"]
                row.update({k: v for k, v in f.items() if k != "glyphs"}, status="decoded", glyphs=[dict(
                    {k:v for k,v in g.items() if k != "slots"}, slots_sha256=digest(g["slots"]))
                    for g in gs])
                if font_images is not None:
                    try:
                        row["exports"] = [export_media(font_images, name, payload, role)
                                          for name, payload, role in font_media(f, row, individual_glyphs)]
                    except ValueError as exc:
                        row["font_export"] = {}
                        failure(row["font_export"], exc)
            elif analyze_costumes:
                row.update(status="opened", sequences=checkpoint_costume(raw, checkpoint_dir))
            else:
                row["status"] = "raw_resolved"
        except Exception as exc:
            failure(row, exc)
    out["directory_summary"] = dict(Counter(e["directory"] + ":" + e["status"]
                                            for e in report["directory_links"]["entries"]))
    out["summary"] = {k:dict(Counter(r["status"] for r in out[k])) for k in
                      ("rooms","objects","costumes","fonts","scripts","sounds")}
    out["summary"]["room_masks"] = dict(Counter(m["status"] for r in out["rooms"] for m in r["masks"]))
    out["summary"]["object_states"] = dict(Counter(s["status"] for r in out["objects"] for s in r["states"]))
    out["summary"]["object_masks_decoded"] = sum(len(s.get("masks",{})) for r in out["objects"] for s in r["states"])
    out["summary"]["costume_directional_entries"] = dict(Counter(s["status"] for r in out["costumes"]
                                                           for s in r.get("sequences",[])))
    out["summary"]["costumes_with_direct_pose"] = sum(any(s["status"] == "direct_pose_supported" for s in r.get("sequences",[])) for r in out["costumes"])
    out["summary"]["costume_stateful_cold_start"] = dict(Counter(
        s["stateful"]["status"] for r in out["costumes"]
        for s in r.get("sequences", []) if "stateful" in s))
    out["summary"]["costumes_with_multitick_pose"] = sum(any(s.get("ticks",0) > 1 for s in r.get("sequences",[])) for r in out["costumes"])
    out["summary"]["glyph_references_decoded"] = sum(len(r.get("glyphs",[])) for r in out["fonts"])
    out["summary"]["sound_containers"] = dict(Counter(r["structural_status"] for r in out["sounds"]))
    out["summary"]["sound_renditions"] = dict(Counter(
        rendition["tag"] for r in out["sounds"] for rendition in r.get("renditions", [])))
    out["summary"]["palette_cycle_records"] = sum(len(r["palette_cycles"]) for r in out["rooms"])
    out["summary"]["rooms_with_palette_cycles"] = sum(bool(r["palette_cycles"]) for r in out["rooms"])
    out["summary"]["local_script_chunks"] = dict(Counter(
        script["tag"] for r in out["rooms"] for script in r["local_script_chunks"]))
    return out


def requested_exports(report, room_images, object_images, font_images, room_masks):
    if room_images is not None:
        for room in report["rooms"]:
            key = asset_key("room", room["id"])
            layer = {"role": "room_layer", "path": room["png"], "sha256": room["png_sha256"],
                     "status": "verified"} if "png" in room else None
            yield key, room_images, layer
            if room_masks:
                for mask in room["masks"]:
                    yield key, room_images, mask.get("export")
    if object_images is not None:
        for obj in report["objects"]:
            key = asset_key("object", obj["id"], obj["room"])
            for state in obj["states"]:
                for export in state.get("exports", [None]):
                    yield key, object_images, export
    if font_images is not None:
        for font in report["fonts"]:
            key = asset_key("font", font["id"])
            for export in font.get("exports", [None]):
                yield key, font_images, export


def make_media_manifest(exports, destination):
    root = destination.parent.resolve()
    entries = []
    failed = 0
    for key, directory, export in exports:
        if export is None or export["status"] != "verified":
            failed += 1
            continue
        prefix = directory.resolve().relative_to(root)
        entries.append({"key": key, "role": export["role"], "sha256": export["sha256"],
                        "path": (prefix / export["path"]).as_posix()})
    return {"schema": "scummbucket-media-input/1", "media": entries, "failed_exports": failed}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--room-images", type=Path)
    parser.add_argument("--resume-room-images", action="store_true",
                        help="Reuse existing room PNGs only when their checksums match")
    parser.add_argument("--room-depth-masks", action="store_true", help="Include room depth masks with room PNGs")
    parser.add_argument("--object-images", type=Path, help="Export object state and depth mask PNGs")
    parser.add_argument("--resume-object-images", action="store_true", help="Reuse matching object PNGs")
    parser.add_argument("--font-images", type=Path, help="Export font atlases and character maps")
    parser.add_argument("--resume-font-images", action="store_true", help="Reuse matching font assets")
    parser.add_argument("--font-glyph-images", action="store_true", help="Include individual glyph PNGs")
    parser.add_argument("--media-manifest", type=Path, help="Write a portable manifest of verified media files")
    parser.add_argument("--checkpoint-dir", type=Path, help="Reuse verified costume audit checkpoints")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("Report exists; refusing overwrite")
    if args.resume_room_images and args.room_images is None:
        parser.error("--resume-room-images requires --room-images")
    if args.resume_object_images and args.object_images is None:
        parser.error("--resume-object-images requires --object-images")
    if args.resume_font_images and args.font_images is None:
        parser.error("--resume-font-images requires --font-images")
    if args.font_glyph_images and args.font_images is None:
        parser.error("--font-glyph-images requires --font-images")
    if args.room_depth_masks and args.room_images is None:
        parser.error("--room-depth-masks requires --room-images")
    image_directories = (args.room_images, args.object_images, args.font_images)
    if args.media_manifest:
        if not any(image_directories):
            parser.error("--media-manifest requires a room, object or font output directory")
        if args.media_manifest.resolve() == args.output.resolve() or args.media_manifest.exists():
            parser.error("Media manifest path must be new and distinct from the report")
        root = args.media_manifest.parent.resolve()
        if any(path is not None and not path.resolve().is_relative_to(root)
               for path in image_directories):
            parser.error("Media output directories must be inside the manifest directory")
    result = sweep(args.archive, args.room_images, args.checkpoint_dir,
                   resume_room_images=args.resume_room_images, object_images=args.object_images,
                   resume_object_images=args.resume_object_images, room_masks=args.room_depth_masks,
                   font_images=args.font_images, resume_font_images=args.resume_font_images,
                   individual_glyphs=args.font_glyph_images)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result["summary"], indent=2))
    exports = list(requested_exports(result, *image_directories, args.room_depth_masks))
    if args.media_manifest:
        manifest = make_media_manifest(exports, args.media_manifest)
        manifest["sources"] = result["sources"]
        payload = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
        publish_file(args.media_manifest, BytesIO(payload), digest(payload))
    return 2 if any(export is None or export["status"] != "verified" for _, _, export in exports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
