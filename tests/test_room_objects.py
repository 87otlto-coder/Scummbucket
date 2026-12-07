import unittest

from scummbucket.asset_library import AssetId
from scummbucket.asset_semantics import parse_overlay
from scummbucket.room_objects import clean_name, decode_room_names, role, semantic_overlay
from scummbucket.workbench_tree import layout, state_label


def rnam(entries, key=0x69):
    body = b"".join(bytes([room]) + bytes(c ^ 0xFF for c in name.encode().ljust(9, b"\0")) for room, name in entries)
    block = b"RNAM" + (8 + len(body) + 1).to_bytes(4, "big") + body + b"\0"
    return bytes(byte ^ key for byte in block)


def rn(entries):
    body = b"".join(bytes([room]) + bytes(c ^ 0xFF for c in name.encode().ljust(9, b"\0")) for room, name in entries)
    return (6 + len(body) + 1).to_bytes(4, "little") + b"RN" + body + b"\0"


def obj(room, number, name, kind, states=1, same=1):
    return {"key": f"object:{room}:{number}", "room": room, "object": number, "name": name, "role": kind,
            "image_states": states, "verbs": [8] if name else [], "same_name_in_room": same}


INVENTORY = {"game": "monkey2", "edition": "dos-vga", "room_names": {"18": "cemetery", "19": "crypt"},
             "rooms": {"18": {"name": "cemetery", "objects": [
                 obj(18, 182, "coffin", "object", same=3), obj(18, 183, "coffin", "object", same=3),
                 obj(18, 190, "coffin", "click_area", 0, same=3), obj(18, 191, None, "scenery", 2),
                 obj(18, 192, "ashes", "click_area", 0)]}}}


def record(kind, room=None):
    metadata = {"id": room} if kind == "room" else ({"source_room": room} if room else {})
    return {"kind": kind, "metadata": metadata, "semantics": {}}


class RoomObjectTests(unittest.TestCase):
    def test_names_drop_rename_padding(self):
        self.assertEqual(clean_name(b"bowl@@@@@@@@\0junk"), "bowl")
        self.assertIsNone(clean_name(b"@@@@\0"))

    def test_room_names_decode_for_both_index_formats(self):
        self.assertEqual(decode_room_names(rnam([(18, "cemetery")]), 0x69), {18: "cemetery"})
        self.assertEqual(decode_room_names(rn([(28, "bar")]), 0), {28: "bar"})

    def test_roles_follow_image_name_and_actions(self):
        self.assertEqual(role(True, "toupee", [9]), "object")
        self.assertEqual(role(True, None, []), "scenery")
        self.assertEqual(role(False, "door", [2]), "click_area")
        self.assertEqual(role(False, None, []), "helper")

    def test_overlay_is_valid_and_names_unnamed_pieces(self):
        overlay = semantic_overlay(INVENTORY)
        parse_overlay(overlay)
        names = {row["key"]: row["display_name"] for row in overlay["assets"]}
        self.assertEqual(names["object:18:182"], "coffin")
        self.assertEqual(names["object:18:191"], "Scenery piece 191")

    def test_state_labels(self):
        self.assertEqual(state_label("im02"), "State 2")
        self.assertEqual(state_label("im02_zp01"), "State 2 · depth mask 1")
        self.assertIsNone(state_label("room_layer"))


class TreeLayoutTests(unittest.TestCase):
    def rows(self):
        assets = [(AssetId("monkey2", "dos-vga", f"object:18:{n}"), record("object")) for n in (182, 183, 190, 191, 192)]
        assets += [(AssetId("monkey2", "dos-vga", "room:18"), record("room", 18)),
                   (AssetId("monkey2", "dos-vga", "costume:136"), record("costume", 18)),
                   (AssetId("monkey2", "dos-vga", "font:1"), record("font"))]
        return [(asset, rec, asset.key) for asset, rec in assets]

    def tree(self, view):
        nodes = layout(self.rows(), INVENTORY, view, character_group=lambda asset, rec: None)
        position = {iid: index for index, (iid, *_rest) in enumerate(nodes)}
        for index, (iid, parent, _, _) in enumerate(nodes):
            self.assertTrue(parent == "" or position[parent] < index, f"{iid} before its parent")
        return {iid: (parent, text) for iid, parent, text, _ in nodes}, nodes

    def test_room_view_groups_roles_and_duplicates(self):
        tree, nodes = self.tree("By room")
        room = "room-group:18"
        self.assertEqual(tree[room][1], "Room 18 · cemetery")
        self.assertEqual(tree["asset:room:18"], (room, "Background · room:18"))
        self.assertEqual(nodes[[n[0] for n in nodes].index("asset:room:18") - 1][0], room)
        coffins = tree["asset:object:18:182"][0]
        self.assertEqual(tree[coffins], (room, "coffin ×2"))
        click_areas = tree["asset:object:18:190"][0]
        self.assertEqual(tree[click_areas], (room, "Click areas"))
        self.assertEqual(tree[tree["asset:object:18:191"][0]][1], "Scenery pieces")
        self.assertEqual(tree[tree["asset:costume:136"][0]], (room, "Stored with this room"))
        self.assertEqual(tree[tree["asset:font:1"][0]][1], "Not tied to a room")

    def test_type_view_keeps_other_assets_flat(self):
        tree, _ = self.tree("By type")
        self.assertEqual(tree["asset:costume:136"][0], "")
        self.assertEqual(tree["asset:room:18"][0], "")
        self.assertTrue(tree["asset:object:18:182"][0].startswith("room-group:18"))


if __name__ == "__main__":
    unittest.main()
