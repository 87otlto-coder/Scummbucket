"""Room kit audit on a synthetic room (ids and states only, no game data)."""

import unittest

from scummbucket.room_kit_audit import audit_room


def inventory():
    objects = [{"object": obj, "has_image": True, "image_states": 1, "role": "scenery", "name": None,
                "position": [80, 80], "size": [40, 48], "initial_state": 0, "initial_class": 0,
                "flat_fill": False, "solid": False} for obj in (341, 342, 343)]
    objects.append({"object": 400, "has_image": True, "image_states": 1, "role": "object", "name": "door",
                    "position": [200, 40], "size": [32, 64], "initial_state": 0, "initial_class": 0})
    return {"rooms": {"28": {"name": "bar", "objects": objects}}}


def run(obj, states):
    return {"object": obj, "room": 28, "script": "room 28 local 208", "repeats": False, "origin": "counted-loop",
            "steps": [{"state": state} for state in states], "times_ms": [100 * i for i in range(len(states))],
            "block_ms": 100 * len(states), "binding": {"Local[0]": 341},
            "call_path": [{"script": "room 28 entry"}, {"script": "room 28 local 208", "called_from": "room 28 entry"}],
            "assumptions": []}


def document():
    return {"sequences": [run(341, [1, 0, 0, 0, 0, 1]), run(342, [0, 1, 0, 0, 1, 0]), run(343, [0, 0, 1, 1, 0, 0])],
            "room_context": {"28": {"object_operations": [
                {"script": "room 28 object 401 verbs", "operation": "setState", "object": 400, "state": 1,
                 "conditional": True}]}},
            "entry_states": {}, "counted_loops": {"scripts": []}}


class RoomKitAuditTests(unittest.TestCase):
    def test_rest_conditional_and_no_stacking(self):
        found = audit_room("monkey", "dos-vga-floppy", 28, inventory(), document())
        self.assertEqual(found["rest"][0]["rests_on"], [341])
        self.assertTrue(found["rest"][0]["returns_to_start"])
        self.assertEqual(found["stacked"], [])  # 342 and 343 wait hidden for their first change
        self.assertEqual([hit["object"] for hit in found["conditional"]], [400])
        self.assertTrue(found["conditional"][0]["conditional"])


if __name__ == "__main__":
    unittest.main()
