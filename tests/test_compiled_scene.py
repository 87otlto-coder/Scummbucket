import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scummbucket.compiled_scene import Frame, Sequence, load_scene
from scummbucket.cli import main

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, "Pillow is required")
class CompiledSceneTests(unittest.TestCase):
    def test_loop_repeats_the_tail_only(self):
        frames = tuple(Frame(marker, (0, 0), end) for marker, end in enumerate((10, 20, 30)))
        sequence = Sequence(frames, (10, 20, 30), 10)
        self.assertEqual([sequence.sample(t, True).image for t in range(0, 71, 10)],
                         [0, 1, 2, 1, 2, 1, 2, 1])
        self.assertEqual(sequence.sample(70, False).image, 2)

    def test_two_packages_share_playback_and_depth_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            for shape, camera in [((8, 8), [0, 0]), ((13, 15), [3, 5])]:
                with self.subTest(shape=shape):
                    self.check_package(Path(tmp), shape, camera)

    def check_package(self, root, shape, camera):
        def asset(name, size, color):
            path = root / (name + ".png")
            Image.new("RGBA", size, color).save(path)
            return {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

        red = (210, 0, 0, 255)
        blue = (0, 0, 210, 255)
        transparent = (0, 0, 0, 0)
        states = {"at_ms": 0, "sequence": "pulse", "position": camera, "loop": True}
        spec = {
            "version": 1, "duration_ms": 300, "size": [5, 3], "camera": camera,
            "background": asset("background", shape, (0, 0, 0, 255)),
            "sequences": {
                "pulse": {"provenance": "synthetic test artwork", "frames": [
                    dict(asset("one", (2, 1), red), duration_ms=100, offset=[-1, 0]),
                    dict(asset("two", (2, 1), blue), duration_ms=100)]},
                "mask": {"provenance": "synthetic test artwork", "frames": [
                    dict(asset("clear", (1, 1), transparent), duration_ms=300)]},
            },
            "entities": [
                {"id": "first", "states": [states]},
                {"id": "second", "states": [
                    dict(states, depth=1, phase_ms=100),
                    dict(states, at_ms=150, depth=1, sequence="mask")]},
            ],
        }
        path = root / "scene.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        scene = load_scene(path)
        from scummbucket.scene_audit import audit_scene

        audit = audit_scene(scene, 20)
        self.assertEqual(audit["samples"], 6)
        self.assertEqual(audit["entities"]["first"]["max_camera_loss_pct"], 50)
        self.assertEqual(audit["entities"]["first"]["max_layer_loss_pct"], 50)
        self.assertEqual(audit["entities"]["second"]["fully_hidden_samples"], 3)
        self.assertEqual(scene.frame_at(0).getpixel((0, 0)), blue)
        self.assertEqual(scene.frame_at(100).getpixel((0, 0)), red)
        self.assertEqual(scene.frame_at(200).getpixel((0, 0)), red)
        self.assertEqual(scene.frame_at(100).tobytes(), load_scene(path).frame_at(100).tobytes())
        out = root / f"frames-{shape[0]}"
        self.assertEqual(scene.export_png(out, "20"), 6)
        with Image.open(out / "frame-000002.png") as exported:
            self.assertEqual(exported.tobytes(), scene.frame_at(100).tobytes())
        gif = root / f"preview-{shape[0]}.gif"
        self.assertEqual(main(["scene", "gif", str(path), "--output", str(gif), "--fps", "20"]), 0)
        with Image.open(gif) as preview:
            self.assertEqual(preview.size, (5, 3))
            self.assertNotIn("loop", preview.info)
            self.assertEqual(preview.convert("RGBA").getpixel((0, 0)), blue)
            durations = []
            for frame in range(preview.n_frames):
                preview.seek(frame)
                durations.append(preview.info["duration"])
            self.assertEqual(sum(durations), 300)
        palette = bytes((0, 0, 0, 210, 0, 0, 0, 0, 210)) + bytes(759)
        indices = bytes((2, 2))
        (root / "palette.rgb").write_bytes(palette)
        (root / "frame.idx").write_bytes(indices)
        spec["palettes"] = {"room": {"path": "palette.rgb",
                                     "sha256": hashlib.sha256(palette).hexdigest()}}
        indexed = spec["sequences"]["pulse"]["frames"][1]
        indexed.update(path="frame.idx", sha256=hashlib.sha256(indices).hexdigest(),
                       encoding="indexed8", size=[2, 1], palette="room",
                       transparent_index=0)
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.assertEqual(load_scene(path).frame_at(0).tobytes(), scene.frame_at(0).tobytes())
        indexed["transparent_index"] = 2
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.assertEqual(load_scene(path).frame_at(0).getpixel((0, 0)), red)
        indexed["transparent_index"] = 0
        mask = Image.new("RGBA", shape, transparent)
        mask.putpixel(tuple(camera), (0, 0, 0, 255))
        mask_path = root / "foreground.png"
        mask.save(mask_path)
        spec["occlusion_masks"] = {"foreground": {
            "path": mask_path.name, "sha256": hashlib.sha256(mask_path.read_bytes()).hexdigest()}}
        spec["entities"][1]["states"][0]["occlusion_mask"] = "foreground"
        path.write_text(json.dumps(spec), encoding="utf-8")
        occluded = load_scene(path)
        self.assertEqual(audit_scene(occluded, 20)["entities"]["second"]["max_mask_loss_pct"], 50)
        self.assertEqual(occluded.frame_at(0).getpixel((0, 0)), red)
        self.assertEqual(occluded.frame_at(0).getpixel((1, 0)), blue)
        self.assertEqual(scene.frame_at(0).getpixel((0, 0)), blue)
        first = spec["entities"][0]["states"][0]
        second = spec["entities"][1]["states"][0]
        first["depth"] = second["depth"]
        first["draw_order"] = 1
        del second["occlusion_mask"]
        path.write_text(json.dumps(spec), encoding="utf-8")
        reordered = load_scene(path).frame_at(0)
        self.assertEqual(reordered.getpixel((0, 0)), red)
        self.assertEqual(reordered.getpixel((1, 0)), blue)
        first["draw_order"] = -1
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.assertEqual(load_scene(path).frame_at(0).getpixel((0, 0)), blue)
        del first["depth"], first["draw_order"]
        second["occlusion_mask"] = "foreground"
        stride = (shape[0] + 7) // 8
        packed = bytearray(stride * shape[1])
        x, y = camera
        packed[y * stride + x // 8] = 0x80 >> (x % 8)
        raw_path = root / "foreground.bin"
        raw_path.write_bytes(packed)
        mask_ref = spec["occlusion_masks"]["foreground"]
        mask_ref.update(path=raw_path.name, sha256=hashlib.sha256(packed).hexdigest(),
                        encoding="packed-msb")
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.assertEqual(load_scene(path).frame_at(0).tobytes(), occluded.frame_at(0).tobytes())
        raw_path.write_bytes(packed[:-1])
        mask_ref["sha256"] = hashlib.sha256(packed[:-1]).hexdigest()
        path.write_text(json.dumps(spec), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "invalid byte count"):
            load_scene(path)
        raw_path.write_bytes(packed)
        mask_ref["sha256"] = hashlib.sha256(packed).hexdigest()
        spec["entities"][1]["states"][0]["occlusion_mask"] = "missing"
        path.write_text(json.dumps(spec), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Unknown occlusion mask"):
            load_scene(path)
        spec["entities"][1]["states"][0]["occlusion_mask"] = "foreground"
        spec["entities"][0]["states"][0]["sequence"] = "unavailable"
        path.write_text(json.dumps(spec), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Unknown sequence"):
            load_scene(path)
