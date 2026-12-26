"""A layer that was hidden comes back facing the side it had (synthetic data only; no game files)."""
import hashlib
import json
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

try:                                    # run from tests/ (unittest discover) or as a package
    from test_role_facing import library
except ImportError:
    from tests.test_role_facing import library

from scummbucket.workbench_composition import HIDDEN_ROLE
from scummbucket.workbench_project import project_document, read_project, restore_recipe, write_project


class HideFacingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        library(self.folder)
        path = self.folder / "catalogue.json"
        data = json.loads(path.read_text())
        Image.new("RGBA", (40, 8), (0, 0, 0, 255)).save(self.folder / "room.png")
        thing, room = data["assets"]
        thing["metadata"]["bundle_groups"] = [{"name": "Move", "roles": ["bundle_walk"]}, {"name": "Greet", "roles": ["bundle_wave"]}, {"name": "Lights", "roles": ["bundle_spark"]}]
        thing["metadata"]["bundle_actions"] = {"Walking": "bundle_walk"}
        room["media"] = [{"role": "room_layer", "path": "room.png",
                          "sha256": hashlib.sha256((self.folder / "room.png").read_bytes()).hexdigest()}]
        path.write_text(json.dumps(data))
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"No display: {exc}")
        self.root.withdraw()
        from scummbucket.workbench import Workbench
        from scummbucket.workbench_assets import Preferences

        with mock.patch.object(tk.Tk, "state", lambda *args: "normal"):
            self.app = Workbench(self.root, Preferences(self.folder / "workbench.json"), catalogues=(str(path),))
        self.addCleanup(self.close)
        self.settle()
        self.select("room:1")
        self.app.compose.invoke()
        self.settle()
        self.editor = self.app.editor
        self.editor.duration_value.set("2000")
        self.editor.change_duration()
        asset = next(asset for asset in self.app.records if asset.key == "object:1:7")
        self.editor.add_layer(asset, "bundle_walk@270")
        self.settle()
        self.key = self.editor.selected()

    def close(self):
        for document in self.app.documents.values():
            document.saved_state = document.document_state()
        self.app.close()

    def settle(self):
        end = time.monotonic() + 20
        self.root.update()
        while self.app.jobs or self.app.restore_future is not None:
            self.assertLess(time.monotonic(), end, "timed out")
            self.root.update()
            time.sleep(0.01)
        self.root.update()

    def select(self, key):
        self.app.tabs.select(0)
        self.app.tree.selection_set(next(item for item, asset in self.app.visible.items() if asset.key == key))
        self.settle()

    def heading(self, name):
        editor = self.editor
        editor.point_phase.current([own for own, _ in editor.phases].index(name))
        editor.choose_phase()
        self.root.update()

    def roles(self):
        return [(point.time, point.role) for point in self.editor.model.layers[self.key].points]

    def test_the_animation_after_hide_keeps_the_side(self):
        self.heading("Hide")
        self.assertEqual(self.roles(), [(0, HIDDEN_ROLE)])
        self.heading("Greet")
        self.assertEqual(self.roles(), [(0, "bundle_wave")])                # Wave is drawn facing left
        self.heading("Hide")
        self.heading("Move")
        self.assertEqual(self.roles(), [(0, "bundle_walk@270")])

    def test_it_also_holds_for_the_animation_box_the_walk_button_and_a_later_time(self):
        self.editor.seek(500)
        self.heading("Hide")
        self.editor.seek(900)
        self.assertEqual(self.editor.action_role("Walking"), "bundle_walk@270")
        self.editor.switch_animation("bundle_walk")                         # a side that was chosen is not turned round
        self.assertEqual(self.roles()[-1], (900, "bundle_walk"))
        self.editor.restore_history("undo")
        self.editor.seek(900)
        self.heading("Greet")
        self.assertEqual(self.roles(), [(0, "bundle_walk@270"), (500, HIDDEN_ROLE), (900, "bundle_wave")])

    def test_an_animation_without_a_side_does_not_lose_it_either(self):
        self.heading("Lights")
        self.assertEqual(self.roles(), [(0, "bundle_spark")])
        self.heading("Hide")
        self.heading("Move")
        self.assertEqual(self.roles(), [(0, "bundle_walk@270")])

    def test_a_layer_that_faces_right_still_faces_right(self):
        self.editor.change_facing(90)
        self.heading("Hide")
        self.heading("Greet")
        self.assertEqual(self.roles(), [(0, "bundle_wave@90")])

    def test_the_side_is_saved_with_the_project_and_old_projects_still_open(self):
        self.heading("Hide")
        data = json.loads(json.dumps(project_document(self.editor)))
        path = self.folder / "scene.scummscene"
        write_project(path, data)
        model = self.editor.model
        points = restore_recipe(read_project(path), model)[0].layers[self.key].points
        self.assertEqual(points, model.layers[self.key].points)
        self.assertEqual(points[0].facing, 270)
        for layer in data["layers"]:
            for point in layer["points"]:
                del point["facing"]                                          # as saved before the side was kept
        self.assertIsNone(restore_recipe(data, model)[0].layers[self.key].points[0].facing)
        data["layers"][0]["points"][0]["facing"] = "left"
        with self.assertRaisesRegex(ValueError, "Invalid waypoint"):
            restore_recipe(data, model)


if __name__ == "__main__":
    unittest.main()
