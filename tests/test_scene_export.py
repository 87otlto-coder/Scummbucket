"""Create Export: time window, crop/upscale, solo layers, transparency, sprite sheet, MP4 and ZIP v5."""

from dataclasses import replace
from fractions import Fraction
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock
from zipfile import ZipFile

from PIL import Image

from scummbucket import export_transform as et
from scummbucket import scene_export
from scummbucket.compiled_scene import CostumeSequence, Frame, PositionTrack, Scene, Sequence, load_scene, load_scene_spec
from scummbucket.layer_groups import Group
from scummbucket.mirror import MirroredCostumeSequence, mirrored
from scummbucket.workbench_scene_package import encode_scene, export_compiled_scene


def solid(size, colour):
    return Image.new("RGBA", size, colour)


def two_frame():
    red = Frame(solid((3, 2), (255, 0, 0, 255)), (0, 0), 40)
    blue = Frame(solid((3, 2), (0, 0, 255, 255)), (0, 0), 80)
    return Sequence((red, blue), (40, 80))


def sample_scene():
    background = solid((20, 10), (0, 120, 0, 255))
    mask = Image.new("L", (20, 10), 0)
    mask.paste(255, (10, 0, 20, 10))  # the right half of the room is in front of masked actors
    walker = (0, two_frame(), (0, 4), 0, 100, 0, True, True, mask, 0)
    still = (0, Sequence((Frame(solid((2, 2), (255, 255, 0, 255)), (0, 0), 100),), (100,)),
             (15, 1), 0, 100, 0, True, True, None, 1)
    entities = (("walker", (0,), (walker,)), ("still", (0,), (still,)))
    motion = {"walker": PositionTrack((0, 200), ((0, 4), (16, 4)))}
    scale = {"walker": PositionTrack((0, 200), ((100,), (200,)))}
    return Scene(background, (0, 0), (20, 10), 200, entities, motion=motion, scale_motion=scale,
                 track_provenance={"walker": ({"kind": "test"},), "still": ({"kind": "test"},)})


class TransformTests(unittest.TestCase):
    def test_parse_fields(self):
        self.assertEqual(et.parse_time("1500", "Start"), 1500)
        self.assertEqual(et.parse_time("1.5s", "Start"), 1500)
        self.assertEqual(et.parse_time("0:02.25", "Start"), 2250)
        self.assertIsNone(et.parse_time(" ", "End"))
        with self.assertRaises(ValueError):
            et.parse_time("-3", "Start")
        self.assertEqual(et.parse_crop("1, 2, 3, 4"), (1, 2, 3, 4))
        self.assertIsNone(et.parse_crop(""))
        with self.assertRaises(ValueError):
            et.parse_crop("1,2,3")

    def test_window_is_exact(self):
        scene = sample_scene()
        part = et.window(scene, 30, 150)
        self.assertEqual(part.duration_ms, 120)
        for time in (0, 10, 49, 119):
            self.assertEqual(part.frame_at(time).tobytes(), scene.frame_at(time + 30).tobytes())
        nested = et.window(part, 20, 60)
        self.assertEqual(nested.frame_at(5).tobytes(), scene.frame_at(55).tobytes())
        with self.assertRaises(ValueError):
            et.window(scene, 150, 30)

    def test_crop_and_nearest_upscale(self):
        image = Image.new("RGBA", (4, 2))
        image.putpixel((1, 0), (9, 8, 7, 255))
        out = et.transform(image, (1, 0, 2, 2), 3)
        self.assertEqual(out.size, (6, 6))
        self.assertEqual({out.getpixel((x, y)) for x in range(3) for y in range(3)}, {(9, 8, 7, 255)})
        self.assertEqual(out.getpixel((3, 0)), (0, 0, 0, 0))
        self.assertEqual(et.output_size((320, 200), (0, 0, 100, 50), 8), (800, 400))

    def test_options_and_budget(self):
        scene = sample_scene()
        with self.assertRaisesRegex(ValueError, "Upscale"):
            et.prepared(scene, et.ExportOptions(upscale=5), "png")
        with self.assertRaisesRegex(ValueError, "Crop"):
            et.prepared(scene, et.ExportOptions(crop=(15, 0, 10, 10)), "png")
        with self.assertRaisesRegex(ValueError, "start"):
            et.prepared(scene, et.ExportOptions(start_ms=100, end_ms=50), "png")
        with self.assertRaisesRegex(ValueError, "transparency"):
            et.prepared(scene, et.ExportOptions(transparent=True), "mp4")
        with self.assertRaisesRegex(ValueError, "pixel budget"):
            et.check_budget("png", 1000, (8000, 8000))
        with self.assertRaisesRegex(ValueError, "frames"):
            et.check_budget("gif", 7000, (1, 1))
        _, times, size = et.prepared(scene, et.ExportOptions(fps=Fraction(50), start_ms=100, upscale=2), "png")
        self.assertEqual((len(times), size), (5, (40, 20)))

    def test_solo_hides_others_and_keeps_masks(self):
        scene = et.solo(sample_scene(), ["walker"])
        frame = et.transparent(scene).frame_at(0)
        self.assertEqual(frame.getpixel((15, 1))[3], 0)  # the other layer is gone
        self.assertEqual(frame.getpixel((0, 4)), (255, 0, 0, 255))
        late = et.transparent(scene).frame_at(120)  # walker now at x ~ 10, partly behind the mask
        self.assertTrue(all(late.getpixel((x, 5))[3] == 0 for x in range(10, 20)))
        with self.assertRaises(ValueError):
            et.solo(sample_scene(), ["nobody"])

    def test_solo_keys_for_groups(self):
        from scummbucket.workbench_composition import Layer, Waypoint
        from scummbucket.asset_library import AssetId
        asset = AssetId("monkey", "dos-vga-floppy", "object:1:1")
        layers = {"a": Layer("a", asset, [Waypoint(0, (0, 0), "im01")], group="g1"),
                  "b": Layer("b", asset, [Waypoint(0, (0, 0), "im01")], group="g2"),
                  "c": Layer("c", asset, [Waypoint(0, (0, 0), "im01")])}
        groups = {"g1": Group("Outer"), "g2": Group("Inner", parent="g1")}
        self.assertEqual(et.solo_keys(layers, groups, "g1"), ("a", "b"))
        self.assertEqual(et.solo_keys(layers, groups, "g1", include_children=False), ("a",))
        self.assertEqual(et.solo_keys(layers, groups, "c"), ("c",))
        with self.assertRaises(ValueError):
            et.solo_keys(layers, groups, "missing")

    def test_visible_bounds(self):
        scene = et.transparent(et.solo(sample_scene(), ["still"]))
        self.assertEqual(et.visible_bounds(scene, [0, 50]), (15, 1, 2, 2))


class FileExportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_png_sequence_with_window_crop_upscale(self):
        options = et.ExportOptions(fps=Fraction(25), start_ms=40, end_ms=120, upscale=2, crop=(0, 0, 10, 10))
        result = scene_export.export_png(sample_scene(), self.root / "frames", options)
        self.assertEqual(result["frames"], 2)
        first = Image.open(self.root / "frames" / "frame-000000.png")
        self.assertEqual(first.size, (20, 20))
        expected = et.transform(sample_scene().frame_at(40), (0, 0, 10, 10), 2)
        self.assertEqual(first.convert("RGBA").tobytes(), expected.tobytes())
        data = json.loads((self.root / "frames" / "scene-provenance.json").read_text())
        self.assertEqual(data["options"]["upscale_filter"], "nearest-neighbour")
        self.assertEqual(data["options"]["start_ms"], 40)
        with self.assertRaises(FileExistsError):
            scene_export.export_png(sample_scene(), self.root / "frames", options)

    def test_transparent_gif_and_note(self):
        output = self.root / "solo.gif"
        options = et.ExportOptions(fps=Fraction(10), transparent=True, solo=("still",))
        result = scene_export.export_gif(sample_scene(), output, options, loop=True)
        self.assertTrue(result["loop"])
        with Image.open(output) as gif:
            self.assertIn("transparency", gif.info)
        data = json.loads((self.root / "solo.gif.scene-provenance.json").read_text())
        self.assertIn("one-bit", data["transparency_note"])

    def test_sprite_sheet(self):
        output = self.root / "sheet.png"
        options = et.ExportOptions(fps=Fraction(20), transparent=True, upscale=2)
        result = scene_export.export_sprite_sheet(sample_scene(), output, options, columns=2, padding=1,
                                                  frame_step=2)
        data = json.loads((self.root / "sheet.json").read_text())
        self.assertEqual(result["frames"], 2)
        self.assertEqual((data["columns"], data["rows"], data["frame_size"]), (2, 1, [40, 20]))
        self.assertEqual([(f["x"], f["y"], f["duration_ms"]) for f in data["frames"]], [(1, 1, 100), (42, 1, 100)])
        with Image.open(output) as sheet:
            self.assertEqual(sheet.size, (83, 22))
            self.assertEqual(sheet.getpixel((0, 0))[3], 0)
        self.assertTrue((self.root / "sheet.png.scene-provenance.json").is_file())
        self.assertEqual(scene_export.sheet_layout(5, (4, 4), "column", padding=0)[:3], (1, 5, (4, 20)))
        with self.assertRaisesRegex(ValueError, "largest side"):
            scene_export.sheet_layout(5000, (100, 100), "row")

    def stand_in_mp4(self, output):
        """An MP4 export with a stand-in encoder, so that it runs without ffmpeg."""
        def run(command, **_):
            Path(command[-1]).write_bytes(b"video")
            return mock.Mock(stdin=BytesIO(), stderr=BytesIO(), wait=lambda: 0)
        encoder = self.root / "ffmpeg.exe"
        encoder.touch()
        return scene_export.export_mp4(sample_scene(), output, et.ExportOptions(fps=Fraction(10)), encoder, run=run)

    def test_formats_with_the_same_name_do_not_collide(self):
        options = et.ExportOptions(fps=Fraction(10))
        for first, second in (("mp4", "gif"), ("gif", "mp4")):
            name = f"{first}-first"
            for kind in (first, second):
                output = self.root / f"{name}.{kind}"
                self.stand_in_mp4(output) if kind == "mp4" else scene_export.export_gif(sample_scene(), output, options)
        scene_export.export_sprite_sheet(sample_scene(), self.root / "mp4-first.png", options)
        for kind, stated in (("mp4", "mp4"), ("gif", "gif"), ("png", "sprite-sheet")):
            data = json.loads((self.root / f"mp4-first.{kind}.scene-provenance.json").read_text())
            self.assertEqual(data["export"], stated)

    def test_the_same_format_never_replaces_its_own_files(self):
        options = et.ExportOptions(fps=Fraction(10))
        exporters = {"gif": lambda output: scene_export.export_gif(sample_scene(), output, options),
                     "png": lambda output: scene_export.export_sprite_sheet(sample_scene(), output, options),
                     "mp4": self.stand_in_mp4}
        for kind, export in exporters.items():
            output = self.root / f"clip.{kind}"
            export(output)
            before = {path.name: path.read_bytes() for path in self.root.iterdir()}
            with self.assertRaisesRegex(FileExistsError, "already exists; choose a new name"):
                export(output)
            output.unlink()                     # its provenance is still there: refused before anything is written
            with self.assertRaisesRegex(FileExistsError, r"clip\.(json|\w+\.scene-provenance\.json) already exists"):
                export(output)
            self.assertFalse(output.exists())
            after = {path.name: path.read_bytes() for path in self.root.iterdir()}
            before.pop(output.name)
            self.assertEqual(after, before)

    def test_missing_ffmpeg_is_reported(self):
        with self.assertRaisesRegex(ValueError, "needs ffmpeg"):
            scene_export.export_mp4(sample_scene(), self.root / "a.mp4", et.ExportOptions(), None)
        self.assertIsNone(scene_export.find_ffmpeg({"ffmpeg_path": str(self.root / "none.exe")})
                          if shutil.which("ffmpeg") is None else None)

    def test_mp4_audio_plan_silent_only_without_tracks(self):
        self.assertEqual(scene_export.mp4_audio_plan(2, True, True), "mix")
        self.assertIsNone(scene_export.mp4_audio_plan(2, False, True))
        self.assertEqual(scene_export.mp4_audio_plan(0, True, True), "silent")
        self.assertIsNone(scene_export.mp4_audio_plan(0, True, False))

    def test_mp4_command(self):
        command = scene_export.mp4_command("ffmpeg", (20, 10), Fraction(25, 2), "out.mp4", silent_audio=True,
                                           duration_ms=1000)
        joined = " ".join(command)
        for part in ("libx264", "yuv420p", "25/2", "anullsrc", "-t 1.000"):
            self.assertIn(part, joined)
        self.assertEqual(scene_export.even_size((21, 11)), (22, 12))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
    def test_mp4_with_real_ffmpeg(self):
        output = self.root / "scene.mp4"
        scene = replace(sample_scene(), size=(19, 9), background=solid((19, 9), (0, 120, 0, 255)))
        result = scene_export.export_mp4(scene, output, et.ExportOptions(fps=Fraction(10), upscale=1),
                                         shutil.which("ffmpeg"), silent_audio=True)
        self.assertEqual(result["encoded_size"], [20, 10])
        probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(output)],
                                          capture_output=True, text=True, check=True).stdout)
        video = next(s for s in probe["streams"] if s["codec_type"] == "video")
        self.assertEqual((video["codec_name"], video["pix_fmt"], video["width"], video["height"]),
                         ("h264", "yuv420p", 20, 10))
        self.assertTrue(any(s["codec_type"] == "audio" for s in probe["streams"]))
        self.assertFalse((self.root / "scene.partial.mp4").exists())
        self.assertTrue((self.root / "scene.mp4.scene-provenance.json").is_file())


class CompiledZipV5Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def roundtrip(self, scene, name="scene.zip", **kw):
        path = self.root / name
        export_compiled_scene(scene, path, **kw)
        return load_scene(path), path

    def test_scale_track_and_mirrored_frames_roundtrip(self):
        scene = sample_scene()
        walker = scene.entities[0]
        flipped = (walker[0], walker[1], tuple((*s[:1], mirrored(s[1]), *s[2:]) for s in walker[2]))
        scene = replace(scene, entities=(flipped, scene.entities[1]))
        loaded, path = self.roundtrip(scene, provenance={"export": "test"})
        self.assertEqual(json.loads(ZipFile(path).read("scene.json"))["version"], 5)
        self.assertEqual(json.loads(ZipFile(path).read("scene-provenance.json")), {"export": "test"})
        self.assertEqual(loaded.scale_motion["walker"].times, (0, 200))
        for time in (0, 50, 120, 199):
            self.assertEqual(loaded.frame_at(time).tobytes(), scene.frame_at(time).tobytes())

    def test_window_roundtrip(self):
        scene = sample_scene()
        part = scene_export._zip_scene(scene, et.ExportOptions(start_ms=60, end_ms=140, transparent=True))
        loaded, path = self.roundtrip(part)
        spec = json.loads(ZipFile(path).read("scene.json"))
        self.assertEqual((spec["window_ms"], spec["duration_ms"], spec["show_background"]), ([60, 140], 200, False))
        self.assertEqual(loaded.duration_ms, 80)
        for time in (0, 30, 79):
            self.assertEqual(loaded.frame_at(time).tobytes(), part.frame_at(time).tobytes())

    def test_old_version_4_zip_still_loads_and_rejects_v5_fields(self):
        scene = replace(sample_scene(), scale_motion={})
        spec, members = encode_scene(scene)
        spec["version"] = 4
        spec.pop("scale_motion", None)
        loaded = load_scene_spec(json.loads(json.dumps(spec)), members.__getitem__)
        self.assertEqual(loaded.frame_at(10).tobytes(), scene.frame_at(10).tobytes())
        spec["window_ms"] = [0, 50]
        with self.assertRaisesRegex(ValueError, "version 5"):
            load_scene_spec(json.loads(json.dumps(spec)), members.__getitem__)

    def test_mirrored_costume_roundtrip(self):
        from scummbucket.cli import main
        from scummbucket.asset_catalogue import build_catalogue
        from scummbucket.asset_coverage import sweep
        from test_m4_scene_acceptance import acceptance_archive, acceptance_recipe
        from contextlib import redirect_stdout
        from io import StringIO

        archive = self.root / "input.zip"
        acceptance_archive(archive)
        (self.root / "catalogue.json").write_text(json.dumps(build_catalogue(sweep(archive))), encoding="utf-8")
        recipe = acceptance_recipe()
        recipe["actors"] = recipe["actors"][:1]
        recipe["objects"] = []
        for state in recipe["actors"][0]["states"]:
            state["tick_ms"] = 1
        recipe["duration_ms"] = 3000  # over 2048 ticks: stored as costume cursor tracks
        recipe["actors"][0]["states"][1]["at_ms"] = 2500
        recipe["palette_cycle"]["updates"][0]["at_ms"] = 4
        recipe_path = self.root / "recipe.json"
        recipe_path.write_text(json.dumps(recipe), encoding="utf-8")
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["scene", "compile", str(archive), "--recipe", str(recipe_path),
                                   "--output-dir", str(self.root / "compiled")]), 0)
        scene = load_scene(self.root / "compiled" / "scene.json")
        entities = []
        found = False
        for name, times, states in scene.entities:
            rows = []
            for state in states:
                sequence = state[1]
                if isinstance(sequence, CostumeSequence):
                    sequence, found = mirrored(sequence), True
                rows.append((state[0], sequence, *state[2:]))
            entities.append((name, times, tuple(rows)))
        self.assertTrue(found)
        scene = replace(scene, entities=tuple(entities))
        loaded, path = self.roundtrip(scene)
        spec = json.loads(ZipFile(path).read("scene.json"))
        self.assertTrue(any(row.get("mirror") == "horizontal" for row in spec["sequences"].values()))
        self.assertTrue(any(isinstance(state[1], MirroredCostumeSequence)
                            for _, _, states in loaded.entities for state in states))
        for time in range(0, scene.duration_ms, max(1, scene.duration_ms // 7)):
            self.assertEqual(loaded.frame_at(time).tobytes(), scene.frame_at(time).tobytes())


if __name__ == "__main__":
    unittest.main()
