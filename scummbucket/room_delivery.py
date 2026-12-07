"""Export native room PNGs and a portable room catalogue for a supported archive."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image

from .asset_catalogue import SCHEMA
from .asset_coverage import font_media
from .asset_media import confined_path, media_rows, publish_file
from .archive_v4 import V4Archive
from .game_archive import open_archive
from .object_images import ImageDecodeError
from .palette_probe import PaletteProbeError


def catalogue_renditions(archive, entry):
    """(renditions, recovery record or None) for one v4 sound.

    Strict parsing first. When it fails, the bounded-prefix recovery keeps only complete
    leading hardware chunks (for example MI1 sound 110, whose trailing chunk overruns the
    resource); each recovered rendition carries the method and the strict diagnostic, and the
    returned record goes into the catalogue's ``coverage.sound_recoveries``. A sound that
    neither reading accepts raises ValueError and stays a delivery failure.
    """
    try:
        return archive.sound_renditions(entry), None
    except ValueError as strict:
        renditions = archive.sound_renditions(entry, allow_bounded_prefix=True)
        return renditions, {"sound": entry["id"], "method": "bounded_direct_hardware_prefix",
                            "diagnostic": str(strict), "renditions": [row["tag"].strip() for row in renditions]}


def export_rooms(source, output, rooms=None, *, include_fonts=False, include_objects=False,
                 costume_manifest=None, include_sounds=False, progress=None):
    archive = open_archive(source)
    if (include_objects or costume_manifest or include_sounds) and not isinstance(archive, V4Archive):
        raise ValueError("This delivery path currently adds object and costume media for v4 archives")
    if not archive.rooms:
        raise ValueError("No rooms located in the source archive")
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    assets, failures = [], []
    object_states = object_masks = room_count = mask_count = 0

    def publish(name, payload, role):
        digest = sha256(payload).hexdigest()
        publish_file(output / name, BytesIO(payload), digest)
        return dict(role=role, path=name, sha256=digest)

    def image_media(prefix, layer, role):
        buffer = BytesIO()
        layer.save(buffer, "PNG")
        name = f"{prefix}-{role}-{sha256(buffer.getvalue()).hexdigest()}.png"
        return publish(name, buffer.getvalue(), role)

    ordered = sorted(archive.rooms if rooms is None else set(rooms))
    for position, room in enumerate(ordered):
        if progress is not None:
            progress(position, len(ordered))
        try:
            bg = archive.background(room)
            size = bg["width"], bg["height"]
            image = Image.frombytes("P", size, bg["indexed_pixels"])
            image.putpalette(bg["initial_palette"])
            rgba = image.convert("RGBA")
            rgba.putalpha(Image.frombytes("L", size, bg["alpha"]))
            media = [image_media(f"room-{room:03}", rgba, "room_layer")]
            for role, mask in bg.get("masks", {}).items():
                media.append(image_media(f"room-{room:03}", Image.frombytes("L", size, mask), role))
            metadata = {"id": room, "size": list(size),
                        "pixel_indices_sha256": sha256(bg["indexed_pixels"]).hexdigest()}
            if isinstance(archive, V4Archive):
                source_row, = [row for row in archive.entries if row["kind"] == "room" and row["id"] == room]
                metadata.update(source_sha256=source_row["sha256"], source=source_row, palette_cycles=bg["cycles"])
            assets.append({"key": f"room:{room}", "kind": "room", "references": [], "metadata": metadata,
                           "media": media})
            room_count += 1
            mask_count += len(media) - 1
        except (KeyError, ImageDecodeError, PaletteProbeError, ValueError, OSError) as exc:
            failures.append({"room": room, "reason": str(exc)})
            continue
        if include_objects:
            for number in archive.objects(room):
                key = f"object:{room}:{number}"
                metadata = {"id": number, "room": room}
                media = []
                try:
                    image = archive.object_image(room, number, bg["initial_palette"])
                    if image is not None:
                        source_entry, png, masks = image
                        metadata.update(source=source_entry, size=source_entry["size"],
                                        position=source_entry["position"])
                        media.append(publish(f"room-{room:03}-object-{number:03}.png", png, "im01"))
                        for role, mask in masks.items():
                            layer = Image.frombytes("L", tuple(source_entry["size"]), mask)
                            media.append(image_media(f"room-{room:03}-object-{number:03}", layer, f"im01_{role}"))
                        object_states += 1
                        object_masks += len(masks)
                        if source_entry["mask_error"]:
                            failures.append({"object": key, "reason": source_entry["mask_error"]})
                except (KeyError, ImageDecodeError, ValueError, OSError) as exc:
                    failures.append({"object": key, "reason": str(exc)})
                assets.append({"key": key, "kind": "object", "metadata": metadata, "media": media,
                               "references": [f"room:{room}"]})
    glyph_count = font_count = 0
    if include_fonts:
        for entry in archive.fonts():
            number = entry["id"]
            try:
                font = archive.font(entry)
                media = []
                for name, contents, role in font_media(font, dict(entry, source_offset=entry["offset"]), True):
                    digest = sha256(contents).hexdigest()
                    publish_file(output / name, BytesIO(contents), digest)
                    media.append(dict(role=role, path=name, sha256=digest))
                font_count += 1
                glyph_count += sum(row["role"].startswith("glyph_") for row in media)
                assets.append({"key": f"font:{number}", "kind": "font", "references": [],
                               "metadata": {"id": number, "font_height": font["font_height"],
                                            "bits_per_pixel": font["bits_per_pixel"], "source": entry},
                               "media": media})
            except (KeyError, OSError, ValueError) as exc:
                failures.append({"font": number, "reason": str(exc)})

    catalogue = {"schema": SCHEMA, "game": archive.game, "edition": archive.edition,
                 "sources": archive.sources, "assets": assets, "coverage": {"failures": failures}}
    if costume_manifest:
        manifest = json.loads(costume_manifest.read_bytes())
        root = costume_manifest.resolve().parent
        costumes = {}
        for row in archive.entries:
            if row["kind"] == "costume" and row["status"] == "located":
                key = f"costume:{row['id']}"
                costumes[key] = {"key": key, "kind": "costume", "references": [], "media": [],
                                 "metadata": {"id": row["id"], "source_offset": row["offset"],
                                              "source_length": row["size"], "sha256": row["sha256"],
                                              "source": row}}
        assets.extend(costumes.values())
        for ref in media_rows(manifest, catalogue):
            source_path = confined_path(root, ref["path"])
            filename = ref["sha256"] + source_path.suffix
            with source_path.open("rb") as stream:
                publish_file(output / filename, stream, ref["sha256"])
            costumes[ref["key"]]["media"].append(dict(role=ref["role"], path=filename, sha256=ref["sha256"]))
    if include_sounds:
        pending, recoveries = [], []
        catalogue["coverage"]["sound_recoveries"] = recoveries
        for entry in archive.entries:
            if entry["kind"] != "sound" or entry["status"] == "unused":
                continue
            metadata = dict(id=entry["id"], source=entry, renditions=[])
            if entry["status"] == "located":
                try:
                    # The native reader selects the first rendition of each hardware type.
                    renditions, recovery = catalogue_renditions(archive, entry)
                    if recovery:
                        recoveries.append(recovery)
                    available = {}
                    for rendition in renditions:
                        available.setdefault(rendition["hardware"], rendition)
                    metadata["renditions"] = list(available.values())
                    pending.extend(dict(sound=entry["id"], hardware=hardware, tag=rendition["tag"],
                                        capture_budget=None) for hardware, rendition in available.items())
                except ValueError as exc:
                    failures.append({"sound": entry["id"], "reason": str(exc)})
            assets.append({"key": f"sound:{entry['id']}", "kind": "sound", "references": [],
                           "metadata": metadata})
        checklist = {"schema": "scummbucket-audio-capture-checklist/1", "sources": archive.sources,
                     "pending": pending}
        data = json.dumps(checklist, indent=2).encode("utf-8")
        publish("audio-checklist.json", data, "audio_checklist")
    payload = (json.dumps(catalogue, indent=2, sort_keys=True) + "\n").encode()
    publish_file(output / "catalogue.json", BytesIO(payload), sha256(payload).hexdigest())
    return {"exported": room_count, "masks": mask_count, "fonts": font_count,
            "glyphs": glyph_count, "object_states": object_states, "object_masks": object_masks, "failures": failures,
            "sound_recoveries": catalogue["coverage"].get("sound_recoveries", [])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--room", type=int, action="append")
    parser.add_argument("--fonts", action="store_true", help="Also export bitmap fonts and glyph PNGs")
    parser.add_argument("--objects", action="store_true", help="Also export v4 objects and masks")
    parser.add_argument("--costume-media", type=Path, help="Link v4 costume batch media")
    parser.add_argument("--sounds", action="store_true", help="Also catalogue v4 sound renditions")
    args = parser.parse_args()
    try:
        result = export_rooms(args.archive, args.output, args.room, include_fonts=args.fonts, include_objects=args.objects,
                              costume_manifest=args.costume_media, include_sounds=args.sounds)
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"Room export failed: {exc}\n")
    print(json.dumps(result, indent=2))
    return 2 if result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
