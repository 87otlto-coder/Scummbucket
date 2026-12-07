"""Object-state evidence from synthetic script bytes and descumm text (no game data)."""

import json
from pathlib import Path
import tempfile
import unittest

from scummbucket.object_states import (SCHEMA, ObjectStateLibrary, assignments, entered_arrangement, entry_states,
                                       rectangles, sequences, step_times)
from scummbucket.script_relationships import object_events, object_operation_name, printed_numbers, verified_operands
from scummbucket.workbench_room_kit import kit_configuration, repeated, suggested_keyframes

# v5: Var[100] = 3; drawObject(358, setImage(Var[100])); breakHere; setState(358,0);
#     delay(60); setState(358,2); goto 0000; stopObjectCode
V5_BODY = bytes([0x1A, 0x64, 0x00, 3, 0,
                 0x05, 0x66, 0x01, 0x82, 0x64, 0x00,
                 0x80,
                 0x07, 0x66, 0x01, 0,
                 0x2E, 60, 0, 0,
                 0x07, 0x66, 0x01, 2,
                 0x18, 0xE5, 0xFF,
                 0x00])
V5_TEXT = """[0000] (1A) Var[100] = 3;
[0005] (05) drawObject(358setImage(,Var[100]));
[000B] (80) breakHere();
[000C] (07) setState(358,0);
[0010] (2E) delay(60);
[0014] (07) setState(358,2);
[0018] (18) goto 0000;
[001B] (00) stopObjectCode();
END"""


def inventory(room=34, objects=((358, 3), (359, 1), (360, 2))):
    rows = [{"object": obj, "name": None, "role": "scenery", "position": [8, 16], "size": [16, 8],
             "has_image": True, "image_states": states, "initial_state": 0, "image_sha256": None}
            for obj, states in objects]
    rows[-1]["position"] = [40, 16]
    return {"game": "test", "edition": "synthetic", "rooms": {str(room): {"name": "r", "objects": rows}}}


def row(kind, events, room=34, **extra):
    label = f"room {room} {kind}" + (f" {extra['id']}" if "id" in extra else "")
    return dict(kind=kind, room=room, status="verified", events=events, label=label, **extra)


class OpcodeTableTests(unittest.TestCase):
    def test_v4_and_v5_opcodes_differ_where_scummvm_says(self):
        # script_v5.cpp: 0x25/0x65 pickupObject, 0x05/0x45 drawObject.
        self.assertEqual(object_operation_name(0x25, 5), "pickupObject")
        self.assertEqual(object_operation_name(0x45, 5), "drawObject")
        # script_v4.cpp: 0x25 family is drawObject, 0x50/0xD0 pickupObject.
        self.assertEqual(object_operation_name(0x25, 4), "drawObject")
        self.assertEqual(object_operation_name(0xD0, 4), "pickupObject")
        self.assertIsNone(object_operation_name(0x50, 5))
        for opcode in (0x07, 0x47, 0x87, 0xC7):
            self.assertEqual(object_operation_name(opcode, 5), "setState")
        self.assertEqual(object_operation_name(0xDD, 4), "setClass")
        self.assertEqual(object_operation_name(0xA9, 5), "setOwnerOf")

    def test_printed_numbers_ignore_variables(self):
        self.assertEqual(printed_numbers("drawObject(358setImage(,Var[100 + Local[2]]));"), [358])
        self.assertEqual(printed_numbers("setClass(Local[0],[24,18,140]);"), [24, 18, 140])
        self.assertEqual(printed_numbers("setState(VAR_TMR_1,1);"), [1])


class ObjectEventTests(unittest.TestCase):
    def test_v5_operations_timing_and_control(self):
        events = object_events(V5_BODY, V5_TEXT, 5)
        kinds = [(event["offset"], event["kind"], event.get("operation")) for event in events]
        self.assertEqual(kinds, [(0, "other", None), (5, "object", "drawObject"), (11, "timing", "breakHere"),
                                 (12, "object", "setState"), (16, "timing", "delay"), (20, "object", "setState"),
                                 (24, "control", "goto"), (27, "control", "stopObjectCode")])
        draw = events[1]
        self.assertEqual(draw["operands"]["object"], {"mode": "constant", "value": 358})
        self.assertEqual(draw["operands"]["state"], {"mode": "variable", "variable": "Var[100]"})
        self.assertTrue(all(event["text_agrees"] for event in events if event["kind"] == "object"))
        self.assertEqual(events[4]["jiffies"], 60)
        self.assertEqual(events[6]["target"], 0)

    def test_v4_draw_object_has_position_words_and_implied_state(self):
        body = bytes([0x05, 0x71, 0x01, 0xFF, 0x00, 0xFF, 0x00, 0x2E, 60, 0, 0, 0x50, 0x70, 0x01,
                      0x5D, 0x70, 0x01, 0x01, 0x8C, 0x00, 0xFF, 0xA0])
        text = ("[0000] (05) drawObject(369,255,255);\n[0007] (2E) delay(60);\n[000B] (50) pickupObject(368);\n"
                "[000E] (5D) setClass(368,[140]);\n[0015] (A0) stopObjectCode();\nEND")
        draw, delay, pickup, classes, stop = object_events(body, text, 4)
        self.assertEqual(draw["operands"]["state"], {"mode": "implied", "value": 1})
        self.assertEqual(draw["operands"]["x"]["value"], 255)
        self.assertEqual(pickup["operation"], "pickupObject")
        self.assertNotIn("room", pickup["operands"])
        self.assertEqual(classes["operands"]["classes"], [{"mode": "constant", "value": 140}])
        self.assertTrue(draw["text_agrees"] and pickup["text_agrees"] and classes["text_agrees"])

    def test_text_disagreement_is_flagged(self):
        body = bytes([0x07, 0x66, 0x01, 2, 0x00])
        (event, _) = object_events(body, "[0000] (07) setState(358,3);\n[0004] (00) stopObjectCode();\nEND", 5)
        self.assertFalse(event["text_agrees"])

    def test_operand_length_must_match_descumm_boundary(self):
        body = bytes([0x07, 0x66, 0x01, 2, 9, 0x00])
        with self.assertRaisesRegex(ValueError, "consumed 4 bytes"):
            object_events(body, "[0000] (07) setState(358,2);\n[0005] (00) stopObjectCode();\nEND", 5)

    def test_v5_draw_object_set_xy_and_indexed_variable(self):
        body = bytes([0x05, 0x66, 0x01, 0x01, 5, 0, 2, 0, 0x87, 0x05, 0x20, 0x01, 0x00, 3, 0x00])
        text = ("[0000] (05) drawObject(358,setXY(5,2));\n[0008] (87) setState(Var[5 + Local[1]],3);\n"
                "[000E] (00) stopObjectCode();\nEND")
        draw, state, _ = object_events(body, text, 5)
        self.assertEqual((draw["operands"]["x"]["value"], draw["operands"]["y"]["value"]), (5, 2))
        self.assertEqual(state["operands"]["object"], {"mode": "variable", "variable": None, "indexed": True})

    def test_existing_relationship_rows_are_unchanged(self):
        body = bytes([0x25, 0x34, 0x12, 9, 0x00])
        (row_,) = verified_operands(body, "[0000] (25) pickupObject(4660,9);\n[0004] (00) stop();\nEND")
        self.assertEqual(row_["operation"], "pickupObject")


class AnalysisTests(unittest.TestCase):
    def test_sequence_resolves_same_block_constant_and_peer_reset(self):
        rects = rectangles(inventory())
        (run358,) = sequences([row("local", object_events(V5_BODY, V5_TEXT, 5), id=201)], rects)
        self.assertEqual([step["state"] for step in run358["steps"]], [3, 0, 2])
        self.assertEqual(run358["steps"][0]["how"], "resolved_variable")
        self.assertTrue(run358["repeats"])
        times, notes = step_times(run358["steps"])
        self.assertEqual(times, [0, 100, 1100])
        self.assertTrue(any("RUNTIME OBSERVED" in note for note in notes))
        # drawObject resets same-rectangle object 359 to 0 (o5_drawObject); one step is not a sequence.
        self.assertEqual(rects[359], rects[358])
        draw = object_events(V5_BODY, V5_TEXT, 5)[1]
        draw = dict(draw, operands=dict(draw["operands"], state={"mode": "constant", "value": 2}))
        self.assertEqual(assignments(draw, rects, 34), [(358, 2, "constant"), (359, 0, "peer_reset")])

    def test_variable_is_not_resolved_across_a_yield(self):
        body = bytes([0x1A, 0x64, 0x00, 3, 0, 0x80, 0x05, 0x66, 0x01, 0x82, 0x64, 0x00, 0x00])
        text = ("[0000] (1A) Var[100] = 3;\n[0005] (80) breakHere();\n"
                "[0006] (05) drawObject(358setImage(,Var[100]));\n[000C] (00) stopObjectCode();\nEND")
        events = object_events(body, text, 5)
        self.assertEqual(sequences([row("local", events, id=200)], rectangles(inventory())), [])

    def test_entry_states_follow_started_local_until_first_yield(self):
        entry = bytes([0x07, 0x0A, 0x00, 1, 0x0A, 0xC8, 0xFF, 0xA8, 0x01, 0x80, 4, 0, 0x07, 0x0B, 0x00, 2, 0x00])
        entry_text = ("[0000] (07) setState(10,1);\n[0004] (0A) startScript(200,[]);\n"
                      "[0007] (A8) unless (Bit[1]) goto 0010;\n[000C] (07) setState(11,2);\n"
                      "[0010] (00) stopObjectCode();\nEND")
        local = bytes([0x07, 0x0C, 0x00, 3, 0x80, 0x07, 0x0C, 0x00, 1, 0x00])
        local_text = ("[0000] (07) setState(12,3);\n[0004] (80) breakHere();\n[0005] (07) setState(12,1);\n"
                      "[0009] (00) stopObjectCode();\nEND")
        rows = [row("entry", object_events(entry, entry_text, 5)),
                row("local", object_events(local, local_text, 5), id=200)]
        rooms = entry_states(rows, rectangles(inventory(objects=((10, 1), (11, 2), (12, 3)))), 5)
        settled = rooms[34]["settled"]
        self.assertEqual({obj: value["state"] for obj, value in settled.items()}, {"10": 1, "12": 3})
        self.assertEqual(settled["12"]["via"]["offset"], 4)
        self.assertEqual([(item["object"], item["state"]) for item in rooms[34]["conditional"]], [(11, 2)])

    def test_entered_arrangement_mixes_script_and_index_states(self):
        rows = inventory()
        rows["rooms"]["34"]["objects"][1]["initial_state"] = 1
        states, hidden, sources = entered_arrangement(rows, 34, {358: {"state": 2, "script": "room 34 entry"}})
        self.assertEqual(states, {358: 2, 359: 1})
        self.assertEqual(hidden, {360})
        self.assertIn("SCRIPT-STATIC ALIGNED", sources[358])
        self.assertIn("ARCHIVE DECODED", sources[359])


class WorkbenchSideTests(unittest.TestCase):
    def test_library_loads_evidence_by_game_and_edition(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "test-synthetic"
            target.mkdir()
            (target / "object-states.json").write_text(json.dumps({
                "schema": SCHEMA, "game": "test", "edition": "synthetic",
                "entry_states": {"34": {"settled": {"358": {"state": 2, "script": "room 34 entry"}}}},
                "sequences": [{"room": 34, "object": 358}]}), encoding="utf-8")
            (Path(folder) / "broken").mkdir()
            (Path(folder) / "broken" / "object-states.json").write_text("{}", encoding="utf-8")
            library = ObjectStateLibrary(folder)
        self.assertEqual(library.entered("test", "synthetic", 34), {358: {"state": 2, "script": "room 34 entry"}})
        self.assertIsNone(library.entered("test", "synthetic", 35))
        self.assertEqual(len(library.room_sequences("test", "synthetic", 34)), 1)
        self.assertEqual(len(library.errors), 1)

    def test_suggested_keyframes_reach_the_kit(self):
        rects = rectangles(inventory())
        runs = sequences([row("local", object_events(V5_BODY, V5_TEXT, 5), id=201)], rects)
        for run in runs:
            times, _ = step_times(run["steps"] + [{"at": run["block_end"]}])
            run["times_ms"], run["block_ms"] = times[:-1], times[-1]
        suggestions = suggested_keyframes(runs, inventory(), 34)
        self.assertEqual(list(suggestions), [358])
        self.assertEqual(suggestions[358]["keyframes"], [(0, 3), (100, 0), (1100, 2)])

        class Asset:
            game, edition = "test", "synthetic"

        record = {"kind": "room", "metadata": {"id": 34, "source_sha256": "0" * 64}}
        kit = kit_configuration(Asset(), record, inventory(), {358: 3}, suggestions)
        component = next(item for item in kit["components"] if item["object"] == 358)
        self.assertEqual(component["image"], "IM03")
        self.assertEqual(component["keyframes"], [[0, 3], [100, 0], [1100, 2]])
        self.assertIn("suggested sequence", component["label"])

    def test_repeated_keyframes_fill_the_scene(self):
        self.assertEqual(repeated([(0, 1), (1000, 0)], 3000, 7000),
                         [(0, 1), (1000, 0), (3000, 1), (4000, 0), (6000, 1), (7000, 0)])
        self.assertEqual(repeated([(0, 1), (1000, 0)], None, 500), [(0, 1)])


if __name__ == "__main__":
    unittest.main()
