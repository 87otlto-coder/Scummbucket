from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from PIL import Image
from scummbucket.asset_catalogue import SCHEMA
from scummbucket.asset_library import AssetId, AssetLibrary
from scummbucket.compiled_scene import Scene, load_scene
from scummbucket.workbench_composition import Composition, Layer, Waypoint
from scummbucket.workbench_editor import SceneEditor
from scummbucket.workbench_project import MULTI_SCHEMA, reference, restore_recipe
from scummbucket.workbench_scene_package import export_compiled_scene
from scummbucket.workbench_sources import SourceLibrary, verified_scene_sources


class MultiSourceTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def library(self, game, colour):
        folder = self.root / game
        folder.mkdir()
        png = folder / "object.png"
        Image.new("RGBA", (1, 1), colour).save(png)
        checksum = sha256(game.encode()).hexdigest()
        archive = [{"label": game, "size": 1, "sha256": checksum}]
        document = {"schema": SCHEMA, "game": game, "edition": "test",
                    "sources": archive, "assets": [
                        {"kind":"room", "key":"room:1", "metadata":{"id":1,"source_sha256":checksum}, "references":[]},
                        {"kind":"object", "key":"object:1:1", "metadata":{"id":1,"room":1}, "references":["room:1"],
                         "media":[{"role":"im01","path":"object.png","sha256":sha256(png.read_bytes()).hexdigest()}]}
                    ]}
        path = folder / "catalogue.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        library = AssetLibrary()
        identity = library.register(path, verify=True)
        return SourceLibrary(path, library, identity), AssetId(*identity, "object:1:1")

    def test_multi_source_motion_palette_and_compiled_package(self):
        native, red = self.library("first", "red")
        foreign, blue = self.library("second", "blue")
        image = Image.new("P", (8, 4), 0)
        zero = bytes(768)
        bright = bytes([0, 255, 0]) + zero[3:]
        image.putpalette(zero)
        size = image.size
        bed = Scene(image, (0, 0), size, 100, (), (0, 50), (zero, bright), True,
                    source={"archive":native.descriptor()["archives"],"room_id":1,
                            "room_sha256":native.descriptor()["archives"][0]["sha256"]})
        scene = Composition(AssetId(*native.identity, "room:1"), bed, 100, layers={
            "layer-1": Layer("native", red, [Waypoint(0, (1,1), "im01")], source=native.digest),
            "layer-2": Layer("foreign", blue, [Waypoint(0, (3,1), "im01"),
                                               Waypoint(100, (5,1), "im01")], source=foreign.digest),
        }).compile(None, None, bind_layer=lambda layer: {native.digest:native,foreign.digest:foreign}[layer.source])
        self.assertEqual(scene.frame_at(0).getpixel((3,1)), (0,0,255,255))
        self.assertEqual(scene.frame_at(50).getpixel((4,1)), (0,0,255,255))
        self.assertEqual(scene.frame_at(50).getpixel((0,0)), (0,255,0,255))
        artifact = self.root / "scene.zip"
        export_compiled_scene(scene, artifact)
        self.assertEqual(reference(str(artifact))["package"], str(artifact.resolve()))
        imported = load_scene(artifact)
        for time in (0, 25, 50, 99):
            self.assertEqual(imported.frame_at(time).tobytes(), scene.frame_at(time).tobytes())
        sources = [(row.path,row.library,row.identity) for row in (native,foreign)]
        self.assertEqual(set(verified_scene_sources(imported, sources)), {native.digest,foreign.digest})
        with self.assertRaisesRegex(ValueError, "Missing or changed.*second"):
            verified_scene_sources(imported, sources[:1])

    def test_project_layer_cannot_name_unrelated_library(self):
        source, foreign = self.library("second", "blue")
        room = AssetId("first","test","room:1")
        base=Composition(room,Scene(Image.new("RGBA",(2,2)),(0,0),(2,2),100,()),100)
        data = {"schema": MULTI_SCHEMA, "room": vars(room), "sources": {source.digest:source.project_ref()},
                "layers": [{"id":"layer-1","asset":vars(foreign),"source":source.digest,"name":"blue","scale":100,
                            "points":[{"time":0,"position":[0,0],"role":"im01"}]}],
                "duration":100,"camera":[[0,[0,0]]],"viewport_width":2,"loop":{"start":0,"end":100},
                "palette_excerpt":None,"room_clip":None}
        self.assertEqual(restore_recipe(data,base)[0].layers["layer-1"].source,source.digest)
        data["layers"][0]["asset"] = {**vars(foreign),"game":"first"}
        with self.assertRaisesRegex(ValueError,"Invalid source reference"):
            restore_recipe(data,base)

    def test_escape_cancels_first_then_deselects(self):
        editor=SimpleNamespace(pan_origin=(1,2,(0,0)),drag_layer=None,drag_asset=None,
                               cancel_gesture=Mock(), deselect=Mock())
        SceneEditor.escape(editor)
        editor.cancel_gesture.assert_called_once()
        editor.deselect.assert_not_called()
        editor.pan_origin=None
        SceneEditor.escape(editor)
        editor.deselect.assert_called_once()
        editor.layers=Mock()
        editor.layers.selection.return_value=("layer-2",)
        editor.populate_layer=Mock()
        editor.draw_selection=Mock()
        SceneEditor.deselect(editor)
        editor.layers.selection_remove.assert_called_once_with("layer-2")
        editor.populate_layer.assert_called_once()
        editor.draw_selection.assert_called_once()
