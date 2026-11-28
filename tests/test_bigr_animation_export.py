import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scummbucket import bigr_animation_export as animation_export
from scummbucket.bigr_export import BigR, SCHEMA, canonical, digest

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, "Pillow optional dependency absent")
class Room7AnimationPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.palette = bytearray(768)
        self.palette[:6] = bytes([10, 20, 30, 40, 50, 60])
        self.rows = []
        self.original_pngs = {}
        for number, present_ms, reverse in [(1, 100, False), (2, 120, True), (3, 30000, False)]:
            indices = bytes([1, 0] * (320 * 144 // 2)) if reverse else bytes([0, 1] * (320 * 144 // 2))
            image = Image.frombytes("P", (320, 144), indices)
            image.putpalette(bytes(self.palette))
            filename = f"frame-{number:04d}.png"
            path = self.source / filename
            image.save(path, format="PNG")
            raw = path.read_bytes()
            self.original_pngs[filename] = digest(raw)
            self.rows.append({
                "frame": number,
                "file": filename,
                "present_ms": present_ms,
                "png_sha256": digest(raw),
                "indexed_sha256": digest(indices),
                "palette_sha256": digest(bytes(self.palette)),
            })
        self.archive_hashes = {
            "MONKEY2.000": "a" * 64,
            "MONKEY2.001": "b" * 64,
        }
        self.manifest = {
            "schema": animation_export.ROOM7_SCHEMA,
            "edition": "Monkey Island 2, original DOS VGA",
            "room_id": 7,
            "geometry": [320, 144],
            "archive_sha256": self.archive_hashes,
            "capture": "synthetic-test-capture",
            "frame_count": 3,
            "all_indexed_comparisons_exact": True,
            "palette_source": "engine-observed post-presentation palette; not independently forecast here",
            "timing_source": "engine-associated SDL presentation milliseconds",
            "room12_frames_included": False,
            "gap_policy": "separate playbacks, never interpolate skipped engine ticks",
            "segments": [
                {
                    "segment": 1, "first_frame": 1, "last_frame": 2,
                    "first_tick": 10, "last_tick": 11,
                    "first_presentation_ms": 100, "last_presentation_ms": 120,
                    "omitted_ticks_before": None, "frames": self.rows[:2],
                },
                {
                    "segment": 2, "first_frame": 3, "last_frame": 3,
                    "first_tick": 163, "last_tick": 163,
                    "first_presentation_ms": 30000, "last_presentation_ms": 30000,
                    "omitted_ticks_before": 151, "frames": self.rows[2:],
                },
            ],
        }
        self.manifest_path = self.source / "animation.json"
        self.manifest_path.write_text(json.dumps(self.manifest, separators=(",", ":")), encoding="utf-8")
        self.manifest_hash = digest(self.manifest_path.read_bytes())
        self.patch = patch.multiple(
            animation_export,
            ROOM7_MANIFEST_SHA256=self.manifest_hash,
            ROOM7_ARCHIVES=self.archive_hashes,
            ROOM7_FRAME_COUNT=3,
        )
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_packages_only_one_continuous_segment_and_uses_next_capture_timestamp(self):
        package = self.root / "partial"
        info = animation_export.build_room7_segment_package(
            self.manifest_path, 1, package, start_frame=1, frame_count=1,
        )
        manifest = json.loads((package / "manifest.json").read_bytes())
        self.assertEqual(info["frameCount"], 1)
        self.assertEqual(manifest["kind"], "animation")
        self.assertEqual(manifest["animation"]["canvas"], {"width": 320, "height": 144})
        frame = manifest["animation"]["frames"][0]
        self.assertEqual(frame["durationMs"], 20)
        self.assertEqual(frame["metadata"]["durationSource"], "next-frame SDL presentation timestamp delta")
        self.assertEqual(frame["metadata"]["engineTick"], 10)
        self.assertEqual(frame["sourcePlacement"], {"x": 0, "y": 0, "width": 320, "height": 144})
        payload = (package / frame["raster"]["pixels"]).read_bytes()
        self.assertEqual(len(payload), 320 * 144 * 4)
        self.assertEqual(digest(payload), manifest["payloads"][frame["raster"]["pixels"]]["sha256"])
        self.assertEqual(info["sourceManifestSha256"], self.manifest_hash)

    def test_last_captured_frame_requires_explicit_operator_hold(self):
        with self.assertRaisesRegex(ValueError, "final-hold-ms explicitly"):
            animation_export.build_room7_segment_package(
                self.manifest_path, 1, self.root / "missing-hold",
            )
        info = animation_export.build_room7_segment_package(
            self.manifest_path, 1, self.root / "with-hold", final_hold_ms=100,
        )
        self.assertEqual([frame["durationMs"] for frame in info["frames"]], [20, 100])
        manifest = json.loads((self.root / "with-hold" / "manifest.json").read_bytes())
        self.assertEqual(manifest["provenance"]["finalFrameHoldMs"], 100)
        self.assertIn("operator-specified", manifest["animation"]["frames"][-1]["metadata"]["durationSource"])

    def test_final_hold_is_rejected_when_selection_has_a_source_successor(self):
        with self.assertRaisesRegex(ValueError, "only valid when"):
            animation_export.build_room7_segment_package(
                self.manifest_path, 1, self.root / "unused-hold",
                start_frame=1, frame_count=1, final_hold_ms=100,
            )

    def test_gap_cannot_be_joined_across_segments(self):
        with self.assertRaisesRegex(ValueError, "extends beyond"):
            animation_export.build_room7_segment_package(
                self.manifest_path, 1, self.root / "cross-gap", start_frame=1, frame_count=3,
            )
        second = animation_export.build_room7_segment_package(
            self.manifest_path, 2, self.root / "second", final_hold_ms=100,
        )
        self.assertEqual(second["frames"][0]["sourceFrame"], 3)
        self.assertEqual(second["provenance"]["continuousSegment"], 2)

    def test_source_frame_hash_mismatch_is_rejected(self):
        path = self.source / "frame-0001.png"
        path.write_bytes(path.read_bytes() + b"tamper")
        with self.assertRaisesRegex(ValueError, "PNG format or source hash mismatch"):
            animation_export.build_room7_segment_package(
                self.manifest_path, 1, self.root / "bad-source", start_frame=1, frame_count=1,
            )

    @unittest.skipUnless(os.environ.get("BIGR_TEST_CLI"), "Set BIGR_TEST_CLI for real BigR M2 acceptance")
    def test_real_bigr_gif_roundtrip_with_independent_pillow_verification(self):
        output = self.root / "real-bigr"
        result = animation_export.export_room7_segment(
            self.manifest_path, output, segment=1, start_frame=1, frame_count=2,
            final_hold_ms=100, asset_id="synthetic-room7-segment", scale=2,
            cli=os.environ["BIGR_TEST_CLI"],
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["verification"]["frameCount"], 2)
        self.assertEqual(result["verification"]["pixelMismatches"], 0)
        self.assertEqual(result["verification"]["timingMismatches"], 0)
        self.assertEqual(result["timing"]["sourceDurationMs"], 120)
        self.assertEqual(result["timing"]["finalFrameHold"], "operator-specified final hold; not present in source capture")
        self.assertTrue((output / "package" / "manifest.json").is_file())
        with Image.open(output / "animation.gif") as gif:
            self.assertEqual(gif.format, "GIF")
            self.assertEqual(gif.size, (640, 288))
            self.assertEqual(gif.n_frames, 2)
            self.assertEqual(gif.info.get("loop"), 0)
            self.assertEqual([gif.seek(i) or gif.info.get("duration") for i in range(2)], [20, 100])


    @unittest.skipUnless(os.environ.get("BIGR_TEST_CLI"), "Set BIGR_TEST_CLI for real BigR M2 acceptance")
    def test_bigr_binary_transparency_decodes_correctly_in_pillow(self):
        package = self.root / "transparency-package"
        data = package / "data"
        data.mkdir(parents=True)
        frame_pixels = [
            bytes([255, 0, 0, 255, 0, 255, 0, 255]),
            bytes([0, 0, 255, 255, 0, 0, 0, 0]),
        ]
        payloads = {}
        frames = []
        for index, pixels in enumerate(frame_pixels, 1):
            path = f"data/frame-{index:04d}-pixels.bin"
            (package / path).write_bytes(pixels)
            payloads[path] = {"byteLength": len(pixels), "sha256": digest(pixels)}
            frames.append({
                "x": 0, "y": 0, "durationMs": 20, "id": f"transparent-test-{index}",
                "raster": {"width": 2, "height": 1, "format": "rgba8", "pixels": path},
            })
        manifest = {
            "schema": SCHEMA,
            "assetId": "synthetic-transparent-animation",
            "kind": "animation",
            "animation": {"canvas": {"width": 2, "height": 1}, "frames": frames},
            "payloads": payloads,
            "provenance": {"source": "synthetic-transparency-test"},
        }
        (package / "manifest.json").write_bytes(canonical(manifest))
        backend = BigR(os.environ["BIGR_TEST_CLI"])
        caps = backend.capabilities()
        self.assertIn("gif", caps["render"]["outputFormats"])
        checked = backend.run("validate", "--input", package)
        self.assertTrue(checked["valid"])
        output = self.root / "transparent-gif"
        report = backend.run("render", "--input", package, "--output", output,
                             "--format", "gif")
        self.assertEqual(report["output"]["frameCount"], 2)
        with Image.open(output / "animation.gif") as gif:
            self.assertEqual(gif.format, "GIF")
            self.assertEqual(gif.info.get("loop"), 0)
            self.assertEqual(gif.n_frames, 2)
            gif.seek(0)
            self.assertEqual(gif.convert("RGBA").tobytes(), frame_pixels[0])
            gif.seek(1)
            self.assertEqual(gif.convert("RGBA").tobytes(), frame_pixels[1])
            self.assertEqual([gif.seek(i) or gif.info.get("duration") for i in range(2)], [20, 20])


if __name__ == "__main__":
    unittest.main()
