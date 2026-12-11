"""Room phases (guards, variable writers, external operations, walks) from synthetic SCUMM v5 bytes
and descumm-style text. No game data."""

import copy
import unittest

from scummbucket import room_phases
from scummbucket.object_states import rectangles, scene_evidence
from scummbucket.script_relationships import decode_condition, object_events


def word(n):
    return (n & 0xFFFF).to_bytes(2, "little")


def var(n):
    return word(n)


def bit(n):
    return word(0x8000 | n)


def jump_to(label, prefix):
    """A conditional or unconditional jump: the offset is relative to the end of the instruction."""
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


def to(template, label):
    return lambda labels: template.format(f"{labels[label]:04X}")


def script_row(kind, items, room=None, script_id=None, **extra):
    body, text = assemble(items)
    events = object_events(body, text, 5)
    if kind == "global":
        label = f"global {script_id}"
    elif kind == "verb":
        label = f"room {room} object {extra['object']} verbs"
    else:
        label = f"room {room} {kind}" + (f" {script_id}" if script_id is not None else "")
    return dict(kind=kind, room=room, id=script_id, label=label, status="verified", events=events, raw=body,
                body_start=0, **extra)


STOP = (bytes([0xA0]), "stopObjectCode();")

# Room 28 entry: if Var[200] == 3 the pirates (actor 3, costume 24) else object 341 is reset;
# then starts local 201 unless Bit[10].
ENTRY_28 = [
    (jump_to("else", bytes([0x48]) + var(200) + word(3)), to("unless (Var[200] == 3) goto {};", "else")),
    (bytes([0x13, 3, 0x01, 24, 0xFF]), "ActorOps(3,[Costume(24)]);"),
    (bytes([0x2D, 3, 28]), "putActorInRoom(3,28);"),
    (bytes([0x01, 3]) + word(440) + word(132), "putActor(3,440,132);"),
    (jump_to("after_else", bytes([0x18])), to("goto {};", "after_else")),
    (bytes([0x07]) + word(341) + bytes([0]), "setState(341,0);", "else"),
    (jump_to("end", bytes([0xA8]) + bit(10)), to("unless (Bit[10]) goto {};", "end"), "after_else"),
    (bytes([0x0A, 201, 0xFF]), "startScript(201,[]);"),
    (bytes([0xA0]), "stopObjectCode();", "end"),
]

# Room 28 local 201: two walks of actor 3 after a putActor, only while !Bit[11].
LOCAL_201 = [
    (bytes([0x01, 3]) + word(100) + word(120), "putActor(3,100,120);"),
    (jump_to("end", bytes([0x28]) + bit(11)), to("unless (!Bit[11]) goto {};", "end")),
    (bytes([0x1E, 3]) + word(300) + word(130), "walkActorTo(3,300,130);"),
    (bytes([0x1E, 3]) + word(320) + word(131), "walkActorTo(3,320,131);"),
    (bytes([0xA0]), "stopObjectCode();", "end"),
]

# Global 50: sets Var[200] = 3, puts actor 5 in room 28, and opens object 378 (room 41) when it
# is still in its room (getObjectOwner(378) == 15).
GLOBAL_50 = [
    (bytes([0x1A]) + var(200) + word(3), "Var[200] = 3;"),
    (bytes([0x2D, 5, 28]), "putActorInRoom(5,28);"),
    (bytes([0x01, 5]) + word(10) + word(20), "putActor(5,10,20);"),
    (bytes([0x10]) + var(0) + word(378), "VAR_RESULT = getObjectOwner(378);"),
    (jump_to("end", bytes([0x48]) + var(0) + word(15)), to("unless (VAR_RESULT == 15) goto {};", "end")),
    (bytes([0x07]) + word(378) + bytes([1]), "setState(378,1);"),
    (bytes([0xA0]), "stopObjectCode();", "end"),
]

# Room 41 object 378 verb 9: sets Bit[10].
VERB_378 = [
    (bytes([0x1A]) + bit(10) + word(1), "Bit[10] = 1;"),
    STOP,
]


def inventory():
    def objects(numbers):
        return [{"object": obj, "name": f"object {obj}", "role": "scenery", "position": [8 * i, 16], "size": [8, 8],
                 "has_image": True, "image_states": 2, "initial_state": 0, "image_sha256": None}
                for i, obj in enumerate(numbers)]

    return {"game": "test", "edition": "synthetic",
            "rooms": {"28": {"name": "bar", "objects": objects((341,))},
                      "41": {"name": "kitchen", "objects": objects((378,))}}}


def rows():
    return [script_row("entry", ENTRY_28, room=28),
            script_row("local", LOCAL_201, room=28, script_id=201),
            script_row("global", GLOBAL_50, script_id=50),
            script_row("verb", VERB_378, room=41, object=378, verb_entries=[{"verb": 9, "chunk_offset": 0}])]


def build():
    items = rows()
    inv = inventory()
    document, _ = scene_evidence(items, inv, {}, {"references": {}})
    before = copy.deepcopy(document)
    summary = room_phases.annotate(document, items, 5, rectangles(inv), inv)
    return document, before, summary


def short(guard):
    return [(item.get("variable"), item.get("test"), item.get("value"), item["branch"]) for item in guard]


class ConditionTests(unittest.TestCase):
    def test_v4_if_state_reads_object_state_and_jump(self):
        # script_v4.cpp o4_ifState: object word, state byte, jump word.
        raw = bytes([0x0F]) + word(324) + bytes([1]) + word(5)
        item = decode_condition(raw, 0, len(raw), 0x0F, "unless (getState(324) == 1) goto 000B;", 4)
        self.assertTrue(item["verified"])
        self.assertEqual((item["test"], item["object"]["value"], item["value"]["value"], item["target"]), ("state", 324, 1, 11))

    def test_class_of_is_lists_set_and_clear_classes(self):
        # script_v5.cpp o5_ifClassOfIs: object, class list (0x80 = must be set), jump.
        raw = bytes([0x1D]) + word(331) + bytes([0x01]) + word(0x80 | 6) + bytes([0xFF]) + word(0)
        item = decode_condition(raw, 0, len(raw), 0x1D, "unless (classOfIs(331,[134])) goto 0009;", 5)
        self.assertTrue(item["verified"])
        self.assertEqual(item["test"], "class")
        self.assertEqual((item["object"]["value"], [c["value"] for c in item["classes"]]), (331, [134]))

    def test_owner_probe_names_the_object(self):
        raw = bytes([0x10]) + var(0) + word(378)
        item = decode_condition(raw, 0, len(raw), 0x10, "VAR_RESULT = getObjectOwner(378);", 5)
        self.assertTrue(item["verified"])
        self.assertEqual((item["probe"], item["object"]["value"]), ("owner", 378))

    def test_disagreeing_text_is_not_verified(self):
        raw = bytes([0x0F]) + word(324) + bytes([1]) + word(5)
        self.assertFalse(decode_condition(raw, 0, len(raw), 0x0F, "unless (getState(325) == 1) goto 000B;", 4)["verified"])


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.game = room_phases.Game(rows(), 5)

    def test_then_and_goto_else_branches(self):
        entry = self.game.by_label["room 28 entry"]
        actor_ops = next(event for event in entry["events"] if event.get("operation") == "actorOps")
        set_state = next(event for event in entry["events"] if event.get("operation") == "setState")
        self.assertEqual(short(self.game.guard("room 28 entry", actor_ops["offset"])), [("Var[200]", "==", 3, "then")])
        guard = self.game.guard("room 28 entry", set_state["offset"])
        self.assertEqual(short(guard), [("Var[200]", "==", 3, "else")])
        self.assertEqual(guard[0]["else_kind"], "goto")
        self.assertEqual(guard[0]["evidence"], room_phases.ALIGNED)

    def test_truthy_and_falsy_bits(self):
        entry = self.game.by_label["room 28 entry"]
        start = next(event for event in entry["events"] if event.get("operation") == "startScript")
        self.assertEqual(short(self.game.guard("room 28 entry", start["offset"])), [("Bit[10]", "truthy", None, "then")])
        local = self.game.by_label["room 28 local 201"]
        walk = next(event for event in local["events"] if event.get("operation") == "walkActorTo")
        self.assertEqual(short(self.game.guard("room 28 local 201", walk["offset"])), [("Bit[11]", "falsy", None, "then")])

    def test_owner_probe_becomes_the_condition(self):
        row = self.game.by_label["global 50"]
        event = next(event for event in row["events"] if event.get("operation") == "setState")
        (condition,) = self.game.guard("global 50", event["offset"])
        self.assertEqual((condition["variable"], condition["test"], condition["value"]), ("Owner[378]", "owner", 15))
        self.assertEqual(condition["text"], "(getObjectOwner(378) == 15)")
        self.assertEqual(condition["evidence"], room_phases.ALIGNED)
        self.assertEqual(self.game.guards["global 50"].disagreements(), 0)

    def test_after_stop_else_region(self):
        events = [{"offset": 0, "kind": "control", "operation": "goto", "text": "unless (Bit[1]) goto 0004;",
                   "target": 4},
                  {"offset": 2, "kind": "control", "operation": "stopObjectCode", "text": "stopObjectCode();"},
                  {"offset": 4, "kind": "object", "operation": "setState", "text": "setState(1,1);"},
                  {"offset": 8, "kind": "control", "operation": "stopObjectCode", "text": "stopObjectCode();"}]
        found = room_phases.regions({"events": events}, lambda index: {"variable": "Bit[1]"})
        self.assertIn((2, 4, {"variable": "Bit[1]"}, "then", None), found)
        self.assertIn((4, 9, {"variable": "Bit[1]"}, "else", "after_stop"), found)

    def test_backward_jumps_are_not_guards(self):
        events = [{"offset": 0, "kind": "object", "operation": "setState", "text": "setState(1,1);"},
                  {"offset": 4, "kind": "control", "operation": "goto", "text": "unless (Bit[1]) goto 0000;",
                   "target": 0}]
        self.assertEqual(room_phases.regions({"events": events}, lambda index: {}), [])

    def test_rewritten_variable_is_flagged(self):
        items = [(jump_to("end", bytes([0x48]) + var(193) + word(1)), to("unless (Var[193] == 1) goto {};", "end")),
                 (bytes([0x1A]) + var(193) + word(2), "Var[193] = 2;"),
                 (bytes([0x07]) + word(341) + bytes([1]), "setState(341,1);"),
                 (bytes([0xA0]), "stopObjectCode();", "end")]
        game = room_phases.Game([script_row("local", items, room=28, script_id=205)], 5)
        row = game.by_label["room 28 local 205"]
        event = next(event for event in row["events"] if event.get("operation") == "setState")
        (condition,) = game.guard("room 28 local 205", event["offset"])
        self.assertEqual(condition["rewritten_at"], [7])


class DocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document, cls.before, cls.summary = build()
        cls.room = cls.document["room_context"]["28"]

    def test_existing_fields_keep_their_values(self):
        for room, context in self.before["room_context"].items():
            after = self.document["room_context"][room]
            for key, value in context.items():
                if isinstance(value, list):
                    self.assertEqual(len(after[key]), len(value))
                    for old, new in zip(value, after[key]):
                        self.assertEqual({k: v for k, v in new.items() if k in old}, old)
                else:
                    self.assertEqual(after[key], value)
        for key in ("actors", "verbs", "object_handlers"):
            self.assertEqual(self.document[key], self.before[key])

    def test_own_operations_carry_guards(self):
        costume = next(record for record in self.room["actors"] if record["operation"] == "actorOps")
        self.assertEqual(short(costume["guard"]), [("Var[200]", "==", 3, "then")])
        self.assertTrue(costume["conditional"])
        started = self.room["locals_started"][0]
        self.assertEqual(short(started["guard"]), [("Bit[10]", "truthy", None, "then")])
        # A started local's operations carry the call site's guard first, marked with the caller.
        walk = next(record for record in self.room["actors"] if record["operation"] == "walkActorTo")
        self.assertEqual(short(walk["guard"]), [("Bit[10]", "truthy", None, "then"), ("Bit[11]", "falsy", None, "then")])
        self.assertEqual(walk["guard"][0]["script"], "room 28 entry")

    def test_variable_writers_name_scripts_and_verbs(self):
        writers = self.document["variable_writers"]
        (write,) = writers["Var[200]"]
        self.assertEqual((write["script"], write["value"], write["conditional"]), ("global 50", 3, False))
        (verb,) = writers["Bit[10]"]
        self.assertEqual(verb["script"], "room 41 object 378 verbs")
        self.assertEqual(verb["verb"]["object"], 378)
        self.assertEqual(verb["verb"]["verb"], 9)

    def test_external_operations_follow_put_actor_in_room_and_object_rooms(self):
        external = self.room["external"]
        put = next(record for record in external if record["operation"] == "putActor")
        self.assertEqual((put["source_script"], put["actor"], put["x"], put["y"]), ("global 50", 5, 10, 20))
        self.assertEqual(put["trigger"], "global")
        self.assertEqual(put["call_path"], ["global 50"])
        kitchen = self.document["room_context"]["41"]
        self.assertTrue(kitchen["no_entry_script"])
        (state,) = [record for record in kitchen["external"] if record["operation"] == "setState"]
        self.assertEqual(short(state["guard"]), [("Owner[378]", "owner", 15, "then")])
        self.assertEqual(self.summary["external_operations_per_room"], {"28": 2, "41": 1})

    def test_walk_destinations_in_order_with_starting_mark(self):
        walks = [walk for walk in self.room["walk_destinations"] if walk["actor"] == 3]
        self.assertEqual([(walk["order"], walk["x"], walk["y"], walk["last_in_script"]) for walk in walks],
                         [(1, 300, 130, False), (2, 320, 131, True)])
        self.assertEqual(walks[0]["starting_mark"]["x"], 100)

    def test_phase_variables_and_summary(self):
        variables = {item["variable"]: item for item in self.room["phase_variables"]}
        self.assertEqual(variables["Var[200]"]["values"], [3])
        self.assertGreaterEqual(variables["Var[200]"]["operations"], 4)
        self.assertFalse(self.room["script_composed"])
        self.assertEqual(self.summary["condition_text_disagreements"], 0)
        self.assertEqual(self.summary["compare_text_disagreements"], 0)
        self.assertEqual(self.summary["operations_with_unknown_guard_by_reason"], {})


class CompositionTests(unittest.TestCase):
    def test_positioned_draws_set_the_flag_and_variable_objects_do_not(self):
        guard = [{"variable": "Var[263]", "test": "==", "value": 1, "branch": "then"}]
        positioned, variable, names = room_phases.composition([
            {"script": "room 39 local 200", "offset": 4, "operation": "drawObject", "object": 500, "x": 40, "y": 8,
             "guard": guard},
            {"script": "room 39 local 201", "offset": 9, "operation": "setState",
             "object": {"variable": "Local[0]"}, "state": 1}])
        self.assertEqual([(item["object"], item["x"], item["guard_variables"]) for item in positioned],
                         [(500, 40, ["Var[263]"])])
        self.assertEqual(variable[0]["variables"], ["Local[0]"])
        self.assertIn("Var[263]", names)

    def test_phase_variables_need_two_operations_and_skip_locals(self):
        records = [{"guard": [{"variable": "Bit[5]", "test": "truthy"}, {"variable": "Local[0]", "test": "=="}]},
                   {"guard": [{"variable": "Bit[5]", "test": "falsy"}, {"variable": "Var[9]", "test": "==", "value": 2}]}]
        self.assertEqual(room_phases.phase_variables(records),
                         [{"variable": "Bit[5]", "operations": 2, "values": [], "tests": ["falsy", "truthy"]}])


if __name__ == "__main__":
    unittest.main()
