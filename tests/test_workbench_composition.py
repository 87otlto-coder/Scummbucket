import unittest

from PIL import Image

from scummbucket.asset_library import AssetId
from scummbucket.compiled_scene import Frame, Scene, Sequence
from scummbucket.workbench_composition import Composition, Layer, Waypoint


class WorkbenchCompositionTests(unittest.TestCase):
    def setUp(self):
        self.room = AssetId("test", "dos-vga", "room:1")
        self.actor = AssetId("test", "dos-vga", "costume:1")
        self.base = Scene(Image.new("RGBA", (24, 8)), (0, 0), (24, 8), 1000, ())
        self.sequence = Sequence((Frame(Image.new("RGBA", (1, 1), "red"), (0, 0), 100),), (100,))

    def compile(self, composition):
        return composition.compile(lambda asset, role: self.sequence, lambda asset, role: True)

    def test_motion_wait_camera_and_animation_share_renderer_timing(self):
        points = [Waypoint(0, (2, 5), "scene_costume_2_90"),
                  Waypoint(300, (14, 5), "scene_costume_3_180"),
                  Waypoint(600, (14, 5), "scene_costume_2_90"),
                  Waypoint(900, (2, 5), "scene_costume_3_180")]
        roles = []
        model = Composition(self.room, self.base, 1000,
                            layers={"actor": Layer("Actor", self.actor, points, auto_face=True)},
                            camera_points={0: (0, 0), 300: (6, 0)}, viewport_width=16)
        scene = model.compile(lambda asset, role: roles.append(role) or self.sequence,
                              lambda asset, role: True)
        self.assertEqual(roles, ["scene_costume_2_90", "scene_costume_3_180",
                                 "scene_costume_2_270", "scene_costume_3_180"])
        for time, anchor, camera in ((150, 8, 3), (450, 14, 6), (750, 8, 6), (900, 2, 6)):
            self.assertEqual(scene.motion["actor"].at(time), (anchor, 5))
            self.assertEqual(next(scene.drawables_at(time))[2], (anchor - camera, 5))
            frame = scene.frame_at(time)
            self.assertEqual(frame.size, (16, 8))
            if anchor >= camera:
                self.assertEqual(frame.getpixel((anchor - camera, 5)), (255, 0, 0, 255))

    def test_authored_waypoint_and_camera_require_in_range_times(self):
        model = Composition(self.room, self.base, 1000,
                            layers={"actor": Layer("Actor", self.actor, [
                                Waypoint(0, (2, 5), "still"),
                                Waypoint(1000, (14, 5), "still"),
                            ])})
        with self.assertRaisesRegex(ValueError, "inside the scene"):
            self.compile(model)
        model.layers.clear()
        model.viewport_width = 16
        model.camera_points[100] = (9, 0)
        with self.assertRaisesRegex(ValueError, "fit the room"):
            self.compile(model)

    def test_same_animation_selection_does_not_restart_at_movement_keyframes(self):
        model = Composition(self.room, self.base, 1000,
                            layers={"actor": Layer("Actor", self.actor, [
                                Waypoint(0, (2, 5), "walk"), Waypoint(100, (8, 5), "walk"),
                            ])})
        scene = self.compile(model)
        self.assertEqual(scene.entities[0][1], (0,))
        self.assertEqual(scene.motion["actor"].at(50), (5, 5))
