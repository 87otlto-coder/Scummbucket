from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from scummbucket.audio_boundaries import midi_boundaries
from scummbucket.audio_capture_checklist import control_flow_capture
from scummbucket.asset_catalogue import build_catalogue
from scummbucket.asset_media import pack_media, validate_media
from scummbucket.audio_media import export_audio_manifest
from scummbucket.audio_runtime_audit import audit_capture, observed_boundaries
from scummbucket.audio_trace_probes import run_probes


class AudioBoundaryTests(unittest.TestCase):
    def test_runtime_stop_and_pcm_tail_are_separate(self):
        pcm = b"\x01\0\x02\0\x03\0\0\0\0\0"
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            manifest = dict(requested_sound=2, frames=5, engine_room=1, hardware="adlib",
                            rendition_tag="ADL ", wav="sample.wav", channels=1, sample_width_bytes=2,
                            sample_rate=1000, pcm_sha256=sha256(pcm).hexdigest())
            (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with wave.open(str(directory / "sample.wav"), "wb") as wav:
                wav.setparams((1, 2, 1000, 0, "NONE", "not compressed"))
                wav.writeframes(pcm)
            prefix = "MI2A start room=1 requested_sound=2!\nMI2A rendition sound=2 tag=41444c20!\n"
            log = directory / "console.log"
            log.write_text(prefix + "MI2A complete frames=5!", encoding="utf-8")
            self.assertFalse(audit_capture(directory)["natural_end_verified"])
            log.write_text(prefix + "MI2A stop frame=1 sound=2 reason=end_of_track!\n"
                           "MI2A complete frames=5!", encoding="utf-8")
            result = audit_capture(directory)
            self.assertTrue(result["natural_end_verified"])
            self.assertEqual(result["trailing_zero_pcm_frames"], 2)
            self.assertEqual(result["pcm_tail_from_stop"]["signal_span_frames_from_stop"], 2)

    def test_loop_traversal_requires_entry_and_later_backward_return(self):
        entry = "MI2A jump frame=10 sound=2 from_track=0 to_track=0 source_tick=4 destination_tick=20!"
        back = "MI2A jump frame=45 sound=2 from_track=0 to_track=0 source_tick=80 destination_tick=20!"
        self.assertEqual(observed_boundaries(entry, 2, 100)["loop_traversals"], [])
        self.assertEqual(observed_boundaries(back, 2, 100)["loop_traversals"], [])
        result = observed_boundaries(entry + "\n" + back, 2, 100)
        self.assertEqual(result["loop_traversals"][0]["elapsed_frames"], 35)
        self.assertFalse(result["natural_end_verified"])
        with self.assertRaisesRegex(ValueError, "out of range"):
            observed_boundaries(entry + "\n" + back, 2, 45)

    def test_synthetic_audio_package_links_wav_and_verified_stop(self):
        pcm = b"\x12\0\0\0"
        archive_sources = [{"sha256": "a" * 64}]
        rendition = {"tag": "ADL ", "sha256": "b" * 64}
        catalogue = build_catalogue(dict(schema="mi2-asset-coverage/1", sources=archive_sources, summary={},
            rooms=[], objects=[], costumes=[], fonts=[], scripts=[],
            sounds=[{"id": 2, "renditions": [rendition]}]))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            capture = root / "capture"
            capture.mkdir()
            manifest = dict(requested_sound=2, frames=2, engine_room=1, hardware="adlib",
                            rendition_tag="ADL ", wav="sample.wav", channels=1, sample_width_bytes=2,
                            sample_rate=1000, pcm_sha256=sha256(pcm).hexdigest(),
                            archive_sources=archive_sources, renderer_sha256="c" * 64)
            (capture / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with wave.open(str(capture / "sample.wav"), "wb") as wav:
                wav.setparams((1, 2, 1000, 0, "NONE", "not compressed"))
                wav.writeframes(pcm)
            (capture / "console.log").write_text(
                "MI2A start room=1 requested_sound=2!\nMI2A rendition sound=2 tag=41444c20!\n"
                "MI2A stop frame=1 sound=2 reason=end_of_track!\nMI2A complete frames=2!",
                encoding="utf-8")
            exports = root / "exports"
            self.assertEqual(export_audio_manifest(catalogue, [capture], exports)["manifest_status"], "written")
            self.assertEqual(export_audio_manifest(catalogue, [capture], exports)["manifest_status"], "reused")
            media = json.loads((exports / "media.json").read_bytes())
            package = root / "portable"
            self.assertEqual(pack_media(catalogue, media, exports, package)["status"], "success")
            packed = json.loads((package / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(packed, package), {"references": 2, "unique_files": 2})
            links = packed["assets"][0]["media"]
            evidence = json.loads((package / next(link["path"] for link in links
                                                  if link["path"].endswith(".json"))).read_bytes())
            self.assertTrue(evidence["natural_end_verified"])
            wav, = (link for link in links if link["path"].endswith(".wav"))
            self.assertEqual(evidence["audio"], {"role": wav["role"], "sha256": wav["sha256"]})

    def test_trace_probe_reports_budget_without_stop_and_reuses_verified_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            renderer = root / "renderer"
            renderer.write_bytes(b"test renderer")
            output = root / "output"
            evidence = {"hardware": "adlib", "sound": 2, "capture_frames": 144000,
                        "renderer_sha256": sha256(renderer.read_bytes()).hexdigest(),
                        "observed_stop": None, "natural_end_verified": False, "trailing_zero_pcm_frames": 0}

            def create_attempt(game, renderer, output, **kwargs):
                output.mkdir()

            with (patch("scummbucket.audio_trace_probes.audit_boundaries", return_value={"sources": []}),
                  patch("scummbucket.audio_trace_probes.verified_capture", return_value=(evidence, None, None)),
                  patch("scummbucket.audio_trace_probes.render", side_effect=create_attempt) as render):
                queue = [{"hardware": "adlib", "sound": 2, "seconds": 3}]
                first = run_probes(root, renderer, output, queue)
                self.assertEqual(first["counts"], {"budget_without_stop": 1})
                self.assertEqual(run_probes(root, renderer, output, queue), first)
                render.assert_called_once()
                self.assertTrue(render.call_args.kwargs["trace_only"])

    def test_control_flow_plan_keeps_default_and_context_checks_separate(self):
        events = [{"type": "jump_hook", "hook_id": 0}]
        self.assertFalse(control_flow_capture({"control_events": events})["context_capture_needed"])
        events.extend([{"type": "jump_hook", "hook_id": 3},
                       {"type": "marker", "marker_ids": [0, 2]},
                       {"type": "unknown"}])
        plan = control_flow_capture({"control_events": events})
        self.assertTrue(plan["standalone_default_probe"])
        self.assertTrue(plan["context_capture_needed"])
        self.assertEqual(plan["conditional_jump_hooks"], [3])
        self.assertEqual(plan["marker_ids"], [0, 2])
        self.assertEqual(plan["unknown_events"], 1)

    def test_endpoints_are_candidates_and_jumps_take_precedence(self):
        end = {"type": "end_of_track", "track": 0, "tick": 480, "linear_microseconds": 500000}
        result = midi_boundaries({"format": 2}, [end])
        self.assertEqual(result["boundary_status"], "linear_end_candidate")
        self.assertFalse(result["runtime_end_verified"])
        second = dict(end, track=1)
        self.assertEqual(midi_boundaries({"format": 2}, [end, second])["boundary_status"],
                         "independent_track_endpoints")
        jump = {"type": "sysex", "track": 0, "tick": 10, "offset": 128,
                "imuse": {"type": "jump_hook", "hook_id": 0, "destination_track": 1}}
        result = midi_boundaries({"format": 2}, [jump, end, second])
        self.assertEqual(result["boundary_status"], "authored_control_flow")
        self.assertEqual(result["control_events"][0]["source_offset"], 128)
