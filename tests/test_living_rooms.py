import unittest

from scummbucket.workbench_room_config import actor_recipes, configuration_recipe, object_states
from scummbucket.workbench_room_kit import TURN_GAP_MS, animated_duration, room_actors, suggested_keyframes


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

    def test_costume_change_after_placement_keeps_the_first_costume(self):
        context = {"actors": [event("local 205", "actorOps", costume=37),
                              event("local 205", "putActorInRoom", room=28),
                              event("local 205", "putActor", x=428, y=125),
                              event("local 205", "animateActor", animation_command={"command": "start_animation",
                                                                                    "frame": 7}),
                              event("local 205", "actorOps", costume=26)]}
        [actor] = room_actors(context, 28)
        self.assertEqual((actor["costume"], actor["animation"]), (37, 7))

    def test_dressing_script_parks_the_actor_without_removing_it(self):
        # MI1 Room 29: local 200 places actor 4, local 205 gives it costume 30 at elevation -19 and
        # parks it in room 0 until local 200 shows it.
        context = {"actors": [event("local 200", "putActorInRoom", actor=4, room=29),
                              event("local 200", "putActor", actor=4, x=327, y=105),
                              event("local 205", "actorOps", actor=4, costume=30, elevation=-19),
                              event("local 205", "putActorInRoom", actor=4, room=0),
                              event("local 206", "putActorInRoom", actor=4, room=0)]}
        [actor] = room_actors(context, 29)
        self.assertEqual((actor["costume"], actor["elevation"]), (30, -19))
        self.assertIn("removed by local 206", actor["label"])  # a different script really removes it

    def test_variable_actor_pinned_by_its_branch(self):
        # MI1 Room 53 local 201: actorOps(Local[0]) inside "if Local[0] == 3" dresses actor 3.
        local = {"variable": "Local[0]", "indexed": False}
        pin = lambda value, branch="then": {"variable": "Local[0]", "test": "==", "value": value, "branch": branch}
        context = {"actors": [event("local 201", "actorOps", actor=local, costume=123, guard=[pin(3)]),
                              event("local 201", "actorOps", actor=local, costume=124,
                                    guard=[pin(3, "else"), pin(4)]),
                              event("local 201", "putActorInRoom", actor=3, room=53),
                              event("local 201", "putActor", actor=3, x=366, y=144),
                              event("local 201", "actorOps", actor=3, elevation=144)]}
        [actor] = room_actors(context, 53)
        self.assertEqual((actor["actor"], actor["costume"], actor["elevation"]), (3, 123, 144))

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
        self.assertEqual([s["animation"] for s in compiled["states"]], [1, 3, 6])
        self.assertEqual([s["at_ms"] for s in compiled["states"]], [0, 100, 200])
        self.assertEqual([s["animation"] for s in actor_recipes([actor], 1, bases=False)[0]["states"]], [3])


def pirate_run(obj, local0, steps, script="room 28 local 208"):
    return {"object": obj, "room": 28, "script": script, "repeats": False, "origin": "counted-loop",
            "steps": [{"state": state} for state in steps], "times_ms": [0, 100, 200, 300, 400, 500][:len(steps)],
            "block_ms": 600, "binding": {"Local[0]": local0}}


class CountedLoopTurnTests(unittest.TestCase):
    inventory = {"rooms": {"28": {"objects": [
        {"object": obj, "image_states": 1, "has_image": True, "role": "scenery"} for obj in range(341, 350)]}}}

    def test_flipbook_bindings_take_turns(self):
        runs = [pirate_run(base + part, base, [1 if i in (part, 5 - part) else 0 for i in range(6)])
                for base in (341, 344, 347) for part in range(3)]
        runs.append(pirate_run(341, 341, [1, 0, 0], script="room 28 local 209"))
        chosen = suggested_keyframes(runs, self.inventory, 28)
        turn = 600 + TURN_GAP_MS
        self.assertEqual(chosen[341]["repeat_ms"], 3 * turn)
        self.assertEqual(chosen[341]["keyframes"][0], (0, 1))
        self.assertEqual(chosen[344]["keyframes"][0], (turn, 1))
        self.assertEqual(chosen[347]["keyframes"][0], (2 * turn, 1))
        self.assertIn("local 208", chosen[341]["description"])
        self.assertEqual(animated_duration(chosen), 12000)

    def test_single_binding_plays_as_before(self):
        chosen = suggested_keyframes([pirate_run(341, 341, [1, 0, 1])], self.inventory, 28)
        self.assertIsNone(chosen[341]["repeat_ms"])
        self.assertEqual(chosen[341]["keyframes"], [(0, 1), (100, 0), (200, 1)])

    def test_long_rounds_lengthen_the_preview(self):
        self.assertEqual(animated_duration({1: {"repeat_ms": 20000}}), 20000)
        self.assertEqual(animated_duration({1: {"repeat_ms": 90000}}), 30000)


if __name__ == "__main__":
    unittest.main()
