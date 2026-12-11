import unittest
from types import SimpleNamespace

from scummbucket.workbench_tree import SORTS, sort_rows


def row(key, kind, text, **metadata):
    return SimpleNamespace(key=key), {"kind": kind, "metadata": metadata}, text


class SortRowsTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            row("sound:10", "sound", "★ Zebra · sound:10", id=10),
            row("costume:2", "costume", "apple · costume:2", source_room=5),
            row("room:3", "room", "Room 3", id=3),
            row("sound:9", "sound", "Alpha 10", id=9),
            row("sound:8", "sound", "Alpha 9", id=8),
        ]

    def keys(self, rows):
        return [asset.key for asset, _, _ in rows]

    def test_default_keeps_order(self):
        self.assertEqual(self.keys(sort_rows(self.rows, "Default")), self.keys(self.rows))
        self.assertEqual(SORTS[0], "Default")

    def test_name_ignores_favourite_star_and_sorts_numbers_naturally(self):
        self.assertEqual(self.keys(sort_rows(self.rows, "Name")),
                         ["sound:8", "sound:9", "costume:2", "room:3", "sound:10"])

    def test_type_groups_by_kind_then_name(self):
        self.assertEqual(self.keys(sort_rows(self.rows, "Type")),
                         ["costume:2", "room:3", "sound:8", "sound:9", "sound:10"])

    def test_room_uses_stored_room_sound_rooms_and_puts_untied_last(self):
        ordered = sort_rows(self.rows, "Room", None, {9: [4, 7], 10: [1]})
        self.assertEqual(self.keys(ordered), ["sound:10", "room:3", "sound:9", "costume:2", "sound:8"])

    def test_input_is_not_mutated(self):
        before = list(self.rows)
        sort_rows(self.rows, "Name")
        self.assertEqual(self.rows, before)


if __name__ == "__main__":
    unittest.main()
