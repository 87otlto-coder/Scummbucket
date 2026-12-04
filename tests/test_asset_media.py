from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from shutil import copytree
import struct
import tempfile
import unittest
import wave

from scummbucket.asset_catalogue import build_catalogue
from scummbucket.asset_coverage import main as coverage_main
from scummbucket.asset_media import media_gaps, media_inventory, pack_media, pack_media_manifests, validate_media
from scummbucket.audio_batch import run as run_audio_batch
from scummbucket.audio_capture_checklist import capture_checklist
from scummbucket.audio_media import export_audio_manifest
from scummbucket.audio_runtime_audit import observed_boundaries
from scummbucket.inspector import inspect_archive
from scummbucket.compiled_scene import load_scene
from scummbucket.cli import main
from scummbucket.music import pcm_wave
from scummbucket.scene_compile import compile_scene
from scummbucket.scene_media import package_scene
from test_m4_scene_acceptance import acceptance_archive, acceptance_recipe, expected_frame
from test_inspector import chunk
from test_mi2_dos_music import chunk as sound_chunk


class MediaBatchTests(unittest.TestCase):
    def test_costume_gaps_distinguish_playable_long_tracks_and_inherited_state(self):
        cold = [("tick_limit", ["scene_preview"]), ("no_drawable_cels", []), ("failed", [])]
        resource = {"tracks": [
            {"archive_status": "failed", "cold_start_status": status, "scene_roles": roles}
            for status, roles in cold
        ]}
        self.assertEqual(media_gaps([resource])["costume_tracks"], {
            "drawable_with_scene": 1,
            "drawable_playback_unestablished": 1,
            "archive_decode_failure": 1,
        })

    def test_batch_resumes_a_missing_media_file_and_rejects_plan_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "synthetic.zip"
            acceptance_archive(archive)
            payload = b'{"synthetic":true}'
            manifest = root / "extra.json"
            manifest.write_text(json.dumps({"schema": "scummbucket-media-input/1", "media": [
                {"key": "object:1:99", "role": "notes", "path": "notes.json", "sha256": sha256(payload).hexdigest()},
            ]}), encoding="utf-8")
            output = root / "batch"
            args = ["batch", str(archive), "--output-dir", str(output), "--media-manifest", str(manifest)]
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(main(args), 2)
            first = json.loads(captured.getvalue())
            self.assertEqual(first["status"], "incomplete")
            self.assertEqual(first["failures"][0]["category"], "object")
            self.assertTrue((output / first["batch_report"]).is_file())
            room_png = output / "room/room-001.png"
            initial = room_png.read_bytes()
            self.assertFalse((output / "portable/catalogue.json").exists())
            (root / "notes.json").write_bytes(payload)
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(main([*args, "--resume"]), 0)
            completed = json.loads(captured.getvalue())
            self.assertEqual(completed["validation"], {"references": 11, "unique_files": 6})
            self.assertEqual(room_png.read_bytes(), initial)
            self.assertTrue((output / completed["catalogue"]).is_file())
            inventory = json.loads((output / completed["media_inventory"]).read_bytes())
            self.assertEqual(inventory["counts"]["costume"], {"missing": 1})
            self.assertEqual(inventory["counts"], completed["media_counts"])
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(main([*args, "--resume"]), 0)
            self.assertEqual(json.loads(captured.getvalue()), completed)
            with redirect_stderr(StringIO()) as errors:
                self.assertEqual(main([*args, "--resume", "--category", "room"]), 2)
            self.assertIn("Batch plan differs", errors.getvalue())

    def test_batch_captures_resume_and_report_wav_and_trace_separately(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "synthetic.zip"
            acceptance_archive(archive, sound_chunk=chunk("SOUN", sound_chunk(b"SOU ", sound_chunk(b"ADL ", b"test"))))
            sources = inspect_archive(archive)[0]["sources"]
            wav_capture, trace = root / "wav", root / "trace"
            wav_capture.mkdir()
            trace.mkdir()
            common = dict(hardware="adlib", rendition_tag="ADL ", archive_sources=sources, renderer_sha256="c" * 64)
            start = "MI2A start room=1 requested_sound=1!\nMI2A rendition sound=1 tag=41444c20!\n"
            stop = "MI2A stop frame=128 sound=1 reason=end_of_track!\n"
            trace_log = start + stop + "MI2A complete frames=512!\n"
            trace_manifest = dict(common, mode="trace-only", sound=1, capture_frames=512, sample_rate=48000,
                                  mixer_block_frames=128, last_nonzero_pcm_frame=127, trailing_zero_pcm_frames=384,
                                  **observed_boundaries(trace_log, 1, 512))
            (trace / "manifest.json").write_text(json.dumps(trace_manifest), encoding="utf-8")
            (trace / "console.log").write_text(
                trace_log + "MI2A signal_end frame_exclusive=128 block_frames=128!\n", encoding="utf-8")
            boundary = dict(sources=sources, sounds=[
                dict(id=1, renditions=[dict(tag="ADL ", boundary_status="authored_control_flow")]),
                dict(id=2, renditions=[dict(tag="SPK ", boundary_status="linear_end_candidate",
                                            track_endpoints=[{"track": 0, "tick": 10, "linear_microseconds": 1000001}])]),
            ])
            checklist = capture_checklist(boundary, [trace])
            pending = checklist["pending"]
            self.assertEqual([(row["sound"], row["seconds"]) for row in checklist["trace_queue"]], [(2, 4)])
            self.assertEqual([(row["sound"], row["priority"]) for row in pending], [(1, 0), (2, 1)])
            budget = pending[0]["capture_budget"]
            self.assertEqual((budget["seconds"], budget["frames"], budget["minimum_frames"]), (1, 48000, 24256))
            self.assertIsNone(pending[1]["capture_budget"])
            pcm = b"\x12\0" * 128 + b"\0\0" * (budget["frames"] - 128)
            wav_manifest = dict(common, mode="sound", requested_sound=1, frames=budget["frames"], engine_room=1,
                                wav="capture.wav", channels=1, sample_width_bytes=2,
                                sample_rate=budget["sample_rate"], pcm_sha256=sha256(pcm).hexdigest())
            (wav_capture / "manifest.json").write_text(json.dumps(wav_manifest), encoding="utf-8")
            (wav_capture / "console.log").write_text(
                start + stop + f"MI2A complete frames={budget['frames']}!\n", encoding="utf-8")
            trace_copy = root / "trace-copy"
            copytree(trace, trace_copy)
            output = root / "batch"
            args = ["batch", str(archive), "--output-dir", str(output),
                    "--audio-capture", str(wav_capture), "--audio-capture", str(trace),
                    "--audio-capture", str(trace_copy)]
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(main(args), 2)
            failed = json.loads(captured.getvalue())
            self.assertEqual(failed["categories"]["audio_capture"], {"verified_wav": 0, "trace_only": 2, "failed": 1})
            self.assertEqual(failed["failures"][0]["directory"], str(wav_capture.resolve()))
            self.assertFalse((output / "portable/catalogue.json").exists())
            with wave.open(str(wav_capture / "capture.wav"), "wb") as wav:
                wav.setparams((1, 2, budget["sample_rate"], 0, "NONE", "not compressed"))
                wav.writeframes(pcm)
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(main([*args, "--resume"]), 0, captured.getvalue())
            completed = json.loads(captured.getvalue())
            self.assertEqual(completed["categories"]["audio_capture"],
                             {"verified_wav": 1, "trace_only": 2, "failed": 0})
            inventory = json.loads((output / completed["media_inventory"]).read_bytes())
            sound = next(row for row in inventory["resources"] if row["key"] == "sound:1")
            rendition, = sound["renditions"]
            self.assertEqual(len(rendition["evidence_roles"]), 2)
            self.assertEqual(len(rendition["wav_roles"]), 1)
            checked = capture_checklist(boundary, [trace, wav_capture])
            self.assertEqual(checked["eligible_wav_renditions"], 1)
            self.assertEqual([row["sound"] for row in checked["pending"]], [2])

            catalogue = build_catalogue(json.loads((output / completed["coverage_report"]).read_bytes()))
            delivery = root / "native-audio"
            first = run_audio_batch(archive, root / "missing-renderer", catalogue, checklist, delivery,
                                    existing=[root], limit=0, workers=2)
            self.assertEqual([row["status"] for row in first["renditions"]], ["verified_existing", "pending"])
            self.assertEqual(first["renditions"][0]["kind"], "complete_track")
            media_path = delivery / "media.json"
            initial = media_path.read_bytes()
            run_audio_batch(archive, root / "missing-renderer", catalogue, checklist, delivery,
                            existing=[root], limit=0)
            self.assertEqual(media_path.read_bytes(), initial)
            (wav_capture / "capture.wav").write_bytes(b"broken")
            recovered = run_audio_batch(archive, root / "missing-renderer", catalogue, checklist, delivery,
                                        existing=[root], limit=0)
            self.assertEqual(recovered["renditions"][0]["status"], "pending")
            self.assertEqual(len(recovered["rejected_captures"]), 1)
            self.assertFalse(json.loads(media_path.read_bytes())["media"])


    def test_merge_graphics_scene_and_source_verified_samples(self):
        try:
            import PIL
        except ImportError:
            self.skipTest("Pillow is required")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pcm = bytes([128, 240, 0, 169])
            voc = b"\x01" + (len(pcm) + 2).to_bytes(3, "little") + b"\xa5\0" + pcm
            sbl = sound_chunk(b"SBL ", sound_chunk(b"AUhd", bytes(3)) + sound_chunk(b"AUdt", voc))
            archive = root / "synthetic.zip"
            acceptance_archive(archive, sound_chunk=chunk("SOUN", sound_chunk(b"SOU ", sbl)))
            report, graphics = root / "audit.json", root / "graphics.json"
            self.assertEqual(coverage_main([str(archive), "--output", str(report),
                "--room-images", str(root / "layers"), "--media-manifest", str(graphics)]), 0)
            catalogue = build_catalogue(json.loads(report.read_bytes()))
            scene = compile_scene(archive, acceptance_recipe(), root / "scene")
            package_scene(scene, catalogue, root / "scene-media")
            wav = root / "sample.wav"
            wav.write_bytes(pcm_wave(pcm, 11025))
            audio = root / "audio-media"
            export_audio_manifest(catalogue, [], audio, archive=archive, sampled=[(1, wav)])
            manifests = [graphics, root / "scene-media/media.json", audio / "media.json"]
            entries = [(json.loads(path.read_bytes()), path.parent) for path in manifests]
            package = root / "portable"
            self.assertEqual(pack_media_manifests(catalogue, entries, package)["status"], "success")
            self.assertEqual(pack_media_manifests(catalogue, reversed(entries), package)["catalogue"], "reused")
            packed = json.loads((package / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(packed, package), {"references": 5, "unique_files": 4})
            costume = next(a for a in packed["assets"] if a["key"] == "costume:1")
            self.assertEqual(load_scene(package / costume["media"][0]["path"]).frame_at(75).tobytes(),
                             expected_frame(75).tobytes())
            sound = next(a for a in packed["assets"] if a["key"] == "sound:1")
            evidence_link = next(ref for ref in sound["media"] if ref["path"].endswith(".json"))
            evidence = json.loads((package / evidence_link["path"]).read_bytes())
            self.assertEqual(evidence["sample_count"], 4)
            self.assertEqual(evidence["pcm_sha256"], sha256(pcm).hexdigest())
            batch_output = root / "batch"
            args = ["batch", str(archive), "--output-dir", str(batch_output),
                    "--media-manifest", str(manifests[1]), "--soundblaster", "1", str(wav)]
            wav.write_bytes(pcm_wave(bytes([128, 240, 1, 169]), 11025))
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(main(args), 2)
            failed = json.loads(captured.getvalue())
            self.assertEqual(failed["categories"]["sound"], {"verified": 0, "failed": 1})
            self.assertEqual(failed["failures"][0]["key"], "sound:1")
            self.assertIn("sample bytes differ", failed["failures"][0]["reason"])
            self.assertFalse((batch_output / "portable/catalogue.json").exists())
            wav.write_bytes(pcm_wave(pcm, 11025))
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(main([*args, "--resume"]), 0, captured.getvalue())
            batch = json.loads(captured.getvalue())
            self.assertEqual(batch["categories"]["sound"], {"verified": 1, "failed": 0})
            self.assertEqual(batch["validation"], {"references": 14, "unique_files": 8})
            with redirect_stdout(StringIO()) as captured:
                self.assertEqual(main([*args, "--resume"]), 0)
            self.assertEqual(json.loads(captured.getvalue()), batch)
            inventory = json.loads((batch_output / batch["media_inventory"]).read_bytes())
            self.assertEqual(inventory["counts"]["costume"], {"verified_media": 1})
            self.assertEqual(inventory["counts"]["sound"], {"verified_media": 1})
            self.assertEqual([row["key"] for row in inventory["resources"]],
                             sorted(asset["key"] for asset in packed["assets"]))
            rows = {row["key"]: row for row in inventory["resources"]}
            tracks = rows["costume:1"]["tracks"]
            self.assertEqual({(row["animation"], row["facing"]) for row in tracks if row["scene_roles"]},
                             {(0, 270), (1, 270)})
            self.assertTrue(any(not row["scene_roles"] for row in tracks))
            rendition, = rows["sound:1"]["renditions"]
            self.assertEqual((rendition["tag"], rendition["status"]), ("SBL ", "verified_wav"))
            self.assertEqual(len(rendition["wav_roles"]), 1)
            self.assertEqual(batch["media_gaps"], inventory["gaps"])
            self.assertEqual(inventory["gaps"]["costume_tracks"]["drawable_with_scene"], 1)
            self.assertEqual(inventory["gaps"]["sound_renditions_by_tag"], {"SBL ": {"verified_wav": 1}})
            sound["media"] = [evidence_link]
            evidence_only = media_inventory(packed, package)
            self.assertEqual(evidence_only["counts"]["sound"], {"evidence_only": 1})
            sound_row = next(row for row in evidence_only["resources"] if row["key"] == "sound:1")
            self.assertEqual(sound_row["renditions"][0]["status"], "evidence_only")
            self.assertEqual(evidence_only["gaps"]["sound_renditions_by_tag"], {"SBL ": {"evidence_only": 1}})
            (package / evidence_link["path"]).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Media hash differs"):
                media_inventory(packed, package)
            wav.write_bytes(pcm_wave(bytes([128, 240, 1, 169]), 11025))
            with self.assertRaisesRegex(ValueError, "sample bytes differ"):
                export_audio_manifest(catalogue, [], root / "negative", archive=archive, sampled=[(1, wav)])
            changed_sources = dict(entries[0][0], sources=[])
            with self.assertRaisesRegex(ValueError, "archive provenance differ"):
                pack_media_manifests(catalogue, [(changed_sources, root), *entries[1:]], root / "wrong")

    def test_room_depth_mask_and_font_atlas_publish_portable_links(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is required")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "synthetic.zip"
            char = chunk("CHAR", bytes(21) + struct.pack("<BBHII", 2, 5, 2, 12, 17)
                         + struct.pack("<BBbbB", 2, 2, -1, 2, 0b00011011)
                         + struct.pack("<BBbb", 0, 0, 2, 0))
            acceptance_archive(archive, font_chunk=char)
            layers, fonts = root / "layers", root / "fonts"
            report, manifest = root / "report.json", root / "media.json"
            args = [str(archive), "--room-images", str(layers), "--room-depth-masks",
                    "--font-images", str(fonts), "--font-glyph-images"]
            self.assertEqual(coverage_main([*args, "--output", str(report), "--media-manifest", str(manifest)]), 0)
            generated = json.loads(manifest.read_bytes())
            self.assertEqual({r["role"] for r in generated["media"]},
                             {"room_layer", "zp01", "atlas", "character_map", "glyph_000"})
            package = root / "portable"
            self.assertEqual(pack_media(build_catalogue(json.loads(report.read_bytes())),
                                        generated, root, package)["status"], "success")
            catalogue = json.loads((package / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(catalogue, package), {"references": 5, "unique_files": 5})
            with Image.open(layers / "room-001-zp01.png") as pixels:
                self.assertEqual([pixels.getpixel((x, 0)) for x in range(8)], [0, 0, 0, 0, 0, 255, 0, 0])
            mapping = json.loads((fonts / "font-001-characters-with-glyphs.json").read_bytes())
            self.assertEqual(mapping["glyphs"][0]["atlas_rect"], [1, 1, 2, 2])
            self.assertEqual(mapping["glyphs"][0]["offset_x"], -1)
            self.assertEqual(mapping["glyphs"][0]["advance"], 1)
            self.assertEqual(mapping["glyphs"][1]["glyph_image"], {"status": "zero_area"})
            glyph_ref = mapping["glyphs"][0]["glyph_image"]
            packed_font = next(asset for asset in catalogue["assets"] if asset["key"] == "font:1")
            glyph_link = next(media for media in packed_font["media"] if media["role"] == "glyph_000")
            self.assertEqual(glyph_ref, {k: glyph_link[k] for k in ("role", "sha256")})
            with Image.open(fonts / "font-001-atlas.png") as pixels:
                self.assertEqual([pixels.getpixel((x, y)) for y in (1, 2) for x in (1, 2)],
                                 [(0, 0, 0, 0), (85, 85, 85, 255), (170, 170, 170, 255), (255, 255, 255, 255)])
                with Image.open(package / glyph_link["path"]) as glyph:
                    self.assertEqual(glyph.size, (2, 2))
                    self.assertEqual(glyph.tobytes(), pixels.crop((1, 1, 3, 3)).tobytes())
            repeat = root / "media-repeat.json"
            self.assertEqual(coverage_main([*args, "--output", str(root / "repeat.json"),
                "--media-manifest", str(repeat), "--resume-room-images", "--resume-font-images"]), 0)
            self.assertEqual(manifest.read_bytes(), repeat.read_bytes())

    def test_native_export_manifest_skips_conflicting_file_and_preserves_decode_status(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "synthetic.zip"
            acceptance_archive(archive)
            layers, states = root / "layers", root / "states"
            args = [str(archive), "--room-images", str(layers), "--object-images", str(states)]
            report, manifest = root / "report.json", root / "media.json"
            self.assertEqual(coverage_main([*args, "--output", str(report), "--media-manifest", str(manifest)]), 0)
            generated = json.loads(manifest.read_bytes())
            self.assertEqual(len(generated["media"]), 9)
            package = root / "package"
            metadata = build_catalogue(json.loads(report.read_bytes()))
            self.assertEqual(pack_media(metadata, generated, root, package)["status"], "success")
            packaged = json.loads((package / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(packaged, package), {"references": 9, "unique_files": 4})
            conflict = states / "object-001-00099-im01.png"
            conflict.write_bytes(b"changed")
            report, manifest = root / "resume.json", root / "resume-media.json"
            self.assertEqual(coverage_main([*args, "--output", str(report), "--media-manifest", str(manifest),
                                            "--resume-room-images", "--resume-object-images"]), 2)
            self.assertEqual(conflict.read_bytes(), b"changed")
            self.assertEqual(json.loads(report.read_bytes())["objects"][0]["states"][0]["status"], "decoded")
            partial = json.loads(manifest.read_bytes())
            self.assertEqual((len(partial["media"]), partial["failed_exports"]), (8, 1))

    def test_resume_deduplicate_relocate_and_reject_corruption(self):
        report = dict(schema="mi2-asset-coverage/1", sources=[], summary={},
                      rooms=[{"id": 1}], objects=[{"id": 2, "room": 1}], costumes=[],
                      fonts=[], scripts=[], sounds=[])
        catalogue = build_catalogue(report)
        metadata = b'{"synthetic":true}'
        digest = sha256(metadata).hexdigest()
        manifest = {"schema": "scummbucket-media-input/1", "media": [
            {"key": "object:1:2", "role": "metadata", "path": "one.json", "sha256": digest},
            {"key": "room:1", "role": "metadata", "path": "two.json", "sha256": digest},
        ]}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first, second = root / "one.json", root / "two.json"
            first.write_bytes(metadata)
            second.write_bytes(b"invalid")
            output = root / "package"
            failed = pack_media(catalogue, manifest, root, output)
            self.assertEqual([row["status"] for row in failed["media"]], ["written", "failed"])
            self.assertFalse((output / "catalogue.json").exists())
            second.write_bytes(metadata)
            completed = pack_media(catalogue, manifest, root, output)
            self.assertEqual([row["status"] for row in completed["media"]], ["reused", "reused"])
            self.assertEqual(completed["catalogue"], "written")
            self.assertEqual(pack_media(catalogue, manifest, root, output)["catalogue"], "reused")
            moved = output.rename(root / "moved")
            packaged = json.loads((moved / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(packaged, moved), {"references": 2, "unique_files": 1})
            path, = (moved / "media").iterdir()
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Media hash differs"):
                validate_media(packaged, moved)
