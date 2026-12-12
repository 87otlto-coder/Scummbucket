"""Counted-loop evidence from synthetic SCUMM v5 script bytes and descumm text (no game data)."""

import json
from pathlib import Path
import tempfile
import unittest

from scummbucket import script_loops
from scummbucket.object_states import SCHEMA, ObjectStateLibrary, rectangles
from scummbucket.script_loops import Choice, Unknown, analyse, decode, describe_values
from scummbucket.script_relationships import object_events
from scummbucket.workbench_room_kit import suggested_keyframes


# -- a tiny assembler: (bytes or callable(labels, here_end) -> bytes, text or callable(labels) -> text, label)

def local(n):
    return (0x4000 | n).to_bytes(2, "little")


def word(n):
    return (n & 0xFFFF).to_bytes(2, "little")


def jump_to(label, prefix=b""):
    """A jump whose 16-bit offset is relative to the end of the instruction (jumpRelative)."""
    size = len(prefix) + 2
    return size, lambda labels, start: prefix + word(labels[label] - (start + size))


def assemble(items):
    labels, offset, sized = {}, 0, []
    for item in items:
        code, text = item[0], item[1]
        if len(item) > 2:
            labels[item[2]] = offset
        size = code[0] if isinstance(code, tuple) else len(code)
        sized.append((offset, code, text))
        offset += size
    body, lines = b"", []
    for start, code, text in sized:
        raw = code[1](labels, start) if isinstance(code, tuple) else code
        body += raw
        text = text(labels) if callable(text) else text
        lines.append(f"[{start:04X}] ({raw[0]:02X}) {text}")
    return body, "\n".join(lines) + "\nEND"


def label_text(template, label):
    return lambda labels: template.format(f"{labels[label]:04X}")


FLIPBOOK_208 = [  # MI1 Room 28 local 208's shape: up from Local[0] to Local[0] + 2, then back down
    (bytes([0xAC]) + local(2) + bytes([0x81]) + local(0) + bytes([0x01]) + word(2) + bytes([0x02, 0xFF]),
     "Exprmode Local[2] = (Local[0] + 2);"),
    (bytes([0x9A]) + local(1) + local(0), "Local[1] = Local[0];"),
    (bytes([0x85]) + local(1) + bytes([0xFF]), "drawObject(Local[1]);", "up"),
    (bytes([0x80]), "breakHere();"),
    (bytes([0x46]) + local(1), "Local[1]++;"),
    (jump_to("up", bytes([0xC4]) + local(1) + local(2)), label_text("unless (Local[1] > Local[2]) goto {};", "up")),
    (bytes([0x9A]) + local(1) + local(2), "Local[1] = Local[2];"),
    (bytes([0x85]) + local(1) + bytes([0xFF]), "drawObject(Local[1]);", "down"),
    (bytes([0x80]), "breakHere();"),
    (bytes([0xC6]) + local(1), "Local[1]--;"),
    (jump_to("down", bytes([0xF8]) + local(1) + local(0)), label_text("unless (Local[1] < Local[0]) goto {};", "down")),
    (bytes([0xA0]), "stopObjectCode();"),
]


def start_script(script, args, text):
    raw = bytes([0x0A, script])
    for arg in args:
        raw += bytes([0x01]) + word(arg) if isinstance(arg, int) else bytes([0x81]) + local(arg[1])
    return raw + bytes([0xFF]), text


def script_row(kind, items, room=28, script_id=None):
    body, text = assemble(items)
    events = object_events(body, text, 5)
    label = f"room {room} {kind}" + (f" {script_id}" if script_id is not None else "")
    return {"kind": kind, "room": room, "id": script_id, "label": label, "status": "verified", "events": events,
            "raw": body, "body_start": 0, "text": text}


def rects(objects=(341, 342, 343), room=28, shared=True):
    rows = [{"object": obj, "position": [16, 8] if shared else [16 + 8 * index, 8], "size": [8, 16]}
            for index, obj in enumerate(objects)]
    return rectangles({"rooms": {str(room): {"objects": rows}}})


class DecodeTests(unittest.TestCase):
    def test_instructions_agree_with_bytes_and_text(self):
        body, text = assemble(FLIPBOOK_208)
        row = {"raw": body, "body_start": 0, "events": object_events(body, text, 5)}
        decoded = script_loops.instructions(row, 5)
        ops = [(offset, item["op"], item["verified"]) for offset, item in sorted(decoded.items())]
        self.assertEqual([op for _, op, _ in ops], ["expression", "move", "increment", "compare", "move", "decrement",
                                                    "compare"])
        self.assertTrue(all(verified for _, _, verified in ops))
        compare = decoded[ops[3][0]]
        self.assertEqual(compare["target"], 16)  # the drawObject at "up"
        self.assertEqual(compare["var"], {"var": "Local[1]"})
        self.assertEqual(compare["value"], {"var": "Local[2]"})

    def test_text_that_disagrees_is_not_verified(self):
        raw = bytes([0x1A]) + local(0) + word(341)
        self.assertTrue(decode(raw, 0, len(raw), 0x1A, "Local[0] = 341;", 5)["verified"])
        self.assertFalse(decode(raw, 0, len(raw), 0x1A, "Local[0] = 342;", 5)["verified"])
        self.assertFalse(decode(raw, 0, len(raw), 0x1A, "Local[1] = 341;", 5)["verified"])
        short = decode(raw, 0, len(raw) + 1, 0x1A, "Local[0] = 341;", 5)
        self.assertFalse(short["verified"])
        self.assertIn("descumm placed the next instruction", short["reason"])

    def test_constant_and_runtime_indexed_variables(self):
        # getResultPos: 0x2000 adds a second word; a constant index is added, a 0x2000 index is a variable.
        raw = bytes([0x1A]) + word(334 | 0x2000) + word(2) + word(1)
        item = decode(raw, 0, len(raw), 0x1A, "Var[334 + 2] = 1;", 5)
        self.assertTrue(item["verified"])
        self.assertEqual(item["target"], {"var": "Var[336]"})
        raw = bytes([0x1A]) + word(220 | 0x2000) + word(0x2000 | 0x4000) + word(1)
        item = decode(raw, 0, len(raw), 0x1A, "Var[220 + Local[0]] = 1;", 5)
        self.assertEqual(item["target"], {"indexed": True, "base": 220 | 0x2000, "index": "Local[0]"})

    def test_expression_with_nested_random_number(self):
        raw = (bytes([0xAC]) + local(0) + bytes([0x06, 0x16]) + word(0) + bytes([2, 0x01]) + word(325)
               + bytes([0x02, 0xFF]))
        item = decode(raw, 0, len(raw), 0xAC, "Exprmode Local[0] = (<VAR_RESULT = getRandomNr(2)> + 325);", 5)
        self.assertTrue(item["verified"])
        value = script_loops.run_program(item["program"], lambda ref: ref.get("const", Unknown("variable")))
        self.assertIsInstance(value, Choice)
        self.assertEqual(sorted(value.values), [325, 326, 327])
        self.assertEqual(describe_values(value.values), "325..327")

    def test_engine_integer_arithmetic(self):
        self.assertEqual(script_loops.apply("/", -7, 2), -3)  # C division truncates
        self.assertEqual(script_loops.apply("-", 365, 341), 24)
        self.assertIsInstance(script_loops.apply("/", 1, 0), Unknown)


class FlipbookTests(unittest.TestCase):
    def analyse(self, rows, objects=(341, 342, 343), shared=True):
        return analyse(rows, rects(objects, shared=shared), 5)

    def test_constant_argument_binds_callee_locals_and_unrolls(self):
        entry = script_row("entry", [start_script(208, [341], "startScript(208,[341]);"),
                                     (bytes([0xA0]), "stopObjectCode();")])
        flipbook = script_row("local", FLIPBOOK_208, script_id=208)
        runs, scripts, summary = self.analyse([entry, flipbook])
        by_object = {run["object"]: run for run in runs}
        self.assertEqual(sorted(by_object), [341, 342, 343])
        first = by_object[341]
        self.assertEqual(first["origin"], "counted-loop")
        self.assertEqual([step["state"] for step in first["steps"]], [1, 0, 0, 0, 0, 1])
        self.assertEqual([step["how"] for step in first["steps"]][:2], ["counted_loop", "peer_reset"])
        self.assertEqual(first["times_ms"], [0, 100, 200, 300, 400, 500])  # one frame = 6 jiffies
        self.assertEqual(first["block_ms"], 600)
        self.assertEqual(first["binding"], {"Local[0]": 341})
        self.assertEqual([step["script"] for step in first["call_path"]], ["room 28 entry", "room 28 local 208"])
        self.assertFalse(first["repeats"])
        self.assertTrue(any("RUNTIME OBSERVED" in note for note in first["timing_evidence"]))
        record = next(item for item in scripts if item["script"] == "room 28 local 208")
        loops = record["visits"][0]["loops"]
        self.assertEqual([loop["status"] for loop in loops], ["resolved", "resolved"])
        self.assertEqual([loop["iterations"] for loop in loops], [[3], [3]])
        self.assertEqual(summary["timed_variable_object_loops_resolved"], 2)
        self.assertEqual(summary["rooms_with_sequences"], [28])
        # The loop's instructions are kept with their descumm-verified spans.
        instructions = record["loops"][0]["instructions"]
        self.assertTrue(all(item["verified"] and item["end"] > item["offset"] for item in instructions))

    def test_each_call_site_binds_separately_and_random_arguments_are_enumerated(self):
        caller = script_row("local", [
            (bytes([0x16]) + local(1) + bytes([2]), "Local[1] = getRandomNr(2);"),
            (bytes([0xAC]) + local(0) + bytes([0x81]) + local(1) + bytes([0x01]) + word(341) + bytes([0x02, 0xFF]),
             "Exprmode Local[0] = (Local[1] + 341);"),
            start_script(208, [("local", 0)], "startScript(208,[Local[0]]);"),
            start_script(208, [400], "startScript(208,[400]);"),
            (bytes([0xA0]), "stopObjectCode();")], script_id=210)
        entry = script_row("entry", [start_script(210, [], "startScript(210,[]);"), (bytes([0xA0]), "stopObjectCode();")])
        flipbook = script_row("local", FLIPBOOK_208, script_id=208)
        runs, scripts, _ = self.analyse([entry, caller, flipbook], objects=(341, 342, 343, 344, 345, 400, 401, 402))
        record = next(item for item in scripts if item["script"] == "room 28 local 208")
        bindings = sorted(visit["binding"]["Local[0]"] for visit in record["visits"])
        self.assertEqual(bindings, [341, 342, 343, 400])
        random_visit = next(visit for visit in record["visits"] if visit["binding"]["Local[0]"] == 342)
        self.assertEqual(random_visit["binding_sources"], {"Local[0]": "getRandomNr(2)"})
        self.assertEqual(random_visit["call_path"][-1]["offset"], 15)  # the first startScript
        constant_visit = next(visit for visit in record["visits"] if visit["binding"]["Local[0]"] == 400)
        self.assertEqual(constant_visit["binding_sources"], {})
        self.assertIn(400, {run["object"] for run in runs})

    def test_random_bound_leaves_the_loop_unknown_with_the_reason(self):
        items = [
            (bytes([0x16]) + local(1) + bytes([3]), "Local[1] = getRandomNr(3);"),
            (bytes([0x1A]) + local(0) + word(0), "Local[0] = 0;"),
            (bytes([0xAC]) + local(2) + bytes([0x81]) + local(0) + bytes([0x01]) + word(341) + bytes([0x02, 0xFF]),
             "Exprmode Local[2] = (Local[0] + 341);", "top"),
            (bytes([0x85]) + local(2) + bytes([0xFF]), "drawObject(Local[2]);"),
            (bytes([0x80]), "breakHere();"),
            (bytes([0x46]) + local(0), "Local[0]++;"),
            (jump_to("top", bytes([0xC4]) + local(0) + local(1)), label_text("unless (Local[0] > Local[1]) goto {};", "top")),
            (bytes([0xA0]), "stopObjectCode();")]
        entry = script_row("entry", items)
        runs, scripts, summary = self.analyse([entry])
        self.assertEqual(runs, [])
        loop = scripts[0]["visits"][0]["loops"][0]
        self.assertEqual(loop["status"], "UNKNOWN")
        self.assertTrue(any("getRandomNr(3)" in reason["reason"] for reason in loop["reasons"]))
        self.assertEqual(summary["unknown_by_reason"], {"random value": 1})

    def test_script_nobody_starts_is_walked_alone_with_unknown_arguments(self):
        flipbook = script_row("local", FLIPBOOK_208, script_id=208)
        runs, scripts, summary = self.analyse([flipbook])
        self.assertEqual(runs, [])
        visit = scripts[0]["visits"][0]
        self.assertTrue(visit["call_path"][0]["standalone"])
        self.assertTrue(all(loop["status"] == "UNKNOWN" for loop in visit["loops"]))
        self.assertIn("caller and arguments unknown", visit["loops"][0]["reasons"][0]["reason"])
        self.assertEqual(summary["timed_variable_object_loops_unknown"], 2)

    def test_unrolling_is_bounded(self):
        items = [
            (bytes([0x1A]) + local(0) + word(341), "Local[0] = 341;"),
            (bytes([0x85]) + local(0) + bytes([0xFF]), "drawObject(Local[0]);", "top"),
            (bytes([0x80]), "breakHere();"),
            (bytes([0x46]) + local(0), "Local[0]++;"),
            (jump_to("top", bytes([0x18])), label_text("goto {};", "top")),
            (bytes([0xA0]), "stopObjectCode();")]
        runs, scripts, _ = self.analyse([script_row("entry", items)])
        loop = scripts[0]["visits"][0]["loops"][0]
        self.assertEqual(loop["status"], "UNKNOWN")
        self.assertIn(f"{script_loops.MAX_DRAWS} object operations", loop["reasons"][0]["reason"])

    def test_cycle_marks_a_repeating_flipbook(self):
        items = [
            (bytes([0x1A]) + local(0) + word(341), "Local[0] = 341;", "start"),
            (bytes([0x85]) + local(0) + bytes([0xFF]), "drawObject(Local[0]);", "top"),
            (bytes([0x80]), "breakHere();"),
            (bytes([0x46]) + local(0), "Local[0]++;"),
            (jump_to("top", bytes([0x44]) + local(0) + word(343)), label_text("unless (Local[0] > 343) goto {};", "top")),
            (jump_to("start", bytes([0x18])), label_text("goto {};", "start")),
            (bytes([0xA0]), "stopObjectCode();")]
        runs, _, _ = self.analyse([script_row("entry", items)])
        first = next(run for run in runs if run["object"] == 341)
        self.assertTrue(first["repeats"])
        # The repeat is found at the inner loop, one draw in: the period is 342, 343, 341.
        self.assertEqual([step["state"] for step in first["steps"]], [0, 0, 1])
        self.assertEqual(first["block_ms"], 300)
        self.assertEqual(sorted({run.get("lead_in_operations", 0) for run in runs}), [1])

    def test_polling_wait_loop_is_passed_as_an_unknown_wait(self):
        items = [
            (bytes([0x80]), "breakHere();", "wait"),
            (bytes([0x68]) + word(0) + bytes([201]), "VAR_RESULT = isScriptRunning(201);"),
            (jump_to("wait", bytes([0x28]) + word(0)), label_text("unless (!VAR_RESULT) goto {};", "wait")),
            (bytes([0x1A]) + local(0) + word(341), "Local[0] = 341;"),
            *FLIPBOOK_208]
        runs, scripts, _ = self.analyse([script_row("entry", items)])
        self.assertEqual(sorted({run["object"] for run in runs}), [341, 342, 343])
        assumptions = next(run for run in runs if run["object"] == 341)["assumptions"]
        self.assertTrue(any(item.get("wait_loop") for item in assumptions))


class BranchRecordTests(unittest.TestCase):
    def test_call_path_records_the_class_test_a_script_was_started_under(self):
        """MI1 Room 28 local 210's shape: classOfIs(Local[0],[134]) picks local 209, else 208."""
        caller = script_row("local", [
            (bytes([0x1A]) + local(0) + word(341), "Local[0] = 341;"),
            (jump_to("other", bytes([0x9D]) + local(0) + bytes([0x01]) + word(134) + bytes([0xFF])),
             label_text("unless (classOfIs(Local[0],[134])) goto {};", "other")),
            start_script(209, [("local", 0)], "startScript(209,[Local[0]]);"),
            (jump_to("end", bytes([0x18])), label_text("goto {};", "end")),
            start_script(208, [("local", 0)], "startScript(208,[Local[0]]);", ) + ("other",),
            (bytes([0xA0]), "stopObjectCode();", "end"),
        ], script_id=210)
        entry = script_row("entry", [start_script(210, [], "startScript(210,[]);"),
                                     (bytes([0xA0]), "stopObjectCode();")])
        flip_209 = script_row("local", FLIPBOOK_208, script_id=209)
        runs, _, _ = analyse([entry, caller, flip_209, script_row("local", FLIPBOOK_208, script_id=208)],
                             rects(), 5)
        steps = {run["script"]: run["call_path"][-1] for run in runs}
        self.assertEqual(steps["room 28 local 209"]["argument_names"], ["Local[0]"])
        self.assertEqual([(item["condition"], item["jump"]) for item in steps["room 28 local 209"]["under"]],
                         [("unless (classOfIs(Local[0],[134])) goto 0017;", "not_taken")])
        self.assertEqual([item["jump"] for item in steps["room 28 local 208"]["under"]], ["taken"])


class RandomFlipbookTests(unittest.TestCase):
    def test_random_draw_each_pass_is_recorded_and_reaches_the_kit(self):
        """MI1 Room 28 local 200's shape: Local[0] = getRandomNr(2) + 325; drawObject; breakHere; loop."""
        fire = script_row("local", [
            (bytes([0xAC]) + local(0) + bytes([0x06, 0x16]) + word(0) + bytes([2, 0x01]) + word(325)
             + bytes([0x02, 0xFF]), "Exprmode Local[0] = (<VAR_RESULT = getRandomNr(2)> + 325);", "top"),
            (bytes([0x85]) + local(0) + bytes([0xFF]), "drawObject(Local[0]);"),
            (bytes([0x80]), "breakHere();"),
            (jump_to("top", bytes([0x18])), label_text("goto {};", "top")),
            (bytes([0xA0]), "stopObjectCode();"),
        ], script_id=200)
        entry = script_row("entry", [start_script(200, [], "startScript(200,[]);"),
                                     (bytes([0xA0]), "stopObjectCode();")])
        _, scripts, _ = analyse([entry, fire], rects((325, 326, 327)), 5)
        record = next(row for row in scripts if row["script"] == "room 28 local 200")
        draws = record["visits"][0]["random_draws"]
        self.assertEqual([(draw["objects"], draw["period_ms"], draw["source"]) for draw in draws],
                         [([325, 326, 327], 100, "getRandomNr(2)")])
        from scummbucket.room_kit_assembly import room_sequences
        document = {"sequences": [], "counted_loops": {"scripts": scripts}}
        runs = room_sequences(document, 28)
        inventory = {"rooms": {"28": {"objects": [
            {"object": obj, "has_image": True, "image_states": 1, "role": "scenery"} for obj in (325, 326, 327)]}}}
        found = suggested_keyframes(runs, inventory, 28)
        self.assertEqual(sorted(found), [325, 326, 327])
        self.assertIn("random one of 3 pieces", found[325]["description"])
        self.assertIn("AUTHORED", found[325]["description"])
        # Exactly one piece shows in every pass.
        repeat = found[325]["repeat_ms"]
        for time in range(0, repeat, 100):
            shown = [obj for obj in (325, 326, 327)
                     if [state for at, state in found[obj]["keyframes"] if at <= time][-1]]
            self.assertEqual(len(shown), 1, time)


class LibraryTests(unittest.TestCase):
    def test_loop_runs_reach_the_existing_readers(self):
        entry = script_row("entry", [start_script(208, [341], "startScript(208,[341]);"),
                                     (bytes([0xA0]), "stopObjectCode();")])
        runs, scripts, summary = analyse([entry, script_row("local", FLIPBOOK_208, script_id=208)], rects(), 5)
        document = {"schema": SCHEMA, "game": "test", "edition": "synthetic", "entry_states": {"28": {
            "settled": {"341": {"state": 1, "script": "room 28 entry"}}, "conditional": []}},
            "sequences": runs, "counted_loops": {"scripts": scripts}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test-synthetic" / "object-states.json"
            path.parent.mkdir()
            path.write_text(json.dumps(document), encoding="utf-8")
            library = ObjectStateLibrary(folder)
            self.assertEqual(library.errors, [])
            self.assertEqual(library.entered("test", "synthetic", 28), {341: {"state": 1, "script": "room 28 entry"}})
            found = library.room_sequences("test", "synthetic", 28)
            self.assertEqual(len(found), 3)
            self.assertEqual(library.counted_loops("test", "synthetic", 28)[0]["script"], "room 28 local 208")
            self.assertEqual(library.counted_loops("test", "synthetic", 99), [])
        inventory = {"rooms": {"28": {"objects": [
            {"object": obj, "has_image": True, "image_states": 1, "role": "scenery"} for obj in (341, 342, 343)]}}}
        keyframes = suggested_keyframes(found, inventory, 28)
        self.assertEqual(keyframes[341]["keyframes"], [(0, 1), (100, 0), (200, 0), (300, 0), (400, 0), (500, 1)])


if __name__ == "__main__":
    unittest.main()
