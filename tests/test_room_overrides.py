import unittest

from scummbucket.workbench_room_config import actor_recipes, configuration_recipe
from scummbucket.workbench_room_overrides import (apply_actor_overrides, filter_runs, gesture_states, room_camera,
                                                  room_override)


class RoomOverrideTests(unittest.TestCase):
    def test_room_15_keeps_only_the_dam_tiles_of_local_202(self):
        override = room_override("monkey", 15)
        runs = [{"script": "room 15 local 202", "object": 204}, {"script": "room 15 local 202", "object": 210},
                {"script": "room 15 local 201", "object": 195}]
        self.assertEqual([run["object"] for run in filter_runs(runs, override)], [204, 195])
        self.assertEqual(set(override["hide_objects"]), {187, 188})

    def test_smirk_faces_90_and_poodle_gestures_depend_on_the_phase(self):
        smirk = apply_actor_overrides([{"actor": 3, "facing": 270, "label": "Smirk"}],
                                      room_override("monkey", 60), {})[0]
        self.assertEqual(smirk["facing"], 90)
        awake = apply_actor_overrides([{"actor": 3, "facing": 0, "animation": 3, "label": "dogs"}],
                                      room_override("monkey", 36), {})[0]
        self.assertEqual((awake["animation"], len(awake["gestures"])), (1, 5))
        asleep = apply_actor_overrides([{"actor": 3, "facing": 0, "animation": 3, "label": "dogs"}],
                                       room_override("monkey", 36), {"Bit[15]": 1})[0]
        self.assertNotIn("gestures", asleep)

    def test_voodoo_cauldron_is_kept_clipped_and_unboxed(self):
        override = room_override("monkey", 29)
        self.assertIn(395, override["hide_objects"])
        cauldron, smoke = apply_actor_overrides(
            [{"actor": 4, "facing": 180, "label": "Actor 4 · removed by room 29 local 206, hidden",
              "hidden": True, "elevation": -19},
             {"actor": 12, "facing": 180, "label": "Actor 12", "hidden": False}], override, {})
        self.assertFalse(cauldron["hidden"])
        self.assertNotIn("removed by", cauldron["label"])
        self.assertEqual((smoke["elevation"], smoke["z_plane"], smoke["ignore_boxes"]), (5, 1, True))
        [state] = actor_recipes([dict(cauldron, id="room-actor-4", costume=30, position=[327, 105],
                                      animation=1, stand=1, init=1, z_plane=1)], 1)[0]["states"][:1]
        self.assertEqual((state["walk_box"], state["elevation"], state["z_plane"]), (False, -19, 1))

    def test_gym_guybrush_fences_in_costume_44(self):
        [guybrush] = apply_actor_overrides([{"actor": 1, "costume": 1, "facing": 90, "animation": 12,
                                             "label": "Actor 1 · costume 1"}], room_override("monkey", 60), {})
        self.assertEqual((guybrush["costume"], guybrush["facing"], guybrush["animation"]), (44, 270, 3))
        self.assertIn("costume 44", guybrush["label"])
        recipe = actor_recipes([dict(guybrush, id="room-actor-1", position=[134, 123], stand=3, init=1)], 1,
                               duration_ms=3000)[0]
        animations = [state["animation"] for state in recipe["states"]]
        self.assertEqual(animations[:6], [1, 3, 7, 15, 10, 16])
        times = [state["at_ms"] for state in recipe["states"]]
        self.assertEqual(times, sorted(set(times)))

    def test_gestures_become_actor_states(self):
        events = gesture_states([(4, 7), (5, 15)], 200, 3000)
        self.assertEqual(events[0], (700, 4))
        self.assertTrue(all(a <= b for (a, _), (b, _) in zip(events, events[1:])))
        actor = {"id": "room-actor-3", "costume": 19, "position": [68, 142], "facing": 180, "animation": 1,
                 "stand": 3, "gestures": [[4, 7], [5, 15]]}
        states = actor_recipes([actor], 1, duration_ms=3000)[0]["states"]
        self.assertEqual([s["animation"] for s in states[:3]], [1, 3, 4])

    def test_camera_range_crops_the_recipe(self):
        event = {"operation": "roomScroll", "script": "room 51 entry", "offset": 0, "conditional": False,
                 "operands": {"min_x": {"mode": "constant", "value": 224},
                              "max_x": {"mode": "constant", "value": 272}}}
        view = room_camera({"camera": [event]}, 432, 144)
        self.assertEqual((view["x"], view["width"]), (64, 368))
        self.assertIsNone(room_camera({}, 432, 144))
        recipe = configuration_recipe({"physical_room": 51, "camera_view": view, "components": [
            {"object": 613, "image": "IM01", "position": [72, 48], "category": "Decorative scenery"}]})
        self.assertEqual((recipe["camera"], recipe["size"]), ([64, 0], [368, 144]))


if __name__ == "__main__":
    unittest.main()
