"""Objects the scripts hand away or pick up are not part of the room's picture (MI1 Room 28 mugs).

Sanitised shapes: ids, owners and offsets only, no game data."""

import unittest

from scummbucket.room_kit_assembly import assemble
from scummbucket.room_kit_ownership import ownerless_objects


def item(obj, position, size, name=None):
    return {"object": obj, "has_image": True, "image_states": 1, "role": "scenery", "name": name,
            "position": position, "size": size, "initial_state": 0, "initial_class": 0,
            "flat_fill": False, "solid": False}


def inventory():
    objects = [item(344, [248, 80], [32, 56]),                 # patron frame
               item(373, [104, 96], [16, 16], "mug"),          # mugs: owner set to 0 by global 119
               item(375, [264, 96], [16, 16], "mug"),
               item(380, [8, 8], [16, 16], "jug"),             # owner set by a LATER global (104): stays
               item(381, [40, 8], [16, 16], "box"),            # picked up by the room's entry, unguarded
               item(382, [72, 8], [16, 16], "key"),            # picked up only under Bit[398]
               item(383, [100, 8], [16, 16], "bowl")]          # owner set to 15: back in the room
    return {"rooms": {"28": {"name": "bar", "objects": objects}}}


def op(script, offset, name, obj, **extra):
    return dict({"script": script, "offset": offset, "operation": name, "object": obj}, **extra)


def document():
    def event(name, obj, owner=None):
        event = {"offset": 0, "kind": "object", "operation": name,
                 "operands": {"object": {"mode": "constant", "value": obj}}}
        if owner is not None:
            event["operands"]["owner"] = {"mode": "constant", "value": owner}
        return event
    call = {"offset": 1, "kind": "call", "operation": "startScript", "script": 119}
    guard = [{"text": "(Bit[398])", "test": "truthy", "variable": "Bit[398]", "value": None,
              "evidence": "SCRIPT-STATIC ALIGNED", "branch": "then"}]
    return {"scripts": [
        {"kind": "global", "id": 1, "label": "global 1", "events": [call, event("pickupObject", 373)]},  # warp table
        {"kind": "global", "id": 119, "label": "global 119",
         "events": [event("setOwnerOf", 373, 0), event("setOwnerOf", 375, 0), event("setOwnerOf", 383, 15)]},
        {"kind": "global", "id": 104, "label": "global 104", "events": [event("setOwnerOf", 380, 0)]},
        {"kind": "entry", "id": None, "label": "room 28 entry", "room": 28, "events": []}],
        "room_context": {"28": {"object_operations": [
            op("room 28 entry", 5, "pickupObject", 381),
            op("room 28 entry", 9, "pickupObject", 382, conditional=True, guard=guard),
            op("room 28 object 373 verbs", 3, "pickupObject", 344)]}},
        "entry_states": {}, "sequences": [], "counted_loops": {"scripts": []}}


RECORD = {"kind": "room", "metadata": {"id": 28, "source_sha256": "x", "size": [640, 144]}}
ASSET = type("A", (), {"game": "monkey", "edition": "dos-vga-floppy"})()


def kit(**kw):
    configuration, hidden = assemble(ASSET, RECORD, inventory(), document(), actors=False, camera=False, **kw)
    return [c["object"] for c in configuration["components"]], hidden


class OwnershipTests(unittest.TestCase):
    def test_rule(self):
        found = ownerless_objects(document(), inventory(), "monkey", 28)
        self.assertEqual(sorted(found), [373, 375, 381])
        self.assertEqual(found[373]["script"], "global 119")
        self.assertEqual(found[381]["script"], "room 28 entry")

    def test_owned_objects_start_hidden_but_stay_in_the_layer_list(self):
        shown, hidden = kit()
        self.assertEqual(shown, [344, 373, 375, 380, 381, 382, 383])
        self.assertEqual({n for n in hidden if n.startswith("room-object-")},
                         {"room-object-373", "room-object-375", "room-object-381"})

    def test_guarded_pickup_applies_only_in_the_phase_that_allows_it(self):
        self.assertNotIn(382, ownerless_objects(document(), inventory(), "monkey", 28, {"Bit[398]": 0}))
        self.assertIn(382, ownerless_objects(document(), inventory(), "monkey", 28, {"Bit[398]": 1}))

    def test_option_shows_them(self):
        _, hidden = kit(owned_objects="show")
        self.assertEqual(hidden, set())

    def test_object_the_user_chose_a_state_for_is_not_hidden(self):
        _, hidden = kit(user_states={375: 1})
        self.assertNotIn("room-object-375", hidden)

    def test_patron_is_unchanged(self):
        before, _ = kit(owned_objects="show")
        after, hidden = kit()
        self.assertIn(344, after)
        self.assertNotIn("room-object-344", hidden)
        self.assertEqual(before, after)  # same pieces and order, only the visibility differs

    def test_everything_arrangement_still_shows_all(self):
        _, hidden = kit(arrangement="first")
        self.assertEqual(hidden, set())


if __name__ == "__main__":
    unittest.main()
