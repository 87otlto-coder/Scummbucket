"""Explore tree layout: plain asset rows grouped by character, by room, or by object role.

Pure functions so the grouping can be tested without Tk. A node is (iid, parent, text, open).
"""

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


def layout(rows, inventory, view, *, character_group):
    """Return tree nodes for `rows` = [(asset_id, record, text)] in their sorted order.

    `character_group(asset_id, record)` gives (iid, label) or None for the existing grouping.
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

    ordered = rows
    if view == "By room":
        ordered = sorted(rows, key=lambda item: (
            _room_of(item[0], item[1], objects) is None,
            _room_of(item[0], item[1], objects) or 0,
            item[1]["kind"] != "room",
            ROLE_ORDER.index(objects[item[0].key][2]["role"]) if item[0].key in objects else -1))
    for asset_id, record, text in ordered:
        parent = ""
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
