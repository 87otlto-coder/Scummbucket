from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
import wave

from scummbucket.audio_boundaries import midi_boundaries
from scummbucket.audio_runtime_audit import audit_capture, observed_boundaries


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
