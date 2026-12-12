"""Draw order of room pieces on sanitised MI1 Room 28 shapes (ids and boxes only, no game data)."""

import unittest

from scummbucket.workbench_room_kit import kit_configuration, script_draw_order


def item(obj, position, size, name=None):
    return {"object": obj, "has_image": True, "image_states": 1, "role": "scenery", "name": name,
            "position": position, "size": size, "initial_state": 0, "initial_class": 0,
            "flat_fill": False, "solid": False}


def inventory():
    objects = [item(335, [152, 24], [64, 48]),                 # chandelier frame, sequence
               item(341, [80, 80], [40, 48]),                  # patron frame, sequence
               item(344, [248, 80], [32, 56]),                 # patron frame, sequence
               item(373, [104, 96], [16, 16], "mug"),          # static mug inside patron 341's box
               item(375, [264, 96], [16, 16], "mug"),          # static mug inside patron 344's box
               item(376, [384, 104], [16, 16], "mug"),         # static mug nowhere near a sequence
               item(400, [0, 0], [8, 8]),                      # static piece numbered below an animated one
               item(401, [0, 0], [8, 8])]
    return {"rooms": {"28": {"name": "bar", "objects": objects}}}


RECORD = {"kind": "room", "metadata": {"id": 28, "source_sha256": "x"}}
ASSET = type("A", (), {"game": "monkey", "edition": "dos-vga-floppy"})()
KEYS = {obj: {"keyframes": [(0, 1), (100, 0)], "repeat_ms": None, "description": "d", "script": "s"}
        for obj in (341, 344, 401)}


def order(draw_order, keys=KEYS):
    configuration = kit_configuration(ASSET, RECORD, inventory(), None, keys, None, None, draw_order)
    return [c["object"] for c in configuration["components"]]


class DrawOrderTests(unittest.TestCase):
    def test_mug_goes_below_the_patron_whose_box_it_sits_in(self):
        self.assertEqual(order("scripts"), [335, 373, 341, 375, 344, 376, 400, 401])

    def test_number_order_keeps_the_old_layering(self):
        self.assertEqual(order("number"), [335, 341, 344, 373, 375, 376, 400, 401])

    def test_pieces_that_do_not_overlap_do_not_move(self):
        self.assertEqual(order("scripts").index(376), 5)  # still after every sequence piece, as before

    def test_static_piece_already_below_stays_below(self):
        # 400 is numbered before the animated 401 on the same box: nothing to change.
        pieces = [{"object": 400, "position": [0, 0]}, {"object": 401, "position": [0, 0], "keyframes": []}]
        reordered, moved = script_draw_order(pieces, {400: [8, 8], 401: [8, 8]})
        self.assertEqual([p["object"] for p in reordered], [400, 401])
        self.assertEqual(moved, [])

    def test_partial_overlap_is_unknown_and_unchanged(self):
        pieces = [{"object": 1, "position": [0, 0], "keyframes": []}, {"object": 2, "position": [20, 0]}]
        reordered, moved = script_draw_order(pieces, {1: [32, 32], 2: [32, 32]})  # 2 sticks out of 1's box
        self.assertEqual([p["object"] for p in reordered], [1, 2])
        self.assertEqual(moved, [])
        big = [{"object": 1, "position": [0, 0], "keyframes": []}, {"object": 2, "position": [0, 0]}]
        self.assertEqual(script_draw_order(big, {1: [8, 8], 2: [64, 64]})[1], [])  # larger static piece stays above

    def test_no_sequences_means_no_reordering(self):
        self.assertEqual(order("scripts", None), [335, 341, 344, 373, 375, 376, 400, 401])


if __name__ == "__main__":
    unittest.main()
