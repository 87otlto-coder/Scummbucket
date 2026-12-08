import unittest

from scummbucket.workbench_room_config import actor_recipes, configuration_recipe, object_states
from scummbucket.workbench_room_kit import room_actors


def event(script, operation, actor=6, **fields):
    return {"script": script, "operation": operation, "actor": actor, "conditional": True, **fields}


class RoomActorTests(unittest.TestCase):
    def test_first_placing_script_wins(self):
        context = {"actors": [
            event("local 201", "actorOps", costume=16, name="Largo"),
            event("local 201", "animateActor", animation_command={"command": "set_direction", "direction": 270}),
            event("local 201", "putActorInRoom", room=13),
            event("local 201", "putActor", x=135, y=109),
            event("local 211", "putActorInRoom", room=13),
            event("local 211", "putActor", x=270, y=110),
            event("local 211", "putActorInRoom", room=0),
        ]}
        [actor] = room_actors(context, 13)
        self.assertEqual((actor["costume"], actor["position"], actor["facing"]), (16, [135, 109], 270))
        self.assertTrue(actor["conditional"])
        self.assertIn("Largo", actor["label"])

    def test_unplaced_and_variable_actors_are_skipped(self):
        context = {"actors": [
            event("a", "actorOps", costume=3),
            event("a", "putActor", x=1, y=2),
            event("a", "putActor", actor={"variable": "Var[1]"}, x=5, y=5),
        ]}
        self.assertEqual(room_actors(context, 13), [])

    def test_origin_actor_starts_hidden(self):
        context = {"actors": [event("a", "actorOps", costume=3), event("a", "putActorInRoom", room=4),
                              event("a", "putActor", x=0, y=0)]}
        self.assertTrue(room_actors(context, 4)[0]["hidden"])


class TimelineTests(unittest.TestCase):
    placement = {"object": 368, "image": "IM01", "position": [1, 2], "category": "Decorative scenery",
                 "timeline": [[0, None], [1000, "IM01"], [3000, None], [12000, "IM01"]]}

    def test_hidden_frames_keep_an_image_and_stay_inside_duration(self):
        states = object_states(self.placement, -1, 12000)
        self.assertEqual([(s["at_ms"], s["visible"], s["image"]) for s in states],
                         [(0, False, "IM01"), (1000, True, "IM01"), (3000, False, "IM01")])

    def test_recipe_carries_duration_and_actors(self):
        actor = {"id": "room-actor-6", "costume": 16, "position": [1, 2], "facing": 90, "animation": 6,
                 "stand": 3}
        recipe = configuration_recipe({"physical_room": 1, "duration_ms": 12000,
                                       "components": [self.placement], "actors": [actor]})
        self.assertEqual(recipe["duration_ms"], 12000)
        [compiled] = recipe["actors"]
        self.assertTrue(compiled["stateful"])
        self.assertEqual([s["animation"] for s in compiled["states"]], [3, 6])
        self.assertEqual([s["animation"] for s in actor_recipes([actor], 1, bases=False)[0]["states"]], [3])


if __name__ == "__main__":
    unittest.main()
