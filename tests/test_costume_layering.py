import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest import mock

from scummbucket.costume_batch import engine_base_layers
from scummbucket.workbench_assets import (
    animation_labels, default_option, has_engine_actor_frames, load_costume_motion, media_options,
)


def plans(table):
    """Patch target: {(animation, facing): (drawn limbs, cleared limbs)}."""
    return lambda costume, animation, facing: table.get((animation, facing))


COSTUME = SimpleNamespace(max_animation_slot=4 * 8 - 1)


def costume_record(*roles):
    return {"kind": "costume", "key": "costume:99", "metadata": {"sha256": "0" * 64}, "semantics": {},
            "media": [{"role": role, "path": f"{role}.zip", "sha256": "0" * 64} for role in roles]}


class EngineLayerTests(unittest.TestCase):
    def layers(self, table, animation, facing=90):
        with mock.patch("scummbucket.costume_batch._limb_plan", plans(table)):
            return [step["animation"] for step in engine_base_layers(COSTUME, animation, facing)]

    def test_walk_and_talk_layer_over_init_then_stand(self):
        table = {(1, 90): ({0, 1}, {2}), (3, 90): ({0, 1}, {2}), (4, 90): ({1}, set())}
        self.assertEqual(self.layers(table, 4), [1, 3])

    def test_stand_layers_over_init_and_init_stands_alone(self):
        table = {(1, 180): ({0}, set()), (3, 180): ({0, 1}, set())}
        self.assertEqual(self.layers(table, 3, 180), [1])
        self.assertEqual(self.layers(table, 1, 180), [])

    def test_base_that_clears_a_target_limb_is_skipped(self):
        # Costume 50: init draws a full body and clears the head limb that talk draws.
        table = {(1, 90): ({0}, {1}), (4, 90): ({1}, set()), (6, 90): ({0}, {1}), (7, 90): ({0, 1}, set())}
        self.assertEqual(self.layers(table, 4), [7])
        self.assertEqual(self.layers(table, 6), [1])

    def test_no_compatible_pose_means_no_layering(self):
        table = {(1, 0): ({0}, {1}), (4, 0): ({1}, set())}
        self.assertEqual(self.layers(table, 4, 0), [])
        self.assertEqual(self.layers({}, 2, 0), [])


class DefaultViewTests(unittest.TestCase):
    def options(self, *roles):
        return [(role, role, ".zip") for role in roles]

    def test_opens_on_walk_before_init(self):
        options = self.options("scene_costume_1_90", "scene_costume_2_180", "scene_costume_2_90",
                               "scene_costume_4_180")
        self.assertEqual(default_option(options), 2)

    def test_traced_initialization_still_wins(self):
        options = self.options("scene_costume_2_90", "scene_costume_4_180_initialized")
        self.assertEqual(default_option(options), 1)

    def test_falls_back_to_talk_then_first(self):
        self.assertEqual(default_option(self.options("scene_costume_1_0", "scene_costume_4_180")), 1)
        self.assertEqual(default_option(self.options("scene_costume_6_0", "scene_costume_7_0")), 0)
        self.assertEqual(default_option([]), 0)

    def test_recorded_motion_skips_still_poses(self):
        options = self.options("scene_costume_1_0", "scene_costume_6_0", "scene_costume_7_0")
        motion = {"scene_costume_1_0": "still", "scene_costume_6_0": "play-once", "scene_costume_7_0": "loop"}
        self.assertEqual(default_option(options, motion), 2)
        motion["scene_costume_7_0"] = "still"
        self.assertEqual(default_option(options, motion), 1)
        walk = self.options("scene_costume_2_90", "scene_costume_6_0")
        self.assertEqual(default_option(walk, {"scene_costume_2_90": "still", "scene_costume_6_0": "loop"}), 1)

    def test_motion_appears_in_option_labels_and_loads_from_the_import(self):
        record = costume_record("scene_costume_6_0")
        label, = [label for label, _, _ in media_options(record, motion={"scene_costume_6_0": "play-once"})]
        self.assertTrue(label.endswith("· plays once"))
        with TemporaryDirectory() as folder:
            catalogue = Path(folder) / "catalogue.json"
            self.assertEqual(load_costume_motion(catalogue), {})
            catalogue.with_name("costume-motion.json").write_text(json.dumps(
                {"schema": "scummbucket-costume-motion/1", "costumes": {"costume:99": {"scene_costume_6_0": "loop"}}}))
            self.assertEqual(load_costume_motion(catalogue)["costume:99"], {"scene_costume_6_0": "loop"})

    def test_costumes_with_walk_and_talk_get_engine_default_labels(self):
        record = costume_record("scene_costume_2_90", "scene_costume_4_180")
        self.assertTrue(has_engine_actor_frames(record))
        labels = animation_labels(record)
        self.assertEqual(labels["2"]["type"], "Walking")
        self.assertEqual(labels["4"]["status"], "engine-default candidate")
        self.assertEqual(animation_labels(costume_record("scene_costume_2_90")), {})


if __name__ == "__main__":
    unittest.main()
