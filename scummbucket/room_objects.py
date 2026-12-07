"""Room object inventory for the Workbench: what each room's objects are and where they sit.

Everything here is decoded from the original archive (ARCHIVE DECODED): object names, positions,
sizes, image-state counts, action (verb) tables, parent links and the index's initial state.
Which states scripts select at runtime is NOT established here.
"""

from collections import Counter
from pathlib import Path

from .archive_v4 import V4Archive
from .inspector import chunks
from .object_relationship_audit import audit_archive, audit_v5, payload

SCHEMA = "scummbucket-room-objects/1"
FILENAME = "room-objects.json"

ROLES = {
    "object": ("interactive_scenery", "object with image"),
    "scenery": ("room_variant_component", "scenery piece"),
    "click_area": ("interactive_scenery", "click area"),
    "hotspot": ("interactive_scenery", "script hotspot"),
    "helper": ("unclassified", "helper"),
}


RUNTIME_TEXT = " (amount shown in game)"


def readable_name(text):
    """Drop '@' rename padding; MI1 marks text the game fills in at runtime with '#' runs
    ('##### pieces of eight' shows the amount Guybrush carries)."""
    if not text:
        return None
    text = text.rstrip("@").strip()
    if "#" in text:
        text = " ".join(part for part in text.split() if part.strip("#")) + RUNTIME_TEXT
    return text.strip() or None


def clean_name(raw):
    """Object names reserve rename space with '@'; drop it and surrounding blanks."""
    return readable_name(raw.split(b"\0")[0].decode("latin-1"))


def decode_room_names(index, key):
    """RNAM (v5) or RN (v4) table: room byte plus nine bytes XOR 0xFF, 0-terminated."""
    data = bytes(byte ^ key for byte in index) if key else index
    if data[:4] == b"RNAM":
        body = data[8:int.from_bytes(data[4:8], "big")]
    elif data[4:6] == b"RN":
        body = data[6:int.from_bytes(data[:4], "little")]
    else:
        return {}
    names, cursor = {}, 0
    while cursor + 10 <= len(body) and body[cursor]:
        raw = bytes(byte ^ 0xFF for byte in body[cursor + 1:cursor + 10])
        names[body[cursor]] = raw.split(b"\0")[0].decode("ascii", "replace")
        cursor += 10
    return names


def role(has_image, name, verbs, size=None):
    """Decoded role. An unnamed, actionless object with a box is a hotspot scripts test directly
    (room 31's drawer grid, room 32's drawer click areas, room 108's copy-protection regions)."""
    interactive = bool(name or verbs)
    if has_image:
        return "object" if interactive else "scenery"
    if interactive:
        return "click_area"
    return "hotspot" if size and size[0] > 0 and size[1] > 0 else "helper"


def _v5_code_details(data, code):
    """Name and verb ids from one OBCD chunk."""
    start, size = code["offset"], code["size"]
    name, verbs = None, []
    for sub in chunks(data, start + 8, start + size, "OBCD"):
        if sub.tag == "OBNA":
            name = clean_name(data[sub.offset + 8:sub.end])
        elif sub.tag == "VERB":
            cursor = sub.offset + 8
            while cursor + 3 <= sub.end and data[cursor]:
                verbs.append(data[cursor])
                cursor += 3
    return name, sorted(set(verbs))


def _v4_code_details(raw, verb_entries):
    offset = raw[18] if len(raw) > 18 else 0
    name = clean_name(raw[offset:]) if 18 < offset < len(raw) else None
    return name, sorted({verb for verb, _ in verb_entries or ()}), raw[12] if len(raw) > 12 else 0


def _record(game_key, row, name, verbs, *, position, size, parent, states, has_image, walk=None):
    kind = role(has_image, name, verbs, size)
    initial = row.get("global_initial") or {}
    image = row.get("image") or [{}]
    return {
        "image_sha256": image[0].get("sha256") if has_image else None,
        "key": game_key, "room": row["room"], "object": row["object_id"], "name": name,
        "role": kind, "position": position, "size": size, "walk_position": walk, "parent": parent,
        "image_states": states, "has_image": has_image, "verbs": verbs,
        "initial_state": initial.get("state"), "initial_class": initial.get("object_class"),
    }


def object_inventory(archive, source=None):
    """Decode every room's objects from an opened V4Archive or V5Archive."""
    rows = []
    if isinstance(archive, V4Archive):
        audit = audit_archive(archive)
        index = next((data for member, data in archive.data.items() if member.upper().startswith("000")), b"")
        room_names = decode_room_names(index, 0)
        for row in audit["objects"]:
            if row.get("status") != "paired" or "position" not in row:
                continue
            raw = payload(archive, row["code"][0])
            name, verbs, parent = _v4_code_details(raw, row.get("verb_table", {}).get("entries"))
            has_image = row["bitmap_status"] == "decoded"
            rows.append(_record(f"object:{row['room']}:{row['object_id']}", row, name, verbs,
                                position=row["position"], size=row["geometry"], parent=parent,
                                states=1 if has_image else 0, has_image=has_image))
    else:
        report, data = archive.report, archive.data
        audit = audit_v5(report, data)
        index = _v5_index(source)
        room_names = decode_room_names(index, 0x69) if index else {}
        for row in audit["objects"]:
            if row.get("status") != "paired":
                continue
            code = row["code"][0]
            header = code["header"]
            name, verbs = _v5_code_details(data, code)
            has_image = row["bitmap_status"] != "empty"
            image = row["image"][0]["header"] if row.get("image") else {}
            rows.append(_record(f"object:{row['room']}:{row['object_id']}", row, name, verbs,
                                position=header["position"], size=header["geometry"],
                                parent=header["parent"], walk=header.get("walk_position"),
                                states=image.get("declared_image_count", 0) if has_image else 0,
                                has_image=has_image))
    if isinstance(archive, V4Archive):
        _flag_solid_v4(archive, rows)
    else:
        _flag_flat_fills(archive.report, archive.data, rows)
    rooms = {}
    for row in rows:
        room = rooms.setdefault(str(row["room"]), {"name": room_names.get(row["room"]), "objects": []})
        room["objects"].append(row)
    for room in rooms.values():
        room["objects"].sort(key=lambda item: item["object"])
        names = Counter(item["name"] for item in room["objects"] if item["name"])
        for item in room["objects"]:
            item["same_name_in_room"] = names[item["name"]] if item["name"] else 1
    return {"schema": SCHEMA, "game": archive.game, "edition": archive.edition,
            "sources": archive.sources, "rooms": rooms,
            "room_names": {str(number): name for number, name in sorted(room_names.items())},
            "summary": dict(Counter(row["role"] for row in rows), objects=len(rows))}


# An image whose visible pixels are (almost) one colour is a cover or patch rather than artwork:
# MI1 room 29's black covers, the 8x8 patches painted over taken items (dusty book, small key),
# the forest "path" blocks, and magenta placeholders such as MI1 object 897 (97 %).
SOLID_SHARE = 0.95


def _flag_solid_v4(archive, rows):
    """v4 object images are opaque rectangles; flag those that are almost one colour."""
    from io import BytesIO

    from PIL import Image

    palettes = {}
    for row in rows:
        if not row["has_image"]:
            continue
        room = row["room"]
        try:
            if room not in palettes:
                palettes[room] = archive.background(room)["initial_palette"]
            _, png, _ = archive.object_image(room, row["object"], palettes[room])
            image = Image.open(BytesIO(png)).convert("RGBA")
        except (KeyError, ValueError, OSError):
            continue
        pixels = image.get_flattened_data() if hasattr(image, "get_flattened_data") else image.getdata()
        visible = Counter(pixel for pixel in pixels if pixel[3])
        if visible and visible.most_common(1)[0][1] / sum(visible.values()) >= SOLID_SHARE:
            row["solid"] = True


def _flag_flat_fills(report, data, rows):
    """Mark images whose visible pixels are one colour the room background never uses.

    Woodtick's door and hatch (MI2 objects 41 and 42) are solid blocks of an otherwise unused
    palette entry, so they are likely placeholders or covering masks rather than artwork.
    """
    from .object_images import ImageDecodeError, decode_object_state_indexed
    from .scene_compile import decode_room_background_indexed

    by_room = {}
    for row in rows:
        if row["has_image"]:
            by_room.setdefault(row["room"], {})[row["object"]] = row
    for room in report["scene_inventory"]["rooms"]:
        wanted = by_room.get(room["room_id"])
        if not wanted:
            continue
        offset, size = room["room_offset"], room["room_size"]
        trns = [chunk for chunk in chunks(data, offset + 8, offset + size, "ROOM") if chunk.tag == "TRNS"]
        if not trns:
            continue
        transparent, background = data[trns[0].offset + 8], None
        for entry in room["objects"]:
            row = wanted.get(entry["object_id"])
            if row is None or not entry.get("image"):
                continue
            try:
                _, pixels, alpha, _ = decode_object_state_indexed(
                    data, obim_offset=entry["image"]["source_offset"], state_tag="IM01",
                    transparent_color=transparent)
            except (ValueError, ImageDecodeError):
                continue
            visible = Counter(value for value, shown in zip(pixels, alpha) if shown)
            if not visible:
                continue
            colour, count = visible.most_common(1)[0]
            share = count / sum(visible.values())
            if share >= SOLID_SHARE:
                row["solid"] = True
            if share < 0.9:
                continue
            if background is None:
                background = set(decode_room_background_indexed(
                    data, room_offset=offset, room_length=size, allow_transparency=True)["indexed_pixels"])
            if colour not in background:
                row["flat_fill"] = True


def _v5_index(source):
    if source is None:
        return b""
    from .music_labels import read_index
    try:
        return read_index(source)
    except (OSError, ValueError):
        return b""


def semantic_overlay(inventory):
    """Generated names and roles for the Workbench; curated semantics still take precedence."""
    assets = []
    for room_id, room in inventory["rooms"].items():
        where = f"room {room_id}" + (f" ({room['name']})" if room.get("name") else "")
        for item in room["objects"]:
            classification, tag = ROLES[item["role"]]
            label = item["name"] or {"scenery": f"Scenery piece {item['object']}",
                                     "hotspot": f"Hotspot {item['object']}"}.get(item["role"], f"Object {item['object']}")
            evidence = [f"ARCHIVE DECODED: object {item['object']} in {where}; "
                        f"{item['image_states']} image state(s), {len(item['verbs'])} action handler(s)"]
            tags = [tag] + (["has states"] if item["image_states"] > 1 else [])
            assets.append({"game": inventory["game"], "edition": inventory["edition"], "key": item["key"],
                           "classification": classification, "display_name": label, "tags": tags,
                           "verification": "suggested", "evidence": evidence})
    return {"schema": "scummbucket-semantic-overlay/1", "assets": assets}


def load_inventory(catalogue_path):
    import json

    path = Path(catalogue_path).with_name(FILENAME)
    try:
        document = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    if document.get("schema") != SCHEMA:
        return None
    # Roles are re-derived on load so refinements apply to existing imports without a rebuild.
    for room in document.get("rooms", {}).values():
        for item in room["objects"]:
            item["name"] = readable_name(item["name"])
            item["role"] = role(item["has_image"], item["name"], item["verbs"], item.get("size"))
    return document
