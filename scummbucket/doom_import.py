"""Build a Workbench library from a Doom WAD (no Tk in here). The reading is in ``doom_wad``.

A WAD has no rooms. Full-screen pictures, such as the title screen, become rooms, so they can be a scene's background. Sprites, flats,
wall patches, wall textures and other pictures become objects without a room. Asset numbers are positions in the WAD's directory; wall
textures are numbered from ``FIRST_TEXTURE`` in the order of their list.
"""

from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageOps

from .asset_catalogue import SCHEMA, asset_key, validate_catalogue
from .doom_animation import NOTE, package, sequences
from .doom_wad import SCREEN, TITLES, WadError, decode, decode_palettes, sprite_views, summary, textures
from .extraction import _write_new_verified
from .music import pcm_wave

SOUND_ROLE = "audio_dmx"
FIRST_TEXTURE = 1_000_000
PALETTE_NOTE = "the WAD's first PLAYPAL palette, baked into the decoded image"
GROUPS = {"sprite": "Sprites", "flat": "Floor and ceiling textures (flats)", "patch": "Wall patches",
          "texture": "Wall textures", "music": "Music",
          "picture": "Interface and other pictures"}
EVIDENCE = {
    "sprite": "ARCHIVE DECODED: lumps of this name between S_START and S_END; frame and view angle from the lump names",
    "flat": "ARCHIVE DECODED: lump between F_START and F_END",
    "patch": "ARCHIVE DECODED: lump between P_START and P_END",
    "picture": "ARCHIVE DECODED: lump outside the named ranges whose bytes are a valid picture",
    "room": "ARCHIVE DECODED: opaque picture that fills Doom's 320 × 200 screen. It is a picture, not a place in the game",
    "texture": ("ARCHIVE DECODED recipe and patches; ENGINE-SOURCE BACKED drawing of overlaps and overhangs; "
                "not compared with the running game"),
    "music": "ARCHIVE DECODED notes and timing; the instruments of a MIDI player are not the game's",
    "sound": "ARCHIVE DECODED: digital sound lump (name starts with DS)",
}


def is_doom(game):
    return game in TITLES


def png(picture, palette, mirrored=False):
    """The picture in ``palette`` as a PNG; transparent pixels are clear black."""
    size = picture.width, picture.height
    image = Image.frombytes("P", size, picture.pixels)
    image.putpalette(palette)
    image = image.convert("RGBA")
    if min(picture.alpha) == 0:
        mask = Image.frombytes("L", size, picture.alpha)
        image = Image.composite(image, Image.new("RGBA", size), mask)
    if mirrored:
        image = ImageOps.mirror(image)
    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def view_role(view):
    """The media role of one sprite view: ``im_f00_1`` is frame A seen from angle 1."""
    return f"im_f{view.frame:02}_{view.angle}"


def view_label(views):
    """'Frame A · angle 2 (mirrored: frame A · angle 8)' for the views one stored picture serves."""
    names = [f"Frame {chr(ord('A') + view.frame)} · " + (f"angle {view.angle}" if view.angle else "all angles") for view in views]
    return names[0] + (f" (mirrored: {names[1][0].lower() + names[1][1:]})" if len(names) > 1 else "")


def build_library(wad, library, report=lambda done, total: None):
    """Decode ``wad`` into the new folder ``library`` with its ``catalogue.json``. Returns the entries that failed."""
    library = Path(library)
    library.mkdir(parents=True)
    palette = decode_palettes(wad.only("PLAYPAL"))[0]       # without it no picture has colours, so the import stops here
    palette_sha256 = sha256(palette).hexdigest()
    written = set()

    def publish(payload, suffix, role, folder=None):
        digest = sha256(payload).hexdigest()
        name = f"{folder}/{digest}{suffix}" if folder else f"{digest}{suffix}"
        if name not in written:
            (library / name).parent.mkdir(exist_ok=True)
            _write_new_verified(library / name, payload)
            written.add(name)
        return {"role": role, "path": name, "sha256": digest}

    def source(lump):
        return {"lump": lump.name, "index": lump.index, "source_offset": lump.offset, "source_length": lump.size,
                "sha256": sha256(wad.read(lump)).hexdigest()}

    def pictured(lump, picture):
        return {**source(lump), "size": [picture.width, picture.height], "origin": [picture.left, picture.top]}

    assets, results, sprites, colours = [], [], defaultdict(list), {}

    def add(kind, number, metadata, media):
        assets.append({"key": asset_key(kind, number), "kind": kind, "references": [], "metadata": {"id": number, **metadata},
                       "media": media})

    for result in decode(wad):
        lump, value = result.lump, result.value
        if lump.index % 50 == 0:
            report(lump.index, len(wad.lumps))
        if result.status == "decoded":
            if lump.kind in ("palette", "colormap"):
                colours[lump.kind] = {**source(lump), "count": len(value)}
            elif lump.kind == "sound":
                add("sound", lump.index, {
                    "name": lump.name, "source": source(lump), "sample_rate": value.rate, "samples": len(value.samples),
                    "trailing_bytes": value.trailing, "status": "decoded",
                }, [publish(pcm_wave(value.samples, value.rate), ".wav", SOUND_ROLE)])
            elif lump.kind == "music":
                part = publish(value.midi, ".mid", f"midi_{value.tag.lower()}", "midi")
                add("sound", lump.index, {
                    "name": lump.name, "group": "music", "source": source(lump), "status": "decoded",
                    "midi": [{"tag": value.tag, "file": Path(part["path"]).name, "duration_seconds": round(value.seconds, 3),
                              "sequences": 1, "notes": value.notes, "skipped_events": value.skipped}]}, [part])
            elif lump.kind in ("wall_textures", "patch_names"):
                pass            # used below, once every patch is known
            elif lump.kind == "sprite":
                try:
                    name, views = sprite_views(lump.name)
                except WadError as exc:
                    result = result._replace(status="failed", reason=str(exc))
                else:
                    if any(view_role(views[0]) == view_role(other[0]) for _, _, other in sprites[name]):
                        result = result._replace(status="failed", reason="this sprite frame and angle is already stored in an earlier lump")
                    else:
                        sprites[name].append((lump, value, views))
            else:
                full = lump.kind == "picture" and (value.width, value.height) == SCREEN and min(value.alpha) == 255
                facts = {"name": lump.name, "size": [value.width, value.height], "origin": [value.left, value.top],
                         "pixel_indices_sha256": sha256(value.pixels).hexdigest(), "source": source(lump), "status": "decoded",
                         "palette": PALETTE_NOTE, "palette_sha256": palette_sha256}
                payload = png(value, palette)
                if full:
                    add("room", lump.index, {**facts, "source_sha256": facts["source"]["sha256"]}, [publish(payload, ".png", "room_layer")])
                else:
                    add("object", lump.index, {**facts, "group": lump.kind}, [publish(payload, ".png", "im01")])
        results.append(result)
    for number, result in enumerate(textures(wad, results), FIRST_TEXTURE):
        lump, value = result.lump, result.value
        results.append(result)
        if result.status == "decoded":
            picture = value.picture
            add("object", number, {
                "name": lump.name, "group": "texture", "size": [picture.width, picture.height], "patches": value.patches,
                "recipe_list": wad.lumps[lump.index].name, "status": "decoded", "palette": PALETTE_NOTE,
                "palette_sha256": palette_sha256, "single_patch_moved_down": value.uneven, "columns_without_patch": value.bare,
                "source": source(wad.lumps[lump.index]),
            }, [publish(png(picture, palette), ".png", "im01")])
    # An animation package names a room of its library, and only full-screen pictures are rooms here.
    rooms = [asset["metadata"] for asset in assets if asset["kind"] == "room"]
    room = next((row for row in rooms if row["name"] == "TITLEPIC"), rooms[0] if rooms else None)
    encoded = {}

    def png_of(lump, picture, mirrored):
        if (lump.index, mirrored) not in encoded:
            encoded[lump.index, mirrored] = png(picture, palette, mirrored)
        return encoded[lump.index, mirrored]

    for name, frames in sprites.items():
        if not frames:
            continue
        frames.sort(key=lambda row: row[2][0])
        moving = sequences(frames) if room else []
        groups = defaultdict(list)
        for sequence in moving:
            groups[sequence.group].append(sequence.role)
        add("object", min(lump.index for lump, _, _ in frames), {
            "name": name, "group": "sprite", "status": "decoded", "palette": PALETTE_NOTE, "palette_sha256": palette_sha256,
            "states": [{"tag": view_role(views[0]), "status": "decoded", "label": view_label(views),
                        "views": [list(view) for view in views], **pictured(lump, picture)} for lump, picture, views in frames],
            "bundle_origin_note": NOTE,
            "bundle_labels": {row.role: f"{row.group} · {row.title}" for row in moving},
            "bundle_titles": {row.role: row.title for row in moving},
            "bundle_groups": [{"name": group, "roles": roles} for group, roles in groups.items()],
            "bundle_order": [row.role for row in moving], "bundle_loops": [row.role for row in moving if row.loop],
        }, [*(publish(png_of(lump, picture, False), ".png", view_role(views[0])) for lump, picture, views in frames),
            *(publish(package(row, name=name, png_of=png_of, sources=wad.sources, room=room), ".zip", row.role) for row in moving)])
        encoded.clear()
    counts, problems = summary(results)
    catalogue = {"schema": SCHEMA, "game": wad.game, "edition": wad.edition, "sources": wad.sources,
                 "assets": sorted(assets, key=lambda asset: asset["key"]),
                 "coverage": {"entries": len(wad.lumps), "recognised_edition": wad.recognised, "counts": counts, "colours": colours,
                              "sprite_animations": "built" if room else "not built: the WAD has no full-screen picture to tie them to",
                              "problems": problems}}
    validate_catalogue(catalogue)
    _write_new_verified(library / "catalogue.json", (json.dumps(catalogue, indent=1) + "\n").encode("utf-8"))
    report(len(wad.lumps), len(wad.lumps))
    return [row for row in problems if row["status"] == "failed"]


def overlay_rows(catalogue):
    """Names, groups and evidence for Explore, from the lump names. Nothing says what a picture shows."""
    rows = []
    for asset in catalogue["assets"]:
        metadata = asset["metadata"]
        kind = metadata.get("group", asset["kind"])
        evidence = [EVIDENCE[kind]]
        row = {"game": catalogue["game"], "edition": catalogue["edition"], "key": asset["key"], "display_name": metadata["name"],
               "classification": {"sound": "sound_effect", "music": "music"}.get(kind, "unclassified"), "verification": "suggested",
               "tags": ["full-screen picture"] if kind == "room" else [], "evidence": evidence}
        if kind in GROUPS:
            row["asset_group"] = {"id": f"doom:{kind}", "name": GROUPS[kind], "verification": "suggested", "evidence": evidence}
        if kind == "sprite":
            row["description"] = (f"{len(metadata['states'])} stored pictures. The order and timing of the animation are in the game "
                                  "program, not in the WAD, so the moving previews are AUTHORED: letter order, steady speed.")
        elif metadata.get("single_patch_moved_down"):
            row["description"] = ("One patch is placed lower than the top. The original game ignores that where a column has a "
                                  "single patch, so it can look different there.")
        rows.append(row)
    return rows
