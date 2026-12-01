import unittest

from scummbucket.audio_boundaries import midi_boundaries


class AudioBoundaryTests(unittest.TestCase):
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
