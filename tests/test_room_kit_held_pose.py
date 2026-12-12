"""Held pose after a non-repeating pass (MI1 Room 28 drinker, objects 362-364).

Sanitised shapes of the real object-states evidence: ids, script labels, step states and timings
only, no game data. Room 28 local 210 picks a pirate group at random and starts
local 209 when classOfIs(group, [134]) (class 6 set), else local 208:

* 208 draws first, second, third, third, second, first: the pass ends on the first piece, and
  drawObject leaves that piece in state 1 and its same-box siblings in state 0, so the game
  shows the first piece between passes.
* 209 plays forward when the first piece is in state 1, else backward: the rest pose alternates.

Index classes (ARCHIVE DECODED): 362 has no class 6, so the drinker uses 208 and rests on 362.
"""

import unittest

from scummbucket.workbench_room_kit import suggested_keyframes

CLASS_6 = 1 << 5
GUARD = "unless (classOfIs(Local[0],[134])) goto 0028;"


def path(script, offset, jump=None):
    """Call path of a pass started by local 210, with the branch it was started under."""
    step = {"script": f"room 28 local {script}", "called_from": "room 28 local 210", "offset": offset,
            "operation": "startScript", "recursive": True, "call_in_loop": True}
    if jump is not None:
        step["argument_names"] = ["Local[0]"]
        step["under"] = [{"offset": 22, "condition": GUARD, "jump": jump}]
    return [{"script": "room 28 entry"}, {"script": "room 28 local 204"}, {"script": "room 28 local 210"}, step]


def run(obj, group, script, states, *, jump=None, assumption=None):
    frames = len(states)
    return {"object": obj, "room": 28, "script": f"room 28 local {script}", "repeats": False,
            "origin": "counted-loop", "steps": [{"state": state} for state in states],
            "times_ms": [100 * index for index in range(frames)], "block_ms": 100 * frames,
            "binding": {"Local[0]": group}, "call_path": path(script, 31 if script == 209 else 40, jump),
            "assumptions": [assumption] if assumption else []}


FORWARD = {"offset": 11, "condition": "unless (getState(Local[0]) == 1) goto 002B;", "jump": "not_taken"}
BACKWARD = dict(FORWARD, jump="taken")


def group_runs(group, *, with_guards=True):
    """Evidence order as written by object-states: local 209's two branches first, then 208."""
    a, b, c = group, group + 1, group + 2
    yes = "not_taken" if with_guards else None
    no = "taken" if with_guards else None
    return [
        run(a, group, 209, [1, 0, 0], jump=yes, assumption=FORWARD),
        run(b, group, 209, [0, 1, 0], jump=yes, assumption=FORWARD),
        run(c, group, 209, [0, 0, 1], jump=yes, assumption=FORWARD),
        run(c, group, 209, [1, 0, 0], jump=yes, assumption=BACKWARD),
        run(a, group, 209, [0, 0, 1], jump=yes, assumption=BACKWARD),
        run(b, group, 209, [0, 1, 0], jump=yes, assumption=BACKWARD),
        run(a, group, 208, [1, 0, 0, 0, 0, 1], jump=no),
        run(b, group, 208, [0, 1, 0, 0, 1, 0], jump=no),
        run(c, group, 208, [0, 0, 1, 1, 0, 0], jump=no),
    ]


def inventory(classes):
    objects = []
    for group, first_class in classes.items():
        for obj in (group, group + 1, group + 2):
            objects.append({"object": obj, "has_image": True, "image_states": 1, "role": "scenery",
                            "position": [280, 64], "size": [32, 48],
                            "initial_class": first_class if obj == group else 1 << 23})
    return {"rooms": {"28": {"objects": objects}}}


def state_at(keyframes, time):
    current = None
    for at, state in keyframes:
        if at <= time:
            current = state
    return current


class HeldPoseTests(unittest.TestCase):
    def test_drinker_rests_on_his_first_piece_between_passes(self):
        runs = group_runs(341) + group_runs(362)
        found = suggested_keyframes(runs, inventory({341: 0, 362: 0}), 28)
        for obj in (362, 363, 364):
            self.assertIn("local 208", found[obj]["description"])
        repeat = found[362]["repeat_ms"]
        start = min(time for time, _ in found[362]["keyframes"])
        rest = start + 700  # after the 600 ms pass, before the next round
        self.assertLess(rest, repeat)
        self.assertEqual(state_at(found[362]["keyframes"], rest), 1)
        self.assertEqual(state_at(found[363]["keyframes"], rest), 0)
        self.assertEqual(state_at(found[364]["keyframes"], rest), 0)
        self.assertIn("rests on", found[362]["description"])

    def test_class_six_groups_take_turns_forward_and_back(self):
        runs = group_runs(341) + group_runs(344)
        found = suggested_keyframes(runs, inventory({341: 0, 344: CLASS_6}), 28)
        self.assertIn("local 209", found[344]["description"])
        self.assertIn("local 208", found[341]["description"])
        frames = found[346]["keyframes"]
        # Forward pass leaves the third piece showing; the next round plays back to the first.
        showing = [state for _, state in frames]
        self.assertEqual(showing.count(1), 2)
        first_round_end = max(time for time, state in frames if state == 1)
        self.assertEqual(state_at(found[344]["keyframes"], first_round_end + 1000), 1)
        self.assertEqual(state_at(found[346]["keyframes"], found[346]["repeat_ms"] // 2 - 1), 1)

    def test_one_script_per_group_even_without_branch_evidence(self):
        """Evidence built before the class guard was recorded: the unconditional pass is preferred,
        and every piece of a group uses the same script."""
        runs = group_runs(362, with_guards=False)
        found = suggested_keyframes(runs, inventory({362: 0}), 28)
        scripts = {found[obj]["script"] for obj in (362, 363, 364)}
        self.assertEqual(scripts, {"room 28 local 208"})
        self.assertIn("class test not in this evidence file", found[362]["description"])


if __name__ == "__main__":
    unittest.main()


class SameSpotStartTests(unittest.TestCase):
    def test_hidden_sibling_waits_for_its_first_change(self):
        from scummbucket.room_kit_assembly import hidden_until_first_change

        keyframes = {362: {"keyframes": [(800, 1), (900, 0)], "description": "pass"},
                     363: {"keyframes": [(800, 0), (900, 1)], "description": "pass"},
                     325: {"keyframes": [(0, 1), (100, 0)], "description": "fire"}}
        out = hidden_until_first_change(keyframes, gone={363, 325})
        self.assertEqual(out[363]["keyframes"][0], (0, 0))      # hidden behind the shown sibling
        self.assertEqual(out[362]["keyframes"], [(800, 1), (900, 0)])  # the arrangement shows it
        self.assertEqual(out[325]["keyframes"], [(0, 1), (100, 0)])  # its sequence starts at once
        self.assertIn("hidden until its first change", out[363]["description"])
