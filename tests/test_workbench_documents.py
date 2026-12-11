import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from scummbucket.asset_library import AssetId
from scummbucket.compiled_scene import Scene
from scummbucket.workbench_canvas import CanvasView
from scummbucket.workbench_classify import suggestion
from scummbucket.workbench_composition import Composition
from scummbucket.workbench_project import History, SCHEMA, read_project, restore_recipe, restore_view, write_project


class WorkbenchDocumentTests(unittest.TestCase):
    def test_cursor_zoom_and_camera_coordinates_are_independent(self):
        view = CanvasView()
        viewport, frame, camera = (320, 280), (160, 100), (40, 8)
        for zoom in (1, 2, 4):
            pointer = (166, 132)
            anchor = view.point(pointer, viewport, frame, camera)
            view.zoom_at(zoom, pointer, viewport, frame)
            self.assertLessEqual(max(abs(a-b) for a,b in zip(anchor, view.point(pointer, viewport,frame,camera))), 1)
        view.pan = (87, -40)
        pixel = (160, 70)
        x, y = view.screen(pixel, viewport, frame, camera)
        self.assertEqual(view.point((x, y), viewport, frame, camera), pixel)

    def test_history_branches_correctly(self):
        history = History()
        history.record("initial")
        self.assertEqual(history.undo("changed"), "initial")
        self.assertEqual(history.redo("initial"), "changed")
        self.assertEqual(history.undo("changed"), "initial")
        history.record("initial")
        self.assertIsNone(history.redo("different"))

    def test_project_recipe_roundtrip_and_wrong_edition(self):
        asset=AssetId("monkey2","dos-vga","room:7")
        base=Composition(asset,Scene(Image.new("RGBA",(2,2)),(0,0),(2,2),100,()),100)
        data={"schema":SCHEMA,"id":"10d974e2-36a6-4401-bd09-7e6faf12defd",
              "room":{"game":"monkey2","edition":"dos-vga","key":"room:7"},
              "duration":100,"layers":[],"camera":[[0,[0,0]]],"viewport_width":2,
              "loop":{"start":10,"end":100},"palette_excerpt":None,"room_clip":None}
        with TemporaryDirectory() as folder:
            path=Path(folder)/"synthetic.scummscene"
            write_project(path,data)
            saved=read_project(path)
            self.assertEqual(data,saved)
            model,loop=restore_recipe(saved,base)
            self.assertEqual(loop.start,10)
            self.assertEqual(model.asset,asset)
            saved["room"]["game"]="monkey"
            with self.assertRaisesRegex(ValueError,"verified background"):
                restore_recipe(saved,base)
        with self.assertRaisesRegex(ValueError,"zoom"):
            restore_view({"zoom":1000,"pan":[0,0]})

    def test_classification_suggestion_keeps_uncertainty(self):
        asset={"kind":"object","semantics":{"classification":"unclassified","verification":"unverified"},
               "media":[{"role":"im01","path":"one.png"},{"role":"im02","path":"two.png"}]}
        self.assertIn("usage is unverified",suggestion(asset))

    def test_assembled_component_visibility_is_editable_and_serializable(self):
        from scummbucket.workbench_composition import still_sequence
        from scummbucket.workbench_room_config import configuration_recipe

        item = dict(object=1, image="IM01", category="Structural scenery", position=[0, 0])
        recipe = configuration_recipe({"physical_room": 1, "components": [item]})
        name = recipe["objects"][0]["id"]
        sequence = still_sequence(Image.new("RGBA", (2, 2), "red"))
        state = (0, sequence, (0, 0), -1, 100, 0, False, True, None, 0)
        asset = AssetId("monkey", "dos-vga-floppy", "room:1")
        scene = Scene(Image.new("RGBA", (2, 2), "blue"), (0, 0), (2, 2), 100,
                      ((name, (0,), (state,)),))
        base = Composition(asset, scene, 100)
        data = {"schema": SCHEMA, "room": {"game": asset.game, "edition": asset.edition, "key": asset.key},
                "duration": 100, "layers": [], "camera": [[0, [0, 0]]], "viewport_width": 2,
                "loop": {"start": 0, "end": 100}, "palette_excerpt": None, "room_clip": None,
                "hidden_room_components": [name]}
        hidden, _ = restore_recipe(data, base)
        self.assertEqual(base.compile(None, None).frame_at(0).getpixel((0, 0)), (255, 0, 0, 255))
        self.assertEqual(hidden.compile(None, None).frame_at(0).getpixel((0, 0)), (0, 0, 255, 255))
        data["hidden_room_components"] = ["different-object"]
        with self.assertRaisesRegex(ValueError, "unknown room component"):
            restore_recipe(data, base)
        with self.assertRaisesRegex(ValueError, "distinct visual components"):
            configuration_recipe({"physical_room": 1, "components": [item, item]})
