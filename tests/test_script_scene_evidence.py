"""Actors, verbs, handlers and room context from synthetic script bytes and descumm text (no game data)."""

import json
from pathlib import Path
import tempfile
import unittest

from scummbucket import script_scene_evidence as scene
from scummbucket.object_states import READABLE_SCHEMAS, SCHEMA, ObjectStateLibrary
from scummbucket.script_relationships import animation_command, object_events, split_top


def name_bytes(text):
    return list(text.encode("latin-1")) + [0]


def row(kind, events, room=13, **extra):
    label = {"entry": f"room {room} entry", "global": f"global {extra.get('id')}",
             "verb": f"room {room} object {extra.get('object')} verbs"}.get(kind, f"room {room} {kind} {extra.get('id')}")
    return dict(kind=kind, room=None if kind == "global" else room, status="verified", events=events,
                label=label, **extra)


# v5: ActorOps(6,[Init(),Costume(16),TalkColor(10),Name("Largo")]); putActorInRoom(6,13);
#     putActor(6,135,109); animateCostume(6,248); stopObjectCode
V5_ACTOR = bytes([0x13, 6, 0x08, 0x01, 16, 0x0C, 10, 0x0D] + name_bytes("Largo") + [0xFF,
                  0x2D, 6, 13,
                  0x01, 6, 135, 0, 109, 0,
                  0x11, 6, 248,
                  0x00])
V5_ACTOR_TEXT = """[0000] (13) ActorOps(6,[Init(),Costume(16),TalkColor(10),Name("Largo")]);
[000F] (2D) putActorInRoom(6,13);
[0012] (01) putActor(6,135,109);
[0018] (11) animateCostume(6,248);
[001B] (00) stopObjectCode();
END"""


class DecodeTests(unittest.TestCase):
    def test_v5_actor_ops_and_placement(self):
        events = object_events(V5_ACTOR, V5_ACTOR_TEXT, 5)
        ops, room, put, animate, _ = events
        self.assertEqual((ops["kind"], ops["operation"]), ("actor", "actorOps"))
        self.assertEqual([sub["name"] for sub in ops["subops"]], ["Init", "Costume", "TalkColor", "Name"])
        self.assertEqual(ops["subops"][3]["operands"][0], {"mode": "string", "value": "Largo", "escapes": False})
        self.assertTrue(ops["text_agrees"] and ops["string_agrees"])
        self.assertEqual(room["operands"]["room"], {"mode": "constant", "value": 13})
        self.assertEqual((put["operands"]["x"]["value"], put["operands"]["y"]["value"]), (135, 109))
        self.assertTrue(all(event["text_agrees"] for event in (room, put, animate)))

    def test_v4_actor_ops_use_the_small_header_convert_table(self):
        # script_v5.cpp o5_actorOps: raw 14 -> TalkColor, raw 19 -> Scale (one byte in v4), raw 15 -> Name.
        body = bytes([0x13, 3, 0x01, 5, 0x0E, 15, 0x13, 200, 0x0F] + name_bytes("Otis") + [0xFF, 0xA0])
        text = '[0000] (13) ActorOps(3,[Costume(5),TalkColor(15),Scale(200),Name("Otis")]);\n[000F] (A0) stopObjectCode();\nEND'
        ops, _ = object_events(body, text, 4)
        self.assertEqual([sub["key"] for sub in ops["subops"]], ["costume", "talk_color", "scale", "name"])
        self.assertEqual(ops["subops"][2]["operands"], [{"mode": "constant", "value": 200}])
        self.assertTrue(ops["text_agrees"] and ops["string_agrees"])
        # Read as v5 the same bytes are not this instruction: raw 15 is no v5 subopcode.
        self.assertIn("decode_error", object_events(body, text, 5)[0])

    def test_verb_ops_with_name_key_and_position(self):
        body = bytes([0x7A, 8, 0x09, 0x02] + name_bytes("Look at") + [0x12, 108, 0x05, 72, 0, 171, 0, 0x06, 0xFF, 0x00])
        text = ('[0000] (7A) VerbOps(8,[New(),Text("Look at"),Key(108),SetXY(72,171),On()]);\n'
                "[0015] (00) stopObjectCode();\nEND")
        verb, _ = object_events(body, text, 5)
        self.assertEqual(verb["kind"], "verb")
        self.assertEqual([sub["key"] for sub in verb["subops"]], ["new", "name", "key", "position", "on"])
        self.assertTrue(verb["text_agrees"] and verb["string_agrees"])

    def test_signed_words_cutscene_calls_and_script_stops(self):
        body = bytes([0x24, 0x10, 0x03, 85, 0xFF, 0xFF, 0xFF, 0xFF,
                      0x40, 0x01, 2, 0, 0xFF,
                      0xC0,
                      0x37, 0xF1, 0x01, 250, 0x01, 174, 0, 0xFF,
                      0x62, 60,
                      0x00])
        text = ("[0000] (24) loadRoomWithEgo(784,85,-1,-1);\n[0008] (40) cutscene([2]);\n[000D] (C0) endCutscene();\n"
                "[000E] (37) startObject(497,250,[174]);\n[0016] (62) stopScript(60);\n[0018] (00) stopObjectCode();\nEND")
        load, cut, end, start, stop, _ = object_events(body, text, 5)
        self.assertEqual((load["operands"]["x"]["value"], load["operands"]["y"]["value"]), (-1, -1))
        self.assertTrue(load["text_agrees"] and cut["text_agrees"] and end["text_agrees"])
        self.assertEqual(cut["args"], [{"mode": "constant", "value": 2}])
        self.assertEqual((start["object"], start["verb"]), (497, 250))
        self.assertNotIn("script", start)  # the object number is not a script number
        self.assertTrue(start["text_agrees"])
        self.assertEqual((stop["kind"], stop["operands"]["script"]["value"]), ("script", 60))

    def test_disagreement_is_recorded_not_raised(self):
        body = bytes([0x13, 6, 0x01, 16, 0x0D] + name_bytes("Largo") + [0xFF, 0x00])
        wrong_number = '[0000] (13) ActorOps(6,[Costume(17),Name("Largo")]);\n[000C] (00) stopObjectCode();\nEND'
        wrong_name = '[0000] (13) ActorOps(6,[Costume(16),Name("Large")]);\n[000C] (00) stopObjectCode();\nEND'
        self.assertFalse(object_events(body, wrong_number, 5)[0]["text_agrees"])
        event = object_events(body, wrong_name, 5)[0]
        self.assertTrue(event["text_agrees"])
        self.assertFalse(event["string_agrees"])
        truncated = bytes([0x13, 6, 0x01, 16, 0x00])  # no 0xFF before descumm's next start
        event = object_events(truncated, "[0000] (13) ActorOps(6,[Costume(16)]);\n[0004] (00) stopObjectCode();\nEND", 5)[0]
        self.assertIn("decode_error", event)
        self.assertFalse(scene.verified(event))

    def test_escaped_strings_are_not_compared(self):
        body = bytes([0x13, 6, 0x0D, ord("A"), 0xFF, 0x04, 0x10, 0x00, 0, 0xFF, 0x00])
        text = '[0000] (13) ActorOps(6,[Name("A" + getName(Var[16]))]);\n[000A] (00) stopObjectCode();\nEND'
        event = object_events(body, text, 5)[0]
        self.assertTrue(event["text_agrees"])
        self.assertIsNone(event["string_agrees"])
        self.assertTrue(event["subops"][0]["operands"][0]["escapes"])

    def test_animation_command_follows_actor_animate_actor(self):
        self.assertEqual(animation_command(252), {"command": "stop_walking"})
        self.assertEqual(animation_command(248), {"command": "set_direction", "direction": 270})
        self.assertEqual(animation_command(246), {"command": "turn_to_direction", "direction": 180})
        self.assertEqual(animation_command(12), {"command": "start_animation", "frame": 12})

    def test_split_top_respects_quotes_and_brackets(self):
        self.assertEqual(split_top('6,[Name("a, b"),Palette(1,2)]'), ["6", '[Name("a, b"),Palette(1,2)]'])


class AnalysisTests(unittest.TestCase):
    def test_costume_gets_name_room_position_and_talk_colour(self):
        setups = scene.actor_setups([row("local", object_events(V5_ACTOR, V5_ACTOR_TEXT, 5), id=201)])
        (setup,) = setups
        self.assertEqual(setup["records"][1]["costume_in_script"]["costume"], 16)
        costumes = scene.costume_summaries(setups, {13: "largos"})
        largo = costumes["16"]
        self.assertEqual(largo["distinct_names"], ["Largo"])
        self.assertEqual(largo["names"][0]["link"], "same_instruction")
        self.assertEqual(largo["distinct_rooms"], [13])
        self.assertEqual(largo["rooms"][0]["link"], "same_script_order")
        self.assertEqual((largo["positions"][0]["x"], largo["positions"][0]["room_id"]), (135, 13))
        self.assertEqual(largo["talk_colors"][0]["value"], 10)
        animate = setup["records"][3]
        self.assertEqual(animate["animation_command"]["command"], "set_direction")
        self.assertEqual(scene.actor_summaries(setups)["6"]["names"], {"Largo": 1})

    def test_a_variable_costume_breaks_the_link(self):
        body = bytes([0x13, 6, 0x01, 16, 0xFF, 0x13, 6, 0x81, 0x64, 0x00, 0xFF, 0x2D, 6, 13, 0x00])
        text = ("[0000] (13) ActorOps(6,[Costume(16)]);\n[0005] (13) ActorOps(6,[Costume(Var[100])]);\n"
                "[000B] (2D) putActorInRoom(6,13);\n[000E] (00) stopObjectCode();\nEND")
        setups = scene.actor_setups([row("local", object_events(body, text, 5), id=200)])
        self.assertNotIn("costume_in_script", setups[0]["records"][2])
        self.assertEqual(scene.costume_summaries(setups)["16"]["rooms"], [])

    def test_verb_table_names_roles_and_keys(self):
        body = bytes([0x7A, 8, 0x09, 0x02] + name_bytes("Look at") + [0x12, 108, 0x05, 72, 0, 171, 0, 0x06, 0xFF,
                      0x7A, 130, 0x09, 0x02] + name_bytes("with") + [0x07, 0xFF,
                      0xFA, 0x64, 0x00, 0x07, 0xFF, 0x00])
        text = ('[0000] (7A) VerbOps(8,[New(),Text("Look at"),Key(108),SetXY(72,171),On()]);\n'
                '[0015] (7A) VerbOps(130,[New(),Text("with"),Off()]);\n'
                "[0020] (FA) VerbOps(Var[100],[Off()]);\n[0025] (00) stopObjectCode();\nEND")
        table, variable = scene.verb_table([row("global", object_events(body, text, 5), id=4)])
        self.assertEqual(variable, 1)
        self.assertEqual((table["8"]["name"], table["8"]["role"]), ("Look at", "interface"))
        self.assertEqual(table["8"]["keys"], [{"code": 108, "char": "l"}])
        self.assertEqual(table["8"]["positions"], [[72, 171]])
        self.assertEqual((table["130"]["name"], table["130"]["role"]), ("with", "sentence_word"))

    def test_object_handlers_map_verbs_to_ordered_events(self):
        # VERB table entries are 8 -> 0, 10 -> 9 (offsets relative to the verb chunk as here).
        body = bytes([0x07, 0x0A, 0x00, 1, 0x1C, 7, 0x80, 0x00,
                      0xA8, 0x01, 0x80, 0x04, 0x00, 0x07, 0x0B, 0x00, 2, 0x00])
        text = ("[0000] (07) setState(10,1);\n[0004] (1C) startSound(7);\n[0006] (80) breakHere();\n"
                "[0007] (00) stopObjectCode();\n[0008] (A8) unless (Bit[1]) goto 0011;\n[000D] (07) setState(11,2);\n"
                "[0011] (00) stopObjectCode();\nEND")
        events = object_events(body, text, 5)
        verb_row = row("verb", events, object=10, verb_entries=[{"verb": 8, "chunk_offset": 0},
                                                               {"verb": 10, "chunk_offset": 8}])
        handlers, counts = scene.object_handlers([verb_row], {"8": {"name": "Look at"}})
        look, talk = handlers["13:10"]["handlers"]
        self.assertEqual((look["verb_name"], look["offset"], look["end"]), ("Look at", 0, 8))
        self.assertEqual([event["operation"] for event in look["events"]],
                         ["setState", "startSound", "breakHere", "stopObjectCode"])
        self.assertTrue(all(event["unconditional"] for event in look["events"]))
        self.assertEqual(talk["events"][1]["operation"], "setState")
        self.assertFalse(talk["events"][1]["unconditional"])
        self.assertIsNone(talk["verb_name"])
        self.assertEqual(counts["handlers"], 2)

    def test_room_context_follows_started_local_scripts(self):
        entry = bytes([0x0A, 200, 0xFF, 0x1C, 3, 0x00])
        entry_text = "[0000] (0A) startScript(200,[]);\n[0003] (1C) startSound(3);\n[0005] (00) stopObjectCode();\nEND"
        local = bytes([0x13, 6, 0x01, 16, 0xFF, 0x80, 0x01, 6, 135, 0, 109, 0, 0x00])
        local_text = ("[0000] (13) ActorOps(6,[Costume(16)]);\n[0005] (80) breakHere();\n"
                      "[0006] (01) putActor(6,135,109);\n[000C] (00) stopObjectCode();\nEND")
        rows = [row("entry", object_events(entry, entry_text, 5)), row("local", object_events(local, local_text, 5), id=200)]
        setups = scene.actor_setups(rows)
        rooms = scene.room_context(rows, setups, {13: "largos"})
        context = rooms[13]
        self.assertEqual(context["sound_starts"][0]["sound"], 3)
        self.assertFalse(context["sound_starts"][0]["conditional"])
        put = context["actors"][1]
        self.assertEqual((put["operation"], put["x"], put["costume_in_script"]["costume"]), ("putActor", 135, 16))
        self.assertTrue(put["after_first_yield"])
        self.assertEqual(context["locals_started"][0]["script"], 200)

    def test_room_scroll_and_camera_in_room_context(self):
        # MI1 Room 51 shape (v4): RoomScroll(224,272); setCameraAt(224); actorFollowCamera(VAR_EGO).
        entry = bytes([0x33, 0x01, 224, 0, 16, 1, 0x32, 224, 0, 0xD2, 1, 0, 0x00])
        entry_text = ("[0000] (33) RoomScroll(224,272);\n[0006] (32) setCameraAt(224);\n"
                      "[0009] (D2) actorFollowCamera(VAR_EGO);\n[000C] (00) stopObjectCode();\nEND")
        events = object_events(entry, entry_text, 4)
        scroll, camera, follow, _ = events
        self.assertEqual((scroll["kind"], scroll["operation"]), ("camera", "roomScroll"))
        self.assertEqual((scroll["operands"]["min_x"]["value"], scroll["operands"]["max_x"]["value"]), (224, 272))
        self.assertTrue(scroll["text_agrees"] and camera["text_agrees"])
        self.assertEqual(camera["operands"]["x"], {"mode": "constant", "value": 224})
        self.assertEqual(follow["operands"]["actor"]["mode"], "variable")
        context = scene.room_context([row("entry", events, room=51)], [])[51]
        self.assertEqual([item["operation"] for item in context["camera"]],
                         ["roomScroll", "setCameraAt", "actorFollowCamera"])
        view = scene.camera_view(context["camera"], 432)
        self.assertEqual((view["min_x"], view["max_x"], view["visible_x"]), (224, 272, [64, 432]))
        self.assertEqual(view["default"], {"min_x": 160, "max_x": 272})
        # o5_roomOps clamps into [half screen, width - half screen]; other roomOps are not camera events.
        self.assertEqual(scene.camera_view(context["camera"], 400)["max_x"], 240)
        color = object_events(bytes([0x33, 0x02, 3, 0, 7, 0, 0x00]),
                              "[0000] (33) RoomColor(3,7);\n[0006] (00) stopObjectCode();\nEND", 4)
        self.assertEqual(color[0]["kind"], "other")
        self.assertIsNone(scene.camera_view([], 432))

    def test_played_in_follows_one_global_call(self):
        glob = bytes([0x1C, 9, 0x00])
        glob_text = "[0000] (1C) startSound(9);\n[0002] (00) stopObjectCode();\nEND"
        entry = bytes([0x0A, 25, 0xFF, 0x00])
        entry_text = "[0000] (0A) startScript(25,[]);\n[0003] (00) stopObjectCode();\nEND"
        rows = [row("global", object_events(glob, glob_text, 5), id=25), row("entry", object_events(entry, entry_text, 5))]
        references = {"9": [{"script": "global 25", "kind": "global", "room": None, "operation": "startSound"}]}
        played = scene.played_in(references, rows, {13: "largos"})
        self.assertEqual(played["9"]["via_global"], {"25": [13]})
        self.assertEqual(played["9"]["rooms"], [])


class LibraryTests(unittest.TestCase):
    def test_reads_version_1_and_version_2_files(self):
        self.assertIn("scummbucket-object-states/1", READABLE_SCHEMAS)
        with tempfile.TemporaryDirectory() as folder:
            for game, schema, extra in (("one", READABLE_SCHEMAS[1], {}),
                                        ("two", SCHEMA, {"verbs": {"8": {"name": "Look at"}, "100": {"name": None}},
                                                         "actors": {"costumes": {"16": {"distinct_names": ["Largo"]}}},
                                                         "room_context": {"13": {"room_name": "largos"}},
                                                         "object_handlers": {"13:10": {"handlers": []}}})):
                path = Path(folder) / game / "object-states.json"
                path.parent.mkdir()
                path.write_text(json.dumps({"schema": schema, "game": game, "edition": "x", **extra}), encoding="utf-8")
            library = ObjectStateLibrary(folder)
            self.assertEqual(library.errors, [])
            self.assertEqual(library.verb_names("one", "x"), {})
            self.assertEqual(library.verb_names("two", "x"), {8: "Look at"})
            self.assertEqual(library.costume("two", "x", 16)["distinct_names"], ["Largo"])
            self.assertEqual(library.room_context("two", "x", 13)["room_name"], "largos")
            self.assertEqual(library.object_handlers("two", "x", 13, 10), {"handlers": []})
            self.assertIsNone(library.room_context("one", "x", 13))


if __name__ == "__main__":
    unittest.main()
