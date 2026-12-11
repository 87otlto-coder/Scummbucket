import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from scummbucket.actor_trace import compare_actor_timeline, compare_actor_trace, parse_actor_log
from scummbucket.cli import main
from scummbucket.compiled_scene import load_scene
from scummbucket.scene_compile import actor_palette, compile_scene, inspect_costume
from scummbucket.scene_verify import verify_scene
from test_classic_costume import sample
from test_inspector import chunk, index, make_zip
from test_object_images import synth_obim
from test_palette_probe import fixture

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, "Pillow is required")
class SceneCompileTests(unittest.TestCase):
    def test_stateful_recipe_retains_unselected_limb(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "synthetic.zip"
            room = chunk("ROOM", fixture()[38:])
            costume = bytearray(sample().data)
            for slot, record in ((0, bytes([0, 192, 0, 0, 0, 0, 0, 0])),
                                 (1, bytes([0, 192, 2, 0, 0, 0, 0, 0])),
                                 (4, bytes([0, 128, 3, 0, 0]))):
                struct.pack_into("<H", costume, 60 + slot * 2, len(costume) - 2)
                costume.extend(record)
            struct.pack_into(">I", costume, 4, len(costume))
            dcos = chunk("DCOS", struct.pack("<HBBII", 2, 0, 1, 0, len(room)))
            make_zip(archive, a=index().replace(chunk("DCOS", struct.pack("<HBI", 1, 0, 0)), dcos),
                     b=chunk("LECF", chunk("LOFF", b"\x01\x01" + struct.pack("<I", 30)) +
                             chunk("LFLF", room + costume)))
            tail = " ".join(["65535"] * 14)
            log = "\n".join([
                f"SB-COST start 1 2 1 0 270 0 0 0 {tail}!",
                f"SB-COST start 1 2 1 1 270 25 0 0 {tail}!",
                f"SB-COST advance 1 2 1 1 270 50 0 0 {tail}!Stopping music 32",
            ])
            comparison = compare_actor_timeline(archive, log, room=1, actor=2)
            self.assertEqual(comparison["mismatches"], [])
            self.assertEqual(comparison["retained_limb_states_at_selection"], 2)
            self.assertEqual([row for row in comparison["cold_start_mismatches"] if row["limb"] == 1], [
                {"sample": 1, "time_ms": 25, "limb": 1, "expected": 65535, "observed": 0},
                {"sample": 2, "time_ms": 50, "limb": 1, "expected": 65535, "observed": 0},
            ])
            turning_log = log.replace(
                f"SB-COST start 1 2 1 1 270 25",
                f"SB-COST direction 1 2 1 0 90 10 2 0 {tail}!\n"
                f"SB-COST direction 1 2 1 0 270 15 0 0 {tail}!\n"
                "SB-COST start 1 2 1 1 270 25")
            turning = compare_actor_timeline(archive, turning_log, room=1, actor=2)
            self.assertEqual(turning["direction_changes"], 2)
            self.assertEqual(turning["mismatches"], [])
            changed = log.replace(f"50 0 0 {tail}", f"50 0 1 {tail}")
            self.assertEqual(compare_actor_timeline(archive, changed, room=1, actor=2)["mismatches"], [
                {"sample": 2, "time_ms": 50, "limb": 1, "expected": 0, "observed": 1},
            ])

            common = dict(facing=270, tick_ms=50, position=[4, 5])
            recipe = dict(room=1, duration_ms=150, camera=[1, 0], size=[7, 8], actors=[
                dict(id="actor", costume=1, stateful=True, states=[
                    dict(common, at_ms=0, animation=0),
                    dict(common, at_ms=50, animation=1),
                    dict(common, at_ms=100, animation=0),
                ]),
            ])
            scene = load_scene(compile_scene(archive, recipe, root / "package"))
            draws = [next(scene.drawables_at(ms)) for ms in (0, 50, 100)]
            counts = [sum(value != 0 for value in draw[3].tobytes()) for draw in draws]
            self.assertEqual(counts, [8, 4, 4])
            self.assertEqual(scene.frame_at(50).size, (7, 8))
            recipe["camera"] = [0, 0]
            uncropped = load_scene(compile_scene(archive, recipe, root / "uncropped"))
            self.assertEqual(draws[1][2][0] + 1, next(uncropped.drawables_at(50))[2][0])

            recipe["actors"][0]["states"][0]["animation"] = 1  # Skip initialization.
            uninitialized = load_scene(compile_scene(archive, recipe, root / "uninitialized"))
            self.assertIsNone(next(uninitialized.drawables_at(50))[3].getbbox())

    def test_actor_palette_rejects_invalid_overrides(self):
        costume = sample()
        self.assertEqual(actor_palette(costume, {"1": 255}), costume.palette)
        for invalid in ({"0": 5}, {"16": 5}, {"1": 256}, {"1": True}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                actor_palette(costume, invalid)

    def test_archive_to_timed_actor_and_object_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "synthetic.zip"
            bitmap = bytearray(fixture()[38:])
            color = bitmap.index(b"CLUT") + 8 + 7 * 3
            bitmap[color:color + 3] = bytes([10, 200, 30])
            bitmap = bytes(bitmap)
            rmim = bitmap.index(b"RMIM")
            im00 = bitmap.index(b"IM00")
            mask = chunk("ZP01", struct.pack("<H", 10) + bytes([0x88, 0x80]))
            children = bitmap[:rmim] + chunk(
                "RMIM", bitmap[rmim + 8:im00] + chunk("IM00", bitmap[im00 + 8:] + mask))
            children += chunk("TRNS", b"\x05") + synth_obim()
            children += chunk("OBCD", chunk("CDHD", struct.pack("<H", 99) + bytes(11)))
            loff = chunk("LOFF", b"\x01\x01" + struct.pack("<I", 30))
            room = chunk("ROOM", children)
            costume = bytearray(sample().data)
            costume[11:13] = bytes([5, 6])
            costume[86:91] = bytes([0, 128, 0, 0, 1])
            costume[96:98] = bytes([0, 1])
            costume[106:108] = (len(costume) - 2).to_bytes(2, "little")
            costume.extend(struct.pack("<HHhhhh", 1, 1, 0, 0, 0, 0) + bytes([0x21]))
            costume[4:8] = len(costume).to_bytes(4, "big")
            dcos = chunk("DCOS", struct.pack("<HBBII", 2, 0, 1, 0, len(room)))
            old_dcos = chunk("DCOS", struct.pack("<HBI", 1, 0, 0))
            make_zip(archive, a=index().replace(old_dcos, dcos),
                     b=chunk("LECF", loff + chunk("LFLF", room + costume)))
            catalog = inspect_costume(archive, 1)
            self.assertIn({"animation": 2, "facing": 270, "status": "supported", "ticks": 2, "playback": "cycle", "loop_start_tick": 0},
                          catalog["sequences"])
            self.assertTrue(any(row["status"] == "unsupported" for row in catalog["sequences"]))
            trace = {"costume": 1, "animation": 2, "facing": 270, "samples": [
                {"tick": tick, "time_ms": 50 * tick, "limb_positions": [cursor] + [65535] * 15}
                for tick, cursor in enumerate((0, 1, 0))
            ]}
            log = "\n".join(
                f"WARNING: SB-COST {kind} 9 10 1 2 270 {50 * tick} " +
                " ".join(str(value) for value in sample["limb_positions"]) + "!"
                for tick, (kind, sample) in enumerate(zip(("start", "advance", "advance"), trace["samples"]))
            )
            self.assertEqual(parse_actor_log(log, room=9, actor=10, animation=2), trace)
            with self.assertRaisesRegex(ValueError, "No matching actor"):
                parse_actor_log(log, room=9, actor=11, animation=2)
            comparison = compare_actor_trace(archive, trace)
            self.assertEqual(comparison["mismatches"], [])
            self.assertEqual(comparison["poses_covered"], 2)
            self.assertTrue(comparison["sampled_after_wrap"])
            trace["samples"][1]["limb_positions"][0] = 0
            self.assertEqual(compare_actor_trace(archive, trace)["mismatches"], [
                {"tick": 1, "limb": 0, "expected": 1, "observed": 0}])
            recipe = root / "recipe.json"
            recipe.write_text(json.dumps({
                "room": 1, "duration_ms": 200, "room_masks": ["ZP01"],
                "actors": [{"id": "actor", "costume": 1, "states": [
                    {"at_ms": 0, "animation": 2, "facing": 270, "tick_ms": 50,
                     "position": [4, 5], "depth": 1, "loop": True}]},
                    {"id": "second", "costume": 1, "palette_overrides": {"2": 7}, "states": [
                    {"at_ms": 0, "animation": 2, "facing": 270, "tick_ms": 50,
                     "position": [6, 5], "phase_ms": 50, "depth": 1, "loop": True}]}],
                "objects": [{"id": "prop", "object": 99, "states": [
                    {"at_ms": 0, "image": "IM01", "position": [0, 0]},
                    {"at_ms": 100, "image": "IM02", "position": [0, 0], "occlusion_mask": "ZP01"},
                ]}],
            }), encoding="utf-8")
            out = root / "package"
            self.assertEqual(main(["scene", "compile", str(archive), "--recipe", str(recipe),
                                   "--output-dir", str(out)]), 0)
            scene = load_scene(out / "scene.json")
            self.assertEqual(scene.frame_at(0).getpixel((0, 0)), (250, 10, 20, 255))
            self.assertEqual(scene.frame_at(100).getpixel((0, 0)), (250, 10, 20, 255))
            self.assertEqual(scene.frame_at(100).getpixel((1, 0)), (0, 0, 0, 255))
            self.assertEqual(scene.frame_at(50).getpixel((4, 5)), (5, 30, 240, 255))
            self.assertEqual(scene.frame_at(0).getpixel((4, 3)), (5, 30, 240, 255))
            self.assertEqual(scene.frame_at(50).getpixel((4, 3)), (250, 10, 20, 255))
            self.assertEqual(scene.frame_at(0).getpixel((6, 3)), (250, 10, 20, 255))
            self.assertEqual(scene.frame_at(50).getpixel((6, 3)), (10, 200, 30, 255))
            self.assertEqual(scene.frame_at(0).getpixel((6, 5)), (10, 200, 30, 255))
            animated_recipe = json.loads(recipe.read_text(encoding="utf-8"))
            animated_recipe["palette_cycle"] = {"tick_ms": 25, "counter_delta": 2}
            animated = load_scene(compile_scene(archive, animated_recipe, root / "animated"))
            initial = animated.frame_at(0).tobytes()
            self.assertEqual(initial, scene.frame_at(0).tobytes())
            red, blue = (250, 10, 20, 255), (5, 30, 240, 255)
            for x, y in ((0, 0), (2, 0), (4, 3)):
                with self.subTest(pixel=(x, y)):
                    control = scene.frame_at(50).getpixel((x, y))
                    self.assertIn(control, (red, blue))
                    self.assertEqual(animated.frame_at(50).getpixel((x, y)), blue if control == red else red)
            self.assertEqual(animated.frame_at(50).getpixel((6, 3)), (10, 200, 30, 255))
            self.assertEqual(animated.frame_at(0).tobytes(), initial)
            self.assertEqual(animated.frame_at(100).tobytes(), scene.frame_at(100).tobytes())
            animated_recipe["palette_cycle"] = {"updates": [
                {"at_ms": 7, "counter_delta": 1},
                {"at_ms": 45, "counter_delta": 3},
                {"at_ms": 45, "index": 6, "rgb": [23, 45, 67]},
            ]}
            scheduled = load_scene(compile_scene(archive, animated_recipe, root / "scheduled"))
            self.assertEqual(scheduled.frame_at(44).tobytes(), scene.frame_at(44).tobytes())
            self.assertEqual(scheduled.palette_times, (0, 45))
            control_bytes = animated.frame_at(50).tobytes()
            pixels = (control_bytes[i:i + 4] for i in range(0, len(control_bytes), 4))
            expected = b"".join(bytes([23, 45, 67, 255]) if pixel == bytes(red) else pixel
                                for pixel in pixels)
            self.assertEqual(scheduled.frame_at(50).tobytes(), expected)
            animated_recipe["palette_cycle"]["updates"].reverse()
            with self.assertRaisesRegex(ValueError, "ascending"):
                compile_scene(archive, animated_recipe, root / "reversed")
            manifest = json.loads((out / "scene.json").read_text(encoding="utf-8"))
            first, second = [item["states"][0]["sequence"] for item in manifest["entities"][-2:]]
            self.assertNotEqual(first, second)
            self.assertEqual(manifest["sequences"][first]["provenance"]["effective_costume_palette"][2], 6)
            self.assertEqual(manifest["sequences"][second]["provenance"]["effective_costume_palette"][2], 7)
            self.assertEqual(scene.export_png(root / "frames", 10), 2)
            references = root / "references.json"
            frame_path = root / "expected.png"
            expected = Image.new("RGBA", (8, 8))
            expected.putdata([
                (10, 200, 30, 255) if (x, y) == (6, 5) else
                (250, 10, 20, 255) if (x, y) == (5, 3) else
                (5, 30, 240, 255) if x % 2 or (x == 4 and y in (3, 4, 5)) else
                (250, 10, 20, 255)
                for y in range(8) for x in range(8)
            ])
            expected.save(frame_path)
            def verify():
                references.write_text(json.dumps({"version": 1, "frames": [{
                    "time_ms": 0, "path": frame_path.name,
                    "sha256": hashlib.sha256(frame_path.read_bytes()).hexdigest(),
                }]}), encoding="utf-8")
                return verify_scene(out / "scene.json", references)
            self.assertEqual(verify()["mismatches"], 0)
            expected.putpixel((6, 5), (0, 0, 0, 255))
            expected.save(frame_path)
            self.assertEqual(verify()["frames"][0]["mismatch_bounds"], [6, 5, 7, 6])

            scaled_recipe = json.loads(recipe.read_text(encoding="utf-8"))
            state = scaled_recipe["actors"][0]["states"][0]
            state["native_scale"] = 128
            recipe.write_text(json.dumps(scaled_recipe), encoding="utf-8")
            scaled_out = root / "scaled"
            self.assertEqual(main(["scene", "compile", str(archive), "--recipe", str(recipe),
                                   "--output-dir", str(scaled_out)]), 0)
            scaled_manifest = json.loads((scaled_out / "scene.json").read_text(encoding="utf-8"))
            key = scaled_manifest["entities"][-2]["states"][0]["sequence"]
            self.assertEqual(scaled_manifest["sequences"][key]["provenance"]["native_scale"], 128)
            scaled_scene = load_scene(scaled_out / "scene.json")
            self.assertNotEqual(scaled_scene.frame_at(0).tobytes(), scene.frame_at(0).tobytes())
            self.assertEqual(scaled_scene.frame_at(0).getpixel((0, 0)), (250, 10, 20, 255))
