import unittest

from scummbucket.room_boxes import actor_placement, adjust_into_box, box_at, decode_v4_boxes
from scummbucket.workbench_phases import (apply_phase, condition_passes, default_phase, phase_options,
                                          restarted_scripts, script_guards)
from scummbucket.workbench_room_kit import room_actors

LESS = {"text": "(Var[195] < 3)", "test": "<", "variable": "Var[195]", "value": 3,
        "evidence": "SCRIPT-STATIC ALIGNED"}


def guarded(branch):
    return [dict(LESS, branch=branch)]


def context():
    local = "room 28 local 204"
    return {
        "phase_variables": [{"variable": "Var[195]", "operations": 3, "values": [3], "tests": ["<"]},
                            {"variable": "Local[0]", "operations": 9, "values": [], "tests": ["truthy"]}],
        "locals_started": [{"script": 204, "offset": 41, "operation": "startScript", "guard": []}],
        "actors": [
            {"script": local, "offset": 90, "operation": "actorOps", "actor": 3, "costume": 24, "guard": guarded("then")},
            {"script": local, "offset": 135, "operation": "putActorInRoom", "actor": 3, "room": 28,
             "guard": guarded("then")},
            {"script": local, "offset": 138, "operation": "putActor", "actor": 3, "x": 440, "y": 132,
             "guard": guarded("then")},
        ],
        "object_operations": [
            {"script": local, "offset": 41, "operation": "setState", "object": 368, "state": 1, "guard": guarded("then")},
            {"script": local, "offset": 155, "operation": "setState", "object": {"variable": "Local[0]"}, "state": 0,
             "guard": guarded("else")},
        ],
    }


def document():
    return {"scripts": [{"room": 28, "kind": "local", "label": "room 28 local 204",
                         "events": [{"offset": 87, "operation": "startScript", "script": 207}]}],
            "variable_writers": {"Var[195]": [{"script": "global 68"}, {"script": "global 1"}]}}


RUNS = [{"object": 369, "script": "room 28 local 207", "steps": [{"state": 1}], "times_ms": [0]}]


class PhaseTests(unittest.TestCase):
    def test_conditions_follow_branch(self):
        self.assertTrue(condition_passes(dict(LESS, branch="then"), {"Var[195]": 0}))
        self.assertFalse(condition_passes(dict(LESS, branch="then"), {"Var[195]": 3}))
        self.assertTrue(condition_passes(dict(LESS, branch="else"), {"Var[195]": 3}))
        self.assertIsNone(condition_passes(dict(LESS, branch="then"), {}))
        self.assertIsNone(condition_passes(dict(LESS, evidence="UNKNOWN", branch="then"), {"Var[195]": 3}))

    def test_options_skip_locals_and_debug_writer(self):
        [row] = phase_options(context(), document())
        self.assertEqual([o["label"] for o in row["options"]], ["Var[195] ≤ 2", "Var[195] ≥ 3"])
        self.assertEqual(row["writers"], "set by global 68")

    def test_nested_start_inherits_the_callers_guard(self):
        guards, callers = script_guards(document(), 28, context())
        self.assertEqual([c["branch"] for c in guards["room 28 local 207"]], ["then"])
        self.assertEqual(callers["room 28 local 207"], "room 28 local 204")

    def test_before_and_after(self):
        before, runs, states, _ = apply_phase(context(), document(), 28, {"Var[195]": 0}, RUNS)
        self.assertEqual(len(room_actors(before, 28)), 1)
        self.assertEqual((len(runs), states), (1, {368: 1}))
        after, runs, states, notes = apply_phase(context(), document(), 28, {"Var[195]": 3}, RUNS)
        self.assertEqual((room_actors(after, 28), runs), ([], []))
        self.assertEqual(states, {369: 0})
        self.assertIn("range inferred", notes[0])

    def test_nothing_chosen_changes_nothing(self):
        ctx = context()
        self.assertIs(apply_phase(ctx, document(), 28, {}, RUNS)[0], ctx)


class PlacementTests(unittest.TestCase):
    def test_settled_walk_shared_spot_and_offscreen(self):
        def ev(actor, operation, **fields):
            return {"script": "s", "operation": operation, "actor": actor, **fields}
        ctx = {"actors": [ev(1, "actorOps", costume=5), ev(1, "putActorInRoom", room=9), ev(1, "putActor", x=10, y=100),
                          ev(2, "actorOps", costume=6), ev(2, "putActorInRoom", room=9), ev(2, "putActor", x=50, y=100),
                          ev(3, "actorOps", costume=7), ev(3, "putActorInRoom", room=9), ev(3, "putActor", x=-25, y=100)],
               "walk_destinations": [{"script": "s", "actor": 1, "x": 50, "y": 100, "last_in_script": True}]}
        first, second, third = room_actors(ctx, 9)
        self.assertEqual((first["position"], first["hidden"]), ([50, 100], False))
        self.assertTrue(second["hidden"])
        self.assertIn("shares a spot", second["label"])
        self.assertTrue(third["hidden"])


class VariableObjectTests(unittest.TestCase):
    def test_variable_objects_are_skipped_not_hashed(self):
        variable = {"variable": "Local[0]"}
        ctx = {"actors": [{"script": "s", "operation": "actorOps", "actor": 1, "costume": 5},
                          {"script": "s", "operation": "putActorInRoom", "actor": 1, "room": 39},
                          {"script": "s", "operation": "putActorAtObject", "actor": 1, "object": variable},
                          {"script": "s", "operation": "putActor", "actor": 1, "x": 10, "y": 100}],
               "walk_destinations": [{"script": "s", "actor": 1, "object": variable, "last_in_script": True}]}
        self.assertEqual(room_actors(ctx, 39)[0]["position"], [10, 100])
        from scummbucket.workbench_room_kit import suggested_keyframes
        run = {"object": variable, "script": "s", "steps": [{"state": 1}], "times_ms": [0], "block_ms": 100}
        self.assertEqual(suggested_keyframes([run], {"rooms": {"39": {"objects": []}}}, 39), {})


class BoxTests(unittest.TestCase):

    def boxes(self):
        from struct import pack
        rows = [pack("<8hBBH", 0, 100, 100, 100, 100, 140, 0, 140, 1, 0, 0x8000),
                pack("<8hBBH", 200, 100, 300, 100, 300, 140, 200, 140, 0, 0, 200)]
        return decode_v4_boxes(bytes([2]) + b"".join(rows))

    def test_box_lookup_scale_and_plane(self):
        boxes = self.boxes()
        self.assertEqual(box_at(boxes, 50, 120)["id"], 0)
        self.assertEqual(box_at(boxes, 180, 120)["id"], 1)  # outside: nearest box
        slots = {1: {"scale1": 100, "y1": 100, "scale2": 200, "y2": 140}}
        self.assertEqual(actor_placement(boxes, slots, 50, 120), (150, 1))
        self.assertEqual(actor_placement(boxes, slots, 250, 120), (200, 0))
        self.assertEqual(actor_placement([], {}, 5, 5), (255, 0))


class RoundTwoTests(unittest.TestCase):
    def test_actor_outside_boxes_moves_onto_nearest_box(self):
        boxes = BoxTests().boxes()
        self.assertEqual(adjust_into_box(boxes, 50, 120), (50, 120))
        self.assertEqual(adjust_into_box(boxes, 50, 90), (50, 100))
        self.assertEqual(adjust_into_box([], 5, 5), (5, 5))

    def test_restarted_locals_counted_from_room_and_globals(self):
        def start(n):
            return {"operation": "startScript", "script": n, "offset": 0}
        doc = {"scripts": [{"kind": "global", "label": "global 88", "events": [start(200), start(200)]},
                           {"kind": "local", "room": 23, "label": "room 23 local 201", "events": [start(200)]},
                           {"kind": "local", "room": 9, "label": "room 9 local 201", "events": [start(205)] * 5}]}
        self.assertEqual(restarted_scripts(doc, 23), {"room 23 local 200": 3})

    def test_one_shot_repeats_only_when_restarted(self):
        from scummbucket.workbench_room_kit import RESTART_GAP_MS, suggested_keyframes
        inventory = {"rooms": {"23": {"objects": [{"object": 955, "image_states": 1, "has_image": True,
                                                   "role": "scenery"}]}}}
        run = {"object": 955, "script": "room 23 local 200", "steps": [{"state": 1}, {"state": 0}],
               "times_ms": [0, 100], "block_ms": 200}
        self.assertIsNone(suggested_keyframes([run], inventory, 23)[955]["repeat_ms"])
        repeated = suggested_keyframes([run], inventory, 23, {"room 23 local 200": 30})[955]
        self.assertEqual(repeated["repeat_ms"], 200 + RESTART_GAP_MS)

    def test_named_objects_hide_together(self):
        from scummbucket.workbench_room_kit import typical_arrangement
        def item(n, **extra):
            return {"object": n, "name": "ghost ship", "has_image": True, "image_states": 1,
                    "position": [n, 0], "size": [8, 8], "role": "object", **extra}
        inventory = {"rooms": {"70": {"objects": [item(746), item(747, solid=True), item(748)]}}}
        self.assertEqual(set(typical_arrangement(inventory, 70)[1]), {746, 747, 748})

    def test_costume_from_another_script_and_removal(self):
        def ev(script, operation, **fields):
            return {"script": script, "operation": operation, "actor": 4, **fields}
        ctx = {"actors": [ev("local 200", "putActorInRoom", room=29), ev("local 200", "putActor", x=327, y=105),
                          ev("local 205", "actorOps", costume=30), ev("local 205", "putActorInRoom", room=0)]}
        [actor] = room_actors(ctx, 29)
        self.assertEqual(actor["costume"], 30)
        # local 205 dressed the actor, so parking it in room 0 is preparation, not removal.
        self.assertFalse(actor["hidden"])
        self.assertNotIn("removed by", actor["label"])


class DefaultPhaseTests(unittest.TestCase):
    def test_story_variables_start_at_zero_engine_variables_stay_any(self):
        options = [{"variable": "Var[195]", "options": [{"label": "≤ 2", "value": 0}, {"label": "≥ 3", "value": 3}]},
                   {"variable": "Var[4]", "options": [{"label": "= 0", "value": 0}]},
                   {"variable": "Bit[15]", "options": [{"label": "clear", "value": 0}, {"label": "set", "value": 1}]}]
        self.assertEqual(default_phase(options), {"Var[195]": 0, "Bit[15]": 0})

    def test_external_actors_without_a_phase_do_not_apply_either_branchs_states(self):
        ctx = dict(context(), external=[{"kind": "actor", "source_script": "global 7", "operation": "actorOps",
                                         "actor": 9, "costume": 3}])
        filtered, runs, states, notes = apply_phase(ctx, document(), 28, {}, RUNS, external_actors=True)
        self.assertEqual((states, notes, runs), ({}, [], RUNS))
        self.assertEqual(filtered["actors"][-1]["script"], "global 7")


if __name__ == "__main__":
    unittest.main()
