import unittest

from scummbucket.asset_library import AssetId
from scummbucket.asset_semantics import parse_overlay
from scummbucket.room_objects import clean_name, decode_room_names, role, semantic_overlay
from scummbucket.workbench_room_kit import (
    click_areas, hidden_by_default, kit_configuration, shared_boxes, state_tag, typical_arrangement,
)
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

    def test_runtime_text_names_are_readable(self):
        from scummbucket.room_objects import readable_name
        self.assertEqual(readable_name("##### pieces of eight"), "pieces of eight (amount shown in game)")
        self.assertEqual(readable_name("bowl@@@"), "bowl")

    def test_no_media_notes_explain_why(self):
        from scummbucket.workbench_assets import no_media_note
        def rec(kind, tags=(), classification="unclassified", **metadata):
            return {"kind": kind, "key": f"{kind}:1", "metadata": metadata,
                    "semantics": {"tags": list(tags), "classification": classification}}
        self.assertIn("text-only", no_media_note(rec("object", ["inventory item"])))
        self.assertIn("click area", no_media_note(rec("object")))
        # Sounds with AdLib/MT-32/PC-speaker data now render natively (owner plan, 11 December 2026).
        effect = rec("sound", source={"tag": "SO"}, renditions=[{"tag": "ADL "}, {"tag": "SPK "}])
        self.assertIn("Render native audio", no_media_note(effect))
        self.assertIn("no playable rendition", no_media_note(rec("sound", source={"tag": "SO"})))
        self.assertIn("no data", no_media_note(rec("sound", ["missing resource"])))

    def test_room_names_decode_for_both_index_formats(self):
        self.assertEqual(decode_room_names(rnam([(18, "cemetery")]), 0x69), {18: "cemetery"})
        self.assertEqual(decode_room_names(rn([(28, "bar")]), 0), {28: "bar"})

    def test_roles_follow_image_name_and_actions(self):
        self.assertEqual(role(True, "toupee", [9]), "object")
        self.assertEqual(role(True, None, []), "scenery")
        self.assertEqual(role(False, "door", [2]), "click_area")
        self.assertEqual(role(False, None, []), "helper")
        self.assertEqual(role(False, None, [], [80, 40]), "hotspot")
        self.assertEqual(role(False, None, [], [0, 0]), "helper")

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
        self.assertEqual([state_label(r) for r in ("im09", "im0a", "im0f", "im10")],
                         ["State 9", "State 10", "State 15", "State 16"])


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


class RoomKitTests(unittest.TestCase):
    def inventory(self):
        def item(number, name, kind, states, **extra):
            return {"object": number, "name": name, "role": kind, "has_image": kind in ("object", "scenery"),
                    "image_states": states, "position": [8 * number, 16], "image_sha256": "ab" * 32, **extra}
        return {"rooms": {"7": {"name": "woodtick", "objects": [
            item(41, "door", "object", 1, flat_fill=True), item(45, "shovel", "object", 16),
            item(57, None, "scenery", 1), item(60, "sign", "click_area", 0)]}}}

    def test_kit_places_image_objects_with_chosen_states(self):
        asset = AssetId("monkey2", "dos-vga", "room:7")
        room = {"kind": "room", "metadata": {"id": 7, "source_sha256": "cd" * 32}}
        kit = kit_configuration(asset, room, self.inventory(), {45: 10})
        self.assertEqual(kit["physical_room"], 7)
        self.assertEqual(kit["room_sha256"], "cd" * 32)
        parts = {row["object"]: row for row in kit["components"]}
        self.assertEqual(sorted(parts), [41, 45, 57])
        self.assertEqual(parts[45]["image"], "IM0A")
        self.assertEqual(parts[45]["label"], "shovel · state 10 of 16")
        self.assertEqual(parts[57]["category"], "Decorative scenery")
        self.assertIn("flat fill", parts[41]["label"])
        clamped = kit_configuration(asset, room, self.inventory(), {45: 99})
        self.assertEqual({row["object"]: row["image"] for row in clamped["components"]}[45], "IM10")
        self.assertIsNone(kit_configuration(asset, {"kind": "room", "metadata": {"id": 8, "source_sha256": "x"}},
                                            self.inventory()))

    def test_click_areas_cover_interactive_objects_only(self):
        inventory = self.inventory()
        for item in inventory["rooms"]["7"]["objects"]:
            item["size"] = [24, 32]
        boxes = click_areas(inventory, 7)
        self.assertEqual([box[4] for box in boxes], ["door", "shovel", "sign"])
        self.assertEqual(boxes[0][:4], (328, 16, 24, 32))
        self.assertEqual(click_areas(inventory, 99), [])

    def test_placeholders_start_hidden_and_tags_are_hex(self):
        self.assertEqual(hidden_by_default(self.inventory(), 7), {"room-object-41"})
        self.assertEqual([state_tag(n) for n in (1, 9, 10, 16)], ["IM01", "IM09", "IM0A", "IM10"])


class TypicalArrangementTests(unittest.TestCase):
    def inventory(self):
        def item(number, position, size=(48, 24), **extra):
            return {"object": number, "name": None, "role": "scenery", "has_image": True, "image_states": 2,
                    "position": list(position), "size": list(size), **extra}
        return {"rooms": {"81": {"objects": [
            item(849, (176, 40), (80, 88)), item(850, (184, 48)), item(851, (184, 48)), item(852, (184, 48)),
            item(897, (192, 56), solid=True), item(900, (0, 0), flat_fill=True),
            {"object": 901, "name": "door", "role": "click_area", "has_image": False, "position": [0, 0],
             "size": [8, 8]}]}}}

    def test_one_object_per_shared_box_and_covers_hidden(self):
        inventory = self.inventory()
        self.assertEqual([[item["object"] for item in group] for group in shared_boxes(inventory, 81)],
                         [[850, 851, 852]])
        states, hidden = typical_arrangement(inventory, 81)
        self.assertEqual(states, {})
        self.assertEqual(hidden, {851, 852, 897, 900})
        self.assertEqual(hidden_by_default(inventory, 81), {"room-object-897", "room-object-900"})

    def test_entry_script_choices_win(self):
        entered = {852: {"state": 2, "script": "room 81 entry"}, 849: {"state": 0, "script": "room 81 entry"},
                   897: {"state": 1, "script": "room 81 entry"}}
        states, hidden = typical_arrangement(self.inventory(), 81, entered)
        self.assertEqual(states, {852: 2, 897: 1})
        self.assertEqual(hidden, {849, 850, 851, 900})


if __name__ == "__main__":
    unittest.main()


class ObjectStateKeyframeTests(unittest.TestCase):
    def test_object_layer_can_be_keyframed_hidden_and_back(self):
        from PIL import Image
        from scummbucket.compiled_scene import Frame, Scene, Sequence
        from scummbucket.workbench_composition import HIDDEN_ROLE, Composition, Layer, Waypoint

        room = AssetId("test", "dos-vga", "room:1")
        door = AssetId("test", "dos-vga", "object:1:5")
        base = Scene(Image.new("RGBA", (8, 8)), (0, 0), (8, 8), 1000, ())
        colours = {"im01": "red", "im02": "blue", HIDDEN_ROLE: (0, 0, 0, 0)}
        sequences = {role: Sequence((Frame(Image.new("RGBA", (1, 1), colour), (0, 0), 1),), (1,))
                     for role, colour in colours.items()}
        points = [Waypoint(0, (2, 2), "im01"), Waypoint(300, (2, 2), HIDDEN_ROLE, jump=True),
                  Waypoint(600, (2, 2), "im02", jump=True)]
        model = Composition(room, base, 1000, layers={"door": Layer("door", door, points)})
        scene = model.compile(lambda asset, role: sequences[role], lambda asset, role: True)
        _, times, states = scene.entities[0]
        self.assertEqual(times, (0, 300, 600))
        self.assertEqual([state[7] for state in states], [True, False, True])
        self.assertEqual(scene.frame_at(100).getpixel((2, 2)), (255, 0, 0, 255))
        self.assertEqual(scene.frame_at(400).getpixel((2, 2))[3], 0)
        self.assertEqual(scene.frame_at(700).getpixel((2, 2)), (0, 0, 255, 255))

    def test_object_layers_offer_a_hidden_state(self):
        from scummbucket.workbench_sources import layer_options

        record = {"kind": "object", "metadata": {}, "semantics": {}, "media": [
            {"role": "im01", "path": "a.png", "sha256": "0" * 64},
            {"role": "im01_zp01", "path": "b.png", "sha256": "0" * 64}]}
        self.assertEqual(layer_options(record), [("State 1", "im01"), ("Hidden (state 0)", "object_hidden")])
