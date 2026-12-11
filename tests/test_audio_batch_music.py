import unittest

from scummbucket.audio_batch import music_seconds, parse_sounds


class AudioBatchMusicTests(unittest.TestCase):
    def test_sound_ranges(self):
        self.assertEqual(parse_sounds("5,100-102"), {5, 100, 101, 102})
        for bad in ("", "0", "300", "9-3", "a", "1-"):
            with self.assertRaises(ValueError):
                parse_sounds(bad)

    def test_music_seconds_use_the_longest_rendition_plus_tail(self):
        labels = {"sounds": {
            "102": {"midi": [{"duration_seconds": 74.1}, {"duration_seconds": 72.7}]},
            "112": {"midi": [{"duration_seconds": 30.5}, {"duration_seconds": 60.6}]},
            "9": {"midi": []}, "700": {"midi": [{"duration_seconds": 9999}]}}}
        self.assertEqual(music_seconds(labels), {102: 78, 112: 64, 700: 600})


if __name__ == "__main__":
    unittest.main()
