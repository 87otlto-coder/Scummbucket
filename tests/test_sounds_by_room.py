import json
import tempfile
import unittest
from pathlib import Path

from scummbucket.asset_library import AssetId
from scummbucket.object_states import ObjectStateLibrary
from scummbucket.workbench_tree import layout

INVENTORY = {"game": "monkey", "edition": "dos-vga-floppy", "room_names": {"28": "bar", "34": "high-stre"},
             "rooms": {"28": {"name": "bar", "objects": []}, "34": {"name": "high-stre", "objects": []}}}


def sound(number, source_room=None):
    metadata = {"id": number}
    if source_room is not None:
        metadata["source_room"] = source_room
    return {"kind": "sound", "metadata": metadata}


def room(number):
    return {"kind": "room", "metadata": {"id": number}}


def rows():
    assets = [(AssetId("monkey", "dos-vga-floppy", "room:28"), room(28)),
              (AssetId("monkey", "dos-vga-floppy", "sound:101"), sound(101, 10)),
              (AssetId("monkey", "dos-vga-floppy", "sound:103"), sound(103)),
              (AssetId("monkey", "dos-vga-floppy", "sound:5"), sound(5))]
    return [(asset, record, f"{asset.key} name") for asset, record in assets]


class SoundsByRoomTests(unittest.TestCase):
    def nodes(self, view, sound_rooms):
        nodes = layout(rows(), INVENTORY, view, character_group=lambda asset, record: None, sound_rooms=sound_rooms)
        position = {iid: index for index, (iid, *_rest) in enumerate(nodes)}
        for index, (iid, parent, _, _) in enumerate(nodes):
            self.assertTrue(parent == "" or position[parent] < index, f"{iid} before its parent")
        self.assertEqual(len(position), len(nodes), "row ids must be unique")
        return {iid: (parent, text) for iid, parent, text, _ in nodes}

    def test_sound_is_listed_in_every_room_that_starts_it(self):
        tree = self.nodes("By room", {101: [28], 103: [28, 34]})
        self.assertEqual(tree["room-group:28/sounds"], ("room-group:28", "Sounds started here"))
        self.assertEqual(tree["asset:sound:101@room:28"][0], "room-group:28/sounds")
        self.assertEqual(tree["asset:sound:103@room:28"][0], "room-group:28/sounds")
        self.assertEqual(tree["asset:sound:103@room:34"][0], "room-group:34/sounds")
        self.assertEqual(tree["room-group:34/sounds"][0], "room-group:34")

    def test_the_stored_row_and_untied_sounds_stay_where_they_were(self):
        tree = self.nodes("By room", {101: [28]})
        self.assertEqual(tree[tree["asset:sound:101"][0]], ("room-group:10", "Stored with this room"))
        self.assertEqual(tree[tree["asset:sound:5"][0]][1], "Not tied to a room")
        self.assertEqual(tree[tree["asset:sound:103"][0]][1], "Not tied to a room")

    def test_other_views_and_missing_evidence_are_unchanged(self):
        self.assertNotIn("asset:sound:101@room:28", self.nodes("By type", {101: [28]}))
        plain = self.nodes("By room", None)
        self.assertFalse([iid for iid in plain if "@room:" in iid])

    def test_a_room_with_only_sounds_still_gets_its_group_in_order(self):
        tree = self.nodes("By room", {5: [34]})
        self.assertEqual(tree["room-group:34"][1], "Room 34 · high-stre")
        self.assertEqual(tree["asset:sound:5@room:34"][0], "room-group:34/sounds")


class SoundRoomsEvidenceTests(unittest.TestCase):
    def library(self, played):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        target = Path(folder.name, "monkey-dos-vga-floppy")
        target.mkdir()
        (target / "object-states.json").write_text(json.dumps(
            {"schema": "scummbucket-object-states/2", "game": "monkey", "edition": "dos-vga-floppy",
             "sounds": {"played_in": played}}), encoding="utf-8")
        return ObjectStateLibrary(Path(folder.name))

    def test_direct_rooms_and_narrow_shared_scripts_count(self):
        library = self.library({
            "101": {"rooms": [{"room": 28, "name": "bar"}], "via_global": {}},
            "105": {"rooms": [], "via_global": {"119": [83]}},
            "2": {"rooms": [{"room": 53, "name": "foyer"}], "via_global": {"25": list(range(10, 32))}},
            "9": {"rooms": [], "via_global": {}}})
        found = library.sound_rooms("monkey", "dos-vga-floppy")
        self.assertEqual(found, {101: [28], 105: [83], 2: [53]})

    def test_no_evidence_gives_nothing(self):
        self.assertEqual(self.library({}).sound_rooms("monkey", "dos-vga-floppy"), {})
        self.assertEqual(self.library({}).sound_rooms("monkey2", "dos-vga"), {})


if __name__ == "__main__":
    unittest.main()
