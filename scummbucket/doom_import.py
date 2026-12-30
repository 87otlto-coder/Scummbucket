"""Build a Workbench library from a Doom WAD (no Tk in here). The reading is in ``doom_wad``.

A WAD has no rooms. Full-screen pictures, such as the title screen, become rooms, so they can be a scene's background. Sprites, flats,
wall patches, wall textures and other pictures become objects without a room. Letter and digit sets become fonts (``doom_fonts``). Asset numbers are positions in the WAD's directory; wall
textures are numbered from ``FIRST_TEXTURE`` in the order of their list.
"""

from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageOps

from . import doom_fonts, doom_names as names
from .asset_catalogue import SCHEMA, asset_key, validate_catalogue
from .doom_animation import GAME_NOTE, NOTE, Sequence, Shown, game_sequences, milliseconds, package, sequences, views_by_frame
from .doom_exe import actions, find_program, read_program
from .doom_names import label
from .doom_opl import decode_instruments
from .doom_wad import SCREEN, TITLES, Wad, WadError, decode, decode_palettes, sprite_views, summary, textures
from .extraction import _write_new_verified
from .font_package import encode
from .music import pcm_wave

SOUND_ROLE = "audio_dmx"
PACKAGE_ROLE = "font_package"
VERSION = 3                 # part of the library's key: raise it when an import gives a different library, so that old ones are built again
FIRST_TEXTURE = 1_000_000
PALETTE_NOTE = "the WAD's first PLAYPAL palette, baked into the decoded image"
GROUPS = {"sprite": "Other sprites", "flat": "Floors and ceilings", "patch": "Wall patches (parts of walls)",
          "texture": "Other walls", "music": "Music", "picture": "Other pictures"}
LIST = (names.PLAYER, names.MONSTERS, names.HAND, names.PICKUPS, names.AMMO, names.HEALTH, names.POWERS, names.KEYS, names.SHOTS,
        names.EFFECTS, names.LIGHTS, names.DECOR, names.GORE, GROUPS["sprite"], "Moving walls", "Moving floors", "Switches", "Doors")
KINDS = ("room", "sprite", "sound", "music", "texture", "flat", "patch", "picture", "font")
# What the place in the WAD says about an entry whose code is not known.
KIND_CLASSES = {"sound": "sound_effect", "music": "music", "flat": "surface_texture", "texture": "surface_texture", "patch": "surface_texture"}
NAMED = "Name and type suggested from the entry's code: ScummBucket's own list of what Doom's codes show"
PROGRAM = "ARCHIVE DECODED: order and timing of the animations from the state table in the owner's own game program"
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
    "font": ("ARCHIVE DECODED characters, one picture each; which character a picture shows is suggested from its code. "
             "The WAD has no font format: ScummBucket gathers the set"),
}


def is_doom(game):
    return game in TITLES


def open_game(source):
    """The WAD in ``source`` with the game program beside it, when there is one: ``wad.program`` and ``wad.program_problem``."""
    wad = Wad.open(source)
    wad.program = wad.program_problem = None
    try:
        found = find_program(source, wad.game)
        if found:
            data, name = found
            wad.sources.append({"label": name, "size": len(data), "sha256": sha256(data).hexdigest()})
            wad.program = read_program(data, name)
    except (OSError, WadError) as exc:
        wad.program_problem = str(exc)
    return wad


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


def place_in_lists(game, asset):
    """Where Explore lists an asset: the player and the monsters first, single wall parts and digits last; the WAD's order inside a group."""
    metadata = asset["metadata"]
    kind = metadata.get("group", asset["kind"])
    known = label(game, kind, metadata["name"])
    group = known.group if known and known.group else GROUPS.get(kind)
    rank = LIST.index(group) if group in LIST else len(LIST) + KINDS.index(kind)
    return rank * 10_000_000 + metadata["id"]


def build_library(wad, library, report=lambda done, total: None):
    """Decode ``wad`` into the new folder ``library`` with its ``catalogue.json``. Returns the entries that failed.

    With ``wad.program`` (``open_game``) the animations are the game's own; without it they are previews in letter order."""
    program, wad_problem = getattr(wad, "program", None), getattr(wad, "program_problem", None)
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

    assets, results, sprites, colours, surfaces, bank = [], [], defaultdict(list), {}, {}, None
    pictures = []
    for lump in wad.lumps:
        if lump.kind == "adlib_bank":
            try:
                payload = wad.read(lump)
                decode_instruments(payload)
            except WadError:
                continue        # the walk below reports it
            part = publish(payload, ".op2", "bank", "instruments")
            bank = {"file": part["path"], "sha256": part["sha256"]}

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
                              "sequences": 1, "notes": value.notes, "skipped_events": value.skipped}],
                    **({"adlib_bank": bank} if bank else {})}, [part])
            elif lump.kind in ("wall_textures", "patch_names", "adlib_bank"):
                pass            # wall textures are made below, once every patch is known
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
                    if lump.kind == "picture":
                        pictures.append((lump, value))
                    if lump.kind == "flat":
                        surfaces[False, lump.name] = lump, value, assets[-1]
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
            surfaces[True, lump.name] = lump, picture, assets[-1]
    unbuilt_fonts = []
    for row, glyphs in doom_fonts.collect(pictures):
        number = min(glyph.lump.index for glyph in glyphs)
        try:
            font = doom_fonts.build(row, glyphs)
            packed = encode(doom_fonts.package(row, font, game=wad.game, edition=wad.edition, number=number, palette=palette))
        except ValueError as exc:
            unbuilt_fonts.append(f"{row.code}: {exc}")      # its characters stay single pictures
            continue
        sheet, boxes = doom_fonts.atlas(glyphs, palette)
        inside = {asset_key("object", glyph.lump.index) for glyph in glyphs}
        assets[:] = [asset for asset in assets if asset["key"] not in inside]
        add("font", number, {
            "name": row.code, "status": "decoded", "font_height": font["font_height"], "bits_per_pixel": font["bits_per_pixel"],
            "palette": PALETTE_NOTE, "palette_sha256": palette_sha256,
            "glyphs": [{"code": glyph.code, "character": glyph.character, "name": glyph.lump.name, "atlas_box": box,
                        **pictured(glyph.lump, glyph.picture)} for glyph, box in zip(glyphs, boxes)],
        }, [publish(sheet, ".png", "atlas"), publish(packed, ".sbfont.json", PACKAGE_ROLE, "fonts")])
    # An animation package names a room of its library, and only full-screen pictures are rooms here.
    rooms = [asset["metadata"] for asset in assets if asset["kind"] == "room"]
    room = next((row for row in rooms if row["name"] == "TITLEPIC"), rooms[0] if rooms else None)
    encoded = {}

    def png_of(lump, picture, mirrored):
        if (lump.index, mirrored) not in encoded:
            encoded[lump.index, mirrored] = png(picture, palette, mirrored)
        return encoded[lump.index, mirrored]

    def animated(moving, name, note, **more):
        """The metadata and the media of an object's animations."""
        groups = defaultdict(list)
        for sequence in moving:
            groups[sequence.group].append(sequence.role)
        chosen = {}
        for kind, group in (("Walking", "Walk"), ("Idle", "Stand")):
            if roles := groups.get(group):
                chosen[kind] = next((role for role in roles if role.endswith("_a7")), roles[0])
        return {"bundle_origin_note": note,
                "bundle_labels": {row.role: f"{row.group} · {row.title}" for row in moving},
                "bundle_titles": {row.role: row.title for row in moving},
                "bundle_groups": [{"name": group, "roles": roles} for group, roles in groups.items()],
                "bundle_order": [row.role for row in moving], "bundle_loops": [row.role for row in moving if row.loop],
                "bundle_actions": chosen}, [
            publish(package(row, name=name, png_of=png_of, sources=wad.sources, room=room, note=note, **more), ".zip", row.role) for row in moving]

    own = actions(program) if program else {}
    found = {(name, *view): row for name, frames in sprites.items() for view, row in views_by_frame(frames).items()}
    unbuilt = []
    for name, frames in sprites.items():
        if not frames:
            continue
        frames.sort(key=lambda row: row[2][0])
        moving = []
        if room and program:
            moving, missing = game_sequences(own.get(name, ()), found)
            unbuilt.extend(f"{name}: {row}" for row in missing)
        elif room:
            moving = sequences(frames)
        facts, packages = animated(moving, name, GAME_NOTE if program else NOTE)
        add("object", min(lump.index for lump, _, _ in frames), {
            "name": name, "group": "sprite", "status": "decoded", "palette": PALETTE_NOTE, "palette_sha256": palette_sha256,
            "states": [{"tag": view_role(views[0]), "status": "decoded", "label": view_label(views),
                        "views": [list(view) for view in views], **pictured(lump, picture)} for lump, picture, views in frames],
            **facts,
        }, [*(publish(png_of(lump, picture, False), ".png", view_role(views[0])) for lump, picture, views in frames), *packages])
        encoded.clear()
    for cycle in program.cycles if room and program else ():
        names = [name for texture, name in surfaces if texture == cycle.texture]        # in the WAD's order, as the game counts them
        if cycle.first not in names or cycle.last not in names:
            continue            # another edition's floor: Doom's table names them all
        names = names[names.index(cycle.first):names.index(cycle.last) + 1]
        if len(names) < 2:
            unbuilt.append(f"{cycle.first} to {cycle.last}: the pictures are not in order")
            continue
        lengths = milliseconds([cycle.tics] * len(names))
        rows = [Shown(*surfaces[cycle.texture, name][:2], False, ms) for name, ms in zip(names, lengths)]
        sequence = Sequence("bundle_moving_a0", "Moving", f"{len(names)} pictures", True, rows)
        facts, packages = animated([sequence], cycle.first, GAME_NOTE, kind="doom-surface")
        for name in names:
            asset = surfaces[cycle.texture, name][2]
            asset["metadata"].update(facts)
            asset["media"].extend(packages)
        encoded.clear()
    for asset in assets:
        asset["metadata"]["list_order"] = place_in_lists(wad.game, asset)
    counts, problems = summary(results)
    catalogue = {"schema": SCHEMA, "game": wad.game, "edition": wad.edition, "sources": wad.sources,
                 "assets": sorted(assets, key=lambda asset: asset["key"]),
                 "coverage": {"entries": len(wad.lumps), "recognised_edition": wad.recognised, "counts": counts, "colours": colours,
                              "sprite_animations": ("not built: the WAD has no full-screen picture to tie them to" if not room else
                                                    f"the game's own, from {program.source['label']}" if program else
                                                    "authored previews: no DOOM.EXE or DOOM2.EXE beside the WAD" if not wad_problem else
                                                    f"authored previews: {wad_problem}"),
                              "animations_not_built": unbuilt, "fonts_not_built": unbuilt_fonts,
                              "adlib_instruments": "stored" if bank else "none: the WAD has no readable GENMIDI",
                              "problems": problems}}
    validate_catalogue(catalogue)
    _write_new_verified(library / "catalogue.json", (json.dumps(catalogue, indent=1) + "\n").encode("utf-8"))
    report(len(wad.lumps), len(wad.lumps))
    return [row for row in problems if row["status"] == "failed"]


def overlay_rows(catalogue):
    """Names, types, groups and evidence for Explore. Everything that comes from a code's meaning is only a suggestion."""
    rows = []
    for asset in catalogue["assets"]:
        metadata = asset["metadata"]
        kind, code = metadata.get("group", asset["kind"]), metadata["name"]
        known = label(catalogue["game"], kind, code)
        evidence = [EVIDENCE[kind]] + ([NAMED] if known else [])
        moving = metadata.get("bundle_origin_note") == GAME_NOTE and metadata.get("bundle_order")
        if moving:
            evidence.append(PROGRAM)
        group = known.group if known and known.group else GROUPS.get(kind)
        row = {"game": catalogue["game"], "edition": catalogue["edition"], "key": asset["key"],
               "display_name": f"{known.name} · {code}" if known else code,
               "classification": (known and known.classification) or KIND_CLASSES.get(kind, "unclassified"), "verification": "suggested",
               "tags": ["full-screen picture"] if kind == "room" else [], "evidence": evidence}
        if kind == "font":
            row["description"] = (f"{len(metadata['glyphs'])} characters: " + " ".join(glyph["character"] for glyph in metadata["glyphs"])
                                  + ". Use in Create writes text with them.")
        if group and kind not in ("room", "font"):
            row["asset_group"] = {"id": "doom:" + "-".join(group.lower().split()), "name": group, "verification": "suggested",
                                  "evidence": evidence}
        if kind == "sprite":
            row["description"] = f"{len(metadata['states'])} stored pictures. " + (
                "The animations play in the game's own order and speed." if moving else
                "The order and timing of the animation are in the game program, not in the WAD, so the moving previews are AUTHORED: "
                "letter order, steady speed." if metadata.get("bundle_order") else "")
        elif metadata.get("single_patch_moved_down"):
            row["description"] = ("One patch is placed lower than the top. The original game ignores that where a column has a "
                                  "single patch, so it can look different there.")
        rows.append(row)
    return rows
