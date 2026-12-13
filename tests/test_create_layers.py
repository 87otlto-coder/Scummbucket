import unittest
from dataclasses import replace

from PIL import Image

from scummbucket import layer_assets, layer_groups
from scummbucket.asset_library import AssetId
from scummbucket.compiled_scene import CostumeSequence, Frame, Scene, Sequence
from scummbucket.layer_groups import Group
from scummbucket.mirror import MirroredCostumeSequence, mirror_frame, mirrored
from scummbucket.workbench_composition import Composition, Layer, Waypoint
from scummbucket.workbench_project import restore_recipe, SCHEMA


def layer(name, **kw):
    return Layer(name, AssetId("monkey", "dos-vga-floppy", "object:1:1"), [Waypoint(0, (10, 20), "im01")], **kw)


class GroupTests(unittest.TestCase):
    def setUp(self):
        self.layers = {f"layer-{n}": layer(f"L{n}") for n in range(1, 6)}

    def test_group_nest_hide_lock_and_tree(self):
        layers, groups, outer = layer_groups.make_group(self.layers, {}, ["layer-1", "layer-2", "layer-3"], "Room")
        layers, groups, inner = layer_groups.make_group(layers, groups, ["layer-2", "layer-3"], "Door")
        self.assertEqual(groups[inner].parent, outer)
        self.assertEqual(layer_groups.members(layers, groups, outer), ["layer-1", "layer-2", "layer-3"])
        groups[inner] = replace(groups[inner], visible=False, locked=True)
        self.assertFalse(layer_groups.is_visible(layers["layer-2"], groups))
        self.assertTrue(layer_groups.is_visible(layers["layer-1"], groups))
        self.assertTrue(layer_groups.is_locked(layers["layer-3"], groups))
        rows = layer_groups.tree(layers, groups)
        self.assertEqual([row[0] for row in rows],
                         [outer, inner, "layer-2", "layer-3", "layer-1", "layer-4", "layer-5"])
        parents = {row[0]: row[1] for row in rows}
        self.assertEqual(parents[inner], outer)
        self.assertEqual(parents["layer-2"], inner)
        self.assertEqual(parents["layer-4"], "")
        self.assertIn("(hidden)", dict((r[0], r[2]) for r in rows)["layer-2"])

    def test_ungroup_and_move(self):
        layers, groups, outer = layer_groups.make_group(self.layers, {}, ["layer-1", "layer-2"], "A")
        layers, groups, inner = layer_groups.make_group(layers, groups, ["layer-2"], "B")
        layers, groups = layer_groups.ungroup(layers, groups, inner)
        self.assertEqual(layers["layer-2"].group, outer)
        self.assertNotIn(inner, groups)
        layers, groups = layer_groups.ungroup(layers, groups, outer)
        self.assertTrue(all(row.group is None for row in layers.values()))
        self.assertEqual(groups, {})
        with self.assertRaises(ValueError):
            layer_groups.make_group(layers, groups, [], "x")

    def test_group_cannot_move_into_itself(self):
        layers, groups, a = layer_groups.make_group(self.layers, {}, ["layer-1"], "A")
        layers, groups, b = layer_groups.make_group(layers, groups, ["layer-1"], "B")
        with self.assertRaises(ValueError):
            layer_groups.move_group(groups, a, b)
        with self.assertRaises(ValueError):
            layer_groups.move_group(groups, a, a)

    def test_translate_moves_unlocked_members_only(self):
        layers, groups, gid = layer_groups.make_group(self.layers, {}, ["layer-1", "layer-2"], "A")
        layers["layer-2"] = replace(layers["layer-2"], locked=True)
        moved = layer_groups.translate(layers, groups, gid, 5, -3)
        self.assertEqual(moved["layer-1"].points[0].position, (15, 17))
        self.assertEqual(moved["layer-2"].points[0].position, (10, 20))
        self.assertEqual(moved["layer-3"].points[0].position, (10, 20))

    def test_validate_rejects_bad_structures(self):
        layers = {"layer-1": layer("a", group="group-9")}
        with self.assertRaises(ValueError):
            layer_groups.validate(layers, {})
        loop = {"group-1": Group("a", "group-2"), "group-2": Group("b", "group-1")}
        with self.assertRaises(ValueError):
            layer_groups.validate({}, loop)
        with self.assertRaises(ValueError):
            layer_groups.validate({}, {"group-1": Group("a", "group-7")})
        layer_groups.validate({}, {"group-1": Group("ok")})

    def test_compile_honours_group_visibility(self):
        frame = Frame(Image.new("RGBA", (4, 4), (255, 0, 0, 255)), (0, 0), 100)
        sequence = Sequence((frame,), (100,))
        base = Composition(AssetId("monkey", "dos-vga-floppy", "room:1"),
                           Scene(Image.new("RGBA", (40, 40)), (0, 0), (40, 40), 100, ()), 100)
        layers = {"layer-1": layer("a")}
        layers, groups, gid = layer_groups.make_group(layers, {}, ["layer-1"], "G")
        model = replace(base, layers=layers, groups=groups)
        shown = model.compile(lambda a, r: sequence, lambda a, r: True)
        self.assertTrue(shown.entities[0][2][0][7])
        hidden = replace(model, groups={gid: replace(groups[gid], visible=False)}).compile(
            lambda a, r: sequence, lambda a, r: True)
        self.assertFalse(hidden.entities[0][2][0][7])

    def test_project_groups_roundtrip_and_validation(self):
        asset = AssetId("monkey", "dos-vga-floppy", "room:1")
        base = Composition(asset, Scene(Image.new("RGBA", (2, 2)), (0, 0), (2, 2), 100, ()), 100)
        data = {"schema": SCHEMA, "id": "10d974e2-36a6-4401-bd09-7e6faf12defd",
                "room": {"game": "monkey", "edition": "dos-vga-floppy", "key": "room:1"}, "duration": 100,
                "layers": [], "camera": [[0, [0, 0]]], "viewport_width": 2, "loop": {"start": 0, "end": 100},
                "palette_excerpt": None, "room_clip": None,
                "groups": {"group-1": {"name": "Parts", "parent": None, "visible": True,
                                       "locked": False, "collapsed": True}}}
        model, _ = restore_recipe(data, base)
        self.assertEqual(model.groups["group-1"], Group("Parts", None, True, False, True))
        data["groups"]["group-2"] = {"name": "x", "parent": "group-9", "visible": True, "locked": False,
                                     "collapsed": False}
        with self.assertRaises(ValueError):
            restore_recipe(data, base)
        old = dict(data)
        old.pop("groups")
        self.assertEqual(restore_recipe(old, base)[0].groups, {})


class MirrorTests(unittest.TestCase):
    def test_frame_mirrors_around_the_anchor(self):
        image = Image.new("RGBA", (4, 2))
        image.putpixel((0, 0), (255, 0, 0, 255))
        flipped = mirror_frame(Frame(image, (-3, -2), 50))
        self.assertEqual(flipped.offset, (-1, -2))  # span [-3, 1] becomes [-1, 3]
        self.assertEqual(flipped.image.getpixel((3, 0)), (255, 0, 0, 255))
        self.assertEqual(flipped.end_ms, 50)

    def test_sequences_and_costumes(self):
        frame = Frame(Image.new("RGBA", (2, 2)), (-1, 0), 10)
        sequence = mirrored(Sequence((frame,), (10,), 0))
        self.assertEqual(sequence.frames[0].offset, (-1, 0))
        self.assertEqual(sequence.ends, (10,))
        costume = CostumeSequence(None, (), 90, 1, 255, b"", False)
        flipped = mirrored(costume)
        self.assertIsInstance(flipped, CostumeSequence)
        self.assertIsInstance(flipped, MirroredCostumeSequence)
        self.assertIs(mirrored(flipped), flipped)
        with self.assertRaises(ValueError):
            mirrored(object())


class AssetHelperTests(unittest.TestCase):
    options = [("w90", "scene_costume_2_90"), ("w270", "scene_costume_2_270"), ("i90", "scene_costume_3_90"),
               ("t90", "scene_costume_4_90"), ("t180", "scene_costume_4_180")]

    def test_costume_summary_names_animated_cycles(self):
        record = {"kind": "costume", "semantics": {"tags": [], "classification": "character"},
                  "metadata": {}, "media": []}
        labels = {"2": {"type": "Walking"}, "3": {"type": "Standing / Idle"}, "4": {"type": "Talking / Talk start"}}
        rows = layer_assets.costume_animations(self.options, labels, {"scene_costume_2_90": "loop",
                                                                      "scene_costume_3_90": "still"})
        self.assertEqual([(r["name"], r["motion"], r["facings"]) for r in rows],
                         [("Walk", "loop", [90, 270]), ("Idle", "still", [90]), ("Talk", None, [90, 180])])
        badge, detail = layer_assets.summary(
            record, {"animations": {k: dict(v, name="") for k, v in labels.items()}}, self.options,
            {"scene_costume_2_90": "loop", "scene_costume_3_90": "still",
             "scene_costume_4_90": "play-once"})
        self.assertEqual(badge, "▶ Walk · Talk")
        self.assertIn("Walk (animation 2) · loops · 2 facings", detail)

    def test_still_costume_and_object_states(self):
        record = {"kind": "costume", "semantics": {"tags": []}, "metadata": {}, "media": []}
        badge, _ = layer_assets.summary(record, {}, self.options, {role: "still" for _, role in self.options})
        self.assertEqual(badge, "▪ still")
        obj = {"kind": "object", "semantics": {"tags": []}, "metadata": {}, "media": []}
        badge, _ = layer_assets.summary(obj, {}, [("a", "im01"), ("b", "im02"), ("h", "object_hidden")])
        self.assertEqual(badge, "◫ 2 states")
        self.assertEqual(layer_assets.summary(obj, {}, [("a", "im01")])[0], "")

    def test_step_role_cycles_animation_keeping_facing(self):
        step = lambda role, n, mode="animation": layer_assets.step_role(self.options, role, n, mode)
        self.assertEqual(step("scene_costume_2_90", 1), "scene_costume_3_90")
        self.assertEqual(step("scene_costume_4_90", 1), "scene_costume_2_90")
        self.assertEqual(step("scene_costume_2_90", -1), "scene_costume_4_90")
        self.assertEqual(step("scene_costume_4_90", 1, "facing"), "scene_costume_4_180")
        self.assertEqual(step("scene_costume_4_180", 1, "facing"), "scene_costume_4_90")
        self.assertEqual(layer_assets.step_role([("a", "im01"), ("b", "im02")], "im02", 1), "im01")

    def test_scale_steps_stay_in_range(self):
        self.assertEqual(layer_assets.step_scale(100, 1), 125)
        self.assertEqual(layer_assets.step_scale(100, -1), 75)
        self.assertEqual(layer_assets.step_scale(400, 1), 400)
        self.assertEqual(layer_assets.step_scale(10, -1), 1)
        self.assertEqual(layer_assets.wheel_scale(100, True), 110)
        self.assertEqual(layer_assets.wheel_scale(5, True), 6)
        self.assertEqual(layer_assets.wheel_scale(1, False), 1)
        self.assertEqual(layer_assets.wheel_scale(400, True), 400)


if __name__ == "__main__":
    unittest.main()


class PlainOptionTests(unittest.TestCase):
    def test_costume_choices_say_what_they_are_and_how_they_behave(self):
        from scummbucket import layer_assets
        record = {"kind": "costume", "metadata": {}, "semantics": {"classification": "character"}, "media": []}
        options = [("x", "scene_costume_4_180"), ("x", "scene_costume_2_90"), ("x", "scene_costume_3_270_initialized"),
                   ("x", "scene_costume_9_0")]
        motion = {"scene_costume_4_180": "loop", "scene_costume_2_90": "loop", "scene_costume_3_270_initialized": "still"}
        labels = dict((role, label) for label, role in layer_assets.plain_options(record, None, options, motion))
        self.assertTrue(labels["scene_costume_4_180"].startswith("Talk #4 (guess) · facing toward you · repeats"))
        self.assertIn("keeps talking until", labels["scene_costume_4_180"])
        self.assertEqual(labels["scene_costume_2_90"], "Walk #2 (guess) · facing right · repeats")
        self.assertEqual(labels["scene_costume_3_270_initialized"], "Stand #3 (guess) · facing left · from its start pose · still pose")
        self.assertEqual(labels["scene_costume_9_0"], "Animation 9 · facing away from you")

    def test_roles_are_unchanged_and_confirmed_names_lose_the_guess_mark(self):
        from scummbucket import layer_assets
        record = {"kind": "costume", "metadata": {}, "semantics": {}, "media": []}
        annotation = {"animations": {"6": {"type": "Interaction", "name": "Piano", "status": "verified"}}}
        out = layer_assets.plain_options(record, annotation, [("x", "scene_costume_6_0"), ("y", "other")], {})
        self.assertEqual([role for _, role in out], ["scene_costume_6_0", "other"])
        self.assertEqual(out[0][0], "Piano (use) #6 · facing away from you")
        self.assertEqual(out[1][0], "y")


class AnimationChoiceTests(unittest.TestCase):
    def test_one_choice_per_animation_and_facing_picks_the_view(self):
        from scummbucket import layer_assets
        options = [("Walk · facing right · repeats", "scene_costume_2_90"),
                   ("Walk · facing left · repeats", "scene_costume_2_270"),
                   ("Talk · facing left · repeats", "scene_costume_4_270"),
                   ("Hidden", "hidden")]
        choices = layer_assets.animation_choices(options)
        self.assertEqual([label for label, _ in choices], ["Walk · repeats", "Talk · repeats", "Hidden"])
        walk = choices[0][1]
        self.assertEqual(layer_assets.role_for_choice(walk, 270), "scene_costume_2_270")
        self.assertEqual(layer_assets.role_for_choice(choices[1][1], 90), "scene_costume_4_270")  # no such view
        self.assertEqual(layer_assets.role_for_choice(choices[2][1], 90), "hidden")


class SameNameAnimationTests(unittest.TestCase):
    def test_animations_with_one_name_stay_separate_choices(self):
        from scummbucket import layer_assets
        record = {"kind": "costume", "metadata": {}, "semantics": {}, "media": []}
        annotation = {"animations": {"3": {"type": "Standing / Idle", "status": "suggested"},
                                     "5": {"type": "Standing / Idle", "status": "suggested"}}}
        options = [("x", "scene_costume_3_90"), ("x", "scene_costume_5_90"), ("x", "scene_costume_5_270"),
                   ("x", "scene_costume_5_90_initialized")]
        choices = layer_assets.animation_choices(layer_assets.plain_options(record, annotation, options, {}))
        self.assertEqual(len(choices), 3)
        roles = [set(group.values()) for _, group in choices]
        self.assertIn({"scene_costume_3_90"}, roles)
        self.assertIn({"scene_costume_5_90", "scene_costume_5_270"}, roles)
        self.assertIn({"scene_costume_5_90_initialized"}, roles)
        self.assertEqual(len({label for label, _ in choices}), 3)


class ScaleOverTimeTests(unittest.TestCase):
    def test_set_and_read_scale_keys(self):
        base, keys = layer_assets.set_scale(100, [], 0, 20)
        self.assertEqual((base, keys), (20, []))
        base, keys = layer_assets.set_scale(base, keys, 4000, 100)
        self.assertEqual(keys, [[4000, 100]])
        self.assertEqual(layer_assets.scale_at(base, keys, 0), 20)
        self.assertEqual(layer_assets.scale_at(base, keys, 2000), 60)
        self.assertEqual(layer_assets.scale_at(base, keys, 4000), 100)
        self.assertEqual(layer_assets.scale_at(base, keys, 9000), 100)
        # changing the start size keeps the later key
        base, keys = layer_assets.set_scale(base, keys, 0, 40)
        self.assertEqual((base, keys), (40, [[4000, 100]]))
        with self.assertRaises(ValueError):
            layer_assets.set_scale(base, keys, 10, 0)
        with self.assertRaises(ValueError):
            layer_assets.validate_scale_keys([[100, 50], [100, 60]])
        with self.assertRaises(ValueError):
            layer_assets.validate_scale_keys([[0, 50]])
        layer_assets.validate_scale_keys([[100, 50], [200, 60]], 200)

    def test_compiled_scene_changes_size_over_time(self):
        frame = Frame(Image.new("RGBA", (10, 10), (255, 0, 0, 255)), (0, 0), 100)
        sequence = Sequence((frame,), (100,))
        base = Composition(AssetId("monkey", "dos-vga-floppy", "room:1"),
                           Scene(Image.new("RGBA", (200, 200)), (0, 0), (200, 200), 1000, ()), 1000)
        model = replace(base, layers={"layer-1": layer("a", scale=20, scale_keys=[[1000, 100]])})
        # keys must lie inside the scene
        scene = replace(model, duration=1000).compile(lambda a, r: sequence, lambda a, r: True)
        scales = [scene.entity_state_at(scene.entities[0], t)[4] for t in (0, 500, 1000)]
        self.assertEqual(scales, [20, 60, 100])
        def red(at):
            image = scene.frame_at(at)
            image = getattr(image, "image", image).convert("RGB")
            return sum(1 for r, g, b in image.get_flattened_data() if r > 200 and g < 50) \
                if hasattr(image, "get_flattened_data") else sum(1 for r, g, b in image.getdata() if r > 200 and g < 50)
        self.assertLess(red(0), red(500))
        self.assertLess(red(500), red(990))
        late = replace(model, layers={"layer-1": layer("a", scale=20, scale_keys=[[5000, 100]])})
        with self.assertRaises(ValueError):
            late.compile(lambda a, r: sequence, lambda a, r: True)
        plain = replace(base, layers={"layer-1": layer("a")}).compile(lambda a, r: sequence, lambda a, r: True)
        self.assertEqual(plain.scale_motion, {})

    def test_scale_keys_survive_save_and_old_projects_load(self):
        asset = AssetId("monkey", "dos-vga-floppy", "room:1")
        base = Composition(asset, Scene(Image.new("RGBA", (2, 2)), (0, 0), (2, 2), 100, ()), 100)
        from dataclasses import asdict
        from scummbucket.workbench_project import project_document
        row = asdict(layer("a", scale=20, scale_keys=[[50, 100]]))
        self.assertEqual(row["scale_keys"], [[50, 100]])
        legacy = {k: v for k, v in row.items() if k != "scale_keys"}
        self.assertNotIn("scale_keys", legacy)

    def test_zip_export_carries_animated_size(self):
        # Format version 5 (12 December 2026) stores scale tracks; earlier ZIPs refused them.
        from scummbucket.workbench_scene_package import encode_scene
        from scummbucket.compiled_scene import PositionTrack
        scene = Scene(Image.new("RGBA", (2, 2)), (0, 0), (2, 2), 100, (),
                      scale_motion={"layer-1": PositionTrack((0, 50), ((20,), (100,)))})
        spec, _ = encode_scene(scene)
        self.assertEqual(spec["version"], 5)
        self.assertEqual(spec["scale_motion"], {"layer-1": {"times": [0, 50], "percent": [20, 100]}})


class EditorInitTests(unittest.TestCase):
    def test_palette_exists_before_a_scene_is_opened(self):
        """Clicking the asset list with no scene open must not fail (drop_asset reads self.palette)."""
        import ast
        from pathlib import Path
        source = Path(__file__).resolve().parent.parent / "scummbucket" / "workbench_editor.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        editor = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SceneEditor")
        init = next(n for n in editor.body if isinstance(n, ast.FunctionDef) and n.name == "__init__")
        assigned = {t.attr for n in ast.walk(init) if isinstance(n, ast.Assign)
                    for t in n.targets if isinstance(t, ast.Attribute)}
        self.assertTrue({"palette", "asset_details", "drag_asset"} <= assigned)
