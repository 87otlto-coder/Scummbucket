import unittest

from scummbucket.asset_semantics import parse_overlay
from scummbucket.workbench_assets import matches
from scummbucket.workbench_descriptions import overlays


def asset(kind, number, **metadata):
    return {"kind": kind, "key": f"{kind}:{number}", "metadata": {"id": number, **metadata}}


def sound(number, *tags):
    return asset("sound", number, renditions=[{"tag": f"{tag:<4}"} for tag in tags])


CATALOGUE = {"game": "monkey2", "edition": "dos-vga", "assets": [
    asset("room", 32, size=[352, 144], palette_cycles=[]),
    asset("font", 1, font_height=8, bits_per_pixel=1, glyphs=[{}] * 3),
    asset("script", 52, source_room=103),
    sound(1, "ADL", "SPK"), sound(2, "ADL", "ROL", "SBL", "SPK"), sound(3, "ADL", "ROL"),
    sound(4, "ADL", "ROL"), sound(5, "ADL", "ROL"), sound(6, "ADL", "ROL")]}
INVENTORY = {"room_names": {"32": "cards", "103": "open-cred"}, "rooms": {
    "32": {"name": "cards", "objects": [{"object": 319, "role": "scenery", "has_image": True},
                                        {"object": 345, "role": "helper", "has_image": False}]},
    "103": {"name": "open-cred", "objects": [{"object": 900, "role": "scenery", "has_image": True},
                                             {"object": 901, "role": "scenery", "has_image": True}]}}}
LABELS = {"sounds": {
    "3": {"status": "script_context", "display_name": "Audio cue 3 · largos",
          "midi": [{"tag": "ROL", "duration_seconds": 3.5}]},
    "4": {"status": "no_context", "midi": [{"tag": "ROL", "duration_seconds": 145.0}]},
    "5": {"status": "named", "display_name": "Woodtick (cue 5)", "midi": [{"tag": "ROL", "duration_seconds": 60.0}]}}}
EVIDENCE = {"scripts": [{"kind": "global", "id": 52, "status": "verified", "events": [
    {"kind": "object", "operands": {"object": {"mode": "constant", "value": 900}}},
    {"kind": "object", "operands": {"object": {"mode": "constant", "value": 901}}},
    {"kind": "object", "operands": {"object": {"mode": "variable", "variable": "Var[5]"}}},
    {"kind": "call", "script": 63}]}]}


class DescriptionTests(unittest.TestCase):
    def rows(self, **kwargs):
        document = overlays(CATALOGUE, **kwargs)
        parse_overlay(document)
        return {row["key"]: row for row in document["assets"]}

    def test_rooms_fonts_and_scripts_get_names_and_descriptions(self):
        rows = self.rows(inventory=INVENTORY, labels=LABELS, evidence=EVIDENCE)
        self.assertEqual(rows["room:32"]["display_name"], "Room 32 · cards")
        self.assertEqual(rows["room:32"]["description"], "352×144 px; 2 objects (1 with images, 0 click areas)")
        self.assertEqual(rows["font:1"]["display_name"], "Font 1 · 8 px, 1-bit, 3 glyphs")
        self.assertEqual(rows["script:52"]["description"],
                         "stored with room 103; changes 2 objects in room 103 (open-cred); starts script 63")

    def test_sound_roles_follow_renditions_and_length(self):
        rows = self.rows(labels=LABELS)
        self.assertEqual(rows["sound:1"]["classification"], "sound_effect")   # no MT-32 rendition
        self.assertEqual(rows["sound:2"]["classification"], "sound_effect")   # digital sample
        self.assertEqual(rows["sound:3"]["classification"], "sound_effect")   # short MIDI cue
        self.assertEqual(rows["sound:3"]["display_name"], "Audio cue 3 · largos")
        self.assertEqual(rows["sound:4"]["classification"], "music")          # long MIDI piece
        self.assertNotIn("sound:5", rows)                                     # already named music
        self.assertNotIn("sound:6", rows)                                     # no length known
        self.assertEqual(self.rows()["sound:1"]["classification"], "sound_effect")
        self.assertNotIn("sound:4", self.rows())

    def test_objects_picked_up_by_scripts_become_inventory_props(self):
        evidence = {"references": {"324": [{"operation": "pickupObject", "script": "room 32 local 206"},
                                            {"operation": "setOwnerOf", "script": "room 32 local 206"}],
                                   "319": [{"operation": "setState", "script": "room 32 entry"}]}}
        inventory = {"rooms": {"32": {"objects": [
            {"object": 324, "name": None, "has_image": False, "role": "helper"},
            {"object": 319, "name": None, "has_image": True, "role": "scenery"}]}}}
        rows = {row["key"]: row for row in overlays(CATALOGUE, inventory=inventory, evidence=evidence)["assets"]
                if row["key"].startswith("object:")}
        self.assertEqual(list(rows), ["object:32:324"])
        self.assertEqual(rows["object:32:324"]["classification"], "prop")
        self.assertEqual(rows["object:32:324"]["display_name"], "Inventory item 324")

    def test_mi1_sounds_follow_rendition_sizes_and_pairs(self):
        def mi1(number, status="located", **parts):
            return asset("sound", number, source={"status": status},
                         renditions=[{"tag": f"{tag:<4}", "size": size} for tag, size in parts.items()])
        catalogue = {"game": "monkey", "edition": "dos-vga-floppy", "assets": [
            mi1(1, ADL=35, SPK=102), mi1(72, status="unresolved"), mi1(100, ADL=6241, SPK=3393),
            mi1(150, ROL=6956), mi1(153, ROL=1999)]}
        document = overlays(catalogue)
        parse_overlay(document)
        rows = {row["key"]: row for row in document["assets"] if row["key"].startswith("sound:")}
        self.assertEqual(rows["sound:1"]["classification"], "sound_effect")
        self.assertEqual(rows["sound:72"]["display_name"], "Missing sound slot 72")
        self.assertEqual(rows["sound:100"]["display_name"], "Music piece 1 · AdLib + PC speaker")
        self.assertEqual(rows["sound:150"]["display_name"], "Music piece 1 · MT-32")
        self.assertEqual(rows["sound:153"]["classification"], "music")
        self.assertNotIn("display_name", rows["sound:153"])  # no AdLib partner at 103
        record = {"kind": "sound", "key": "sound:72", "metadata": {"id": 72},
                  "semantics": {"classification": "unclassified", "tags": ["missing resource"]}}
        self.assertFalse(matches(record, {}, "Unclassified", ""))

    def test_other_games_get_no_sound_rule(self):
        document = overlays(dict(CATALOGUE, game="samnmax"), labels=LABELS)
        self.assertFalse([row for row in document["assets"] if row["key"].startswith("sound:")])

    def test_rooms_fonts_and_scripts_never_count_as_unclassified(self):
        semantics = {"classification": "unclassified", "tags": [], "verification": "unverified"}
        for kind, expected in (("room", False), ("font", False), ("script", False), ("costume", True)):
            record = {"kind": kind, "key": f"{kind}:1", "metadata": {"id": 1}, "semantics": semantics}
            self.assertEqual(matches(record, {}, "Unclassified", ""), expected, kind)


if __name__ == "__main__":
    unittest.main()
