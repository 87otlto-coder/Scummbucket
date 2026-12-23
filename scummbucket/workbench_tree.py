"""Explore tree layout: plain asset rows grouped by character, by room, or by object role.

Pure functions so the grouping can be tested without Tk. A node is (iid, parent, text, open).
"""

import re
from collections import defaultdict

VIEWS = ("By type", "By room")

ROLE_GROUPS = {"click_area": "Click areas", "hotspot": "Script hotspots", "scenery": "Scenery pieces",
               "helper": "Helpers"}
ROLE_ORDER = ("object", "scenery", "click_area", "hotspot", "helper")


def object_index(inventory):
    """Map catalogue object key -> (room id, room name, inventory row)."""
    index = {}
    for room_id, room in (inventory or {}).get("rooms", {}).items():
        for row in room["objects"]:
            index[row["key"]] = (int(room_id), room.get("name"), row)
    return index


def room_label(room_id, name):
    return f"Room {room_id}" + (f" · {name}" if name else "")


def _room_of(asset_id, record, objects):
    if asset_id.key in objects:
        return objects[asset_id.key][0]
    if record["kind"] == "room":
        return record["metadata"].get("id")
    return None


SORTS = ("Default", "Name", "Type", "Room")


def _name_key(text):
    text = text.removeprefix("★ ")
    return tuple((0, int(part)) if part.isdecimal() else (1, part.casefold())
                 for part in re.split(r"(\d+)", text))


def sort_rows(rows, mode, inventory=None, sound_rooms=None):
    """Order ``(asset_id, record, text)`` rows for the Explore tree.

    Default keeps the incoming (natural key) order; Name sorts by the shown name, Type by asset kind
    then name, Room by the room each asset belongs to (rooms without a tie last). Sorting is stable,
    so the By room view's own grouping still applies on top."""
    rows = list(rows)
    if mode == "Name":
        return sorted(rows, key=lambda row: _name_key(row[2]))
    if mode == "Type":
        return sorted(rows, key=lambda row: (row[1]["kind"], _name_key(row[2])))
    if mode == "Room":
        objects = object_index(inventory)

        def room(row):
            asset_id, record, _ = row
            found = _room_of(asset_id, record, objects)
            if found is None:
                found = record["metadata"].get("source_room")
            if found is None and record["kind"] == "sound" and sound_rooms:
                found = min(sound_rooms.get(record["metadata"].get("id"), ()), default=None)
            return found

        return sorted(rows, key=lambda row: ((found := room(row)) is None, found or 0, _name_key(row[2])))
    return rows


def layout(rows, inventory, view, *, character_group, sound_rooms=None):
    """Return tree nodes for `rows` = [(asset_id, record, text)] in their sorted order.

    `character_group(asset_id, record)` gives (iid, label) or None: the group of any kind of asset.
    `sound_rooms` maps a sound id to the rooms whose scripts start it; in the By room view each such
    room also lists the sound under "Sounds started here" (row iid ``asset:<key>@room:<id>``).
    """
    objects = object_index(inventory)
    room_names = {int(room_id): name for room_id, name in (inventory or {}).get("room_names", {}).items()}
    room_names.update({int(room_id): room.get("name")
                       for room_id, room in (inventory or {}).get("rooms", {}).items() if room.get("name")})
    nodes, made = [], set()

    def node(iid, parent, text, open_=False):
        if iid not in made:
            made.add(iid)
            nodes.append((iid, parent, text, open_))
        return iid

    def room_node(room_id):
        return node(f"room-group:{room_id}", "", room_label(room_id, room_names.get(room_id)))

    # Same-named objects in a room collapse under one "name ×n" row.
    duplicates = defaultdict(list)
    for asset_id, record, _ in rows:
        if asset_id.key in objects:
            room_id, _, row = objects[asset_id.key]
            if row["name"] and row["same_name_in_room"] > 1:
                duplicates[room_id, row["role"], row["name"]].append(asset_id.key)

    ordered = [(*row, None) for row in rows]
    if view == "By room":
        for asset_id, record, text in rows:
            if record["kind"] == "sound" and sound_rooms:
                for room_id in sound_rooms.get(record["metadata"].get("id"), ()):
                    ordered.append((asset_id, record, text, room_id))

        def room_of(item):
            return item[3] if item[3] is not None else _room_of(item[0], item[1], objects)

        ordered = sorted(ordered, key=lambda item: (
            room_of(item) is None,
            room_of(item) or 0,
            item[1]["kind"] != "room",
            item[3] is not None,
            ROLE_ORDER.index(objects[item[0].key][2]["role"]) if item[0].key in objects else -1))
    for asset_id, record, text, alias_room in ordered:
        parent = ""
        if alias_room is not None:
            parent = node(f"{room_node(alias_room)}/sounds", room_node(alias_room), "Sounds started here")
            nodes.append((f"asset:{asset_id.key}@room:{alias_room}", parent, text, False))
            continue
        if asset_id.key in objects:
            room_id, _, row = objects[asset_id.key]
            parent = room_node(room_id)
            if row["role"] in ROLE_GROUPS:
                parent = node(f"{parent}/{row['role']}", parent, ROLE_GROUPS[row["role"]])
            same = duplicates.get((room_id, row["role"], row["name"]))
            if same and len(same) > 1:
                parent = node(f"{parent}/name:{row['name']}", parent, f"{row['name']} ×{len(same)}")
        elif view == "By room":
            room_id = _room_of(asset_id, record, objects)
            stored = record["metadata"].get("source_room")
            if room_id is not None:
                parent = room_node(room_id)
            elif stored is not None and record["kind"] in ("costume", "sound", "font"):
                parent = node(f"room-group:{stored}/stored", room_node(stored), "Stored with this room")
            else:
                parent = node("room-group:none", "", "Not tied to a room")
        else:
            group = character_group(asset_id, record)
            if group:
                parent = node(group[0], "", group[1], True)
        if view == "By room" and record["kind"] == "room":
            text = "Background · " + text
        nodes.append(("asset:" + asset_id.key, parent, text, False))
    # Groups are created just before their first row, so tree order follows `ordered`.
    return nodes


def state_number(role):
    """Image state of an object role. Tags count in hexadecimal: 'im0a' is state 10, 'im10' is 16."""
    if not role.startswith("im") or len(role) < 4:
        return None
    try:
        return int(role[2:4], 16)
    except ValueError:
        return None


def state_label(role):
    """'im02' -> 'State 2'; 'im02_zp01' -> 'State 2 · depth mask 1'; None for other roles."""
    state = state_number(role)
    if state is None:
        return None
    if role[4:].startswith("_zp") and role[7:].isdigit():
        return f"State {state} · depth mask {int(role[7:])}"
    return f"State {state}" if len(role) == 4 else None
