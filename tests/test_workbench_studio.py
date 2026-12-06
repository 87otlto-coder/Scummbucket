import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from PIL import Image

from scummbucket.compiled_scene import Scene
from scummbucket.mi2_audio_render import audition_wav
from scummbucket.workbench_playback import filter_room, hidden_room_tracks, room_component_rows
from scummbucket.workbench_studio import HARDWARE_NAMES, load_auditions


class StudioIntegrationTest(unittest.TestCase):
    def test_independent_tracks_keep_labels_and_preview_filter(self):
        scene = Scene(Image.new("RGBA", (8, 8)), (0, 0), (8, 8), 100,
                      (("component", (), ()), ("performer", (), ())),
                      track_provenance={"component": ({"object_id": 41, "state_tag": "IM01"},),
                                        "performer": ({"costume_id": 76},)})
        self.assertEqual(dict(room_component_rows(scene)),
                         {"component": "component · Object 41 · IM01",
                          "performer": "performer · Costume 76"})
        components = {"Background", "Cast", "Animated objects", "Hide room/component"}
        semantic = lambda _: None
        self.assertEqual(hidden_room_tracks(scene, components, semantic), {"component"})
        self.assertEqual([row[0] for row in filter_room(scene, components, semantic).entities], ["performer"])
        self.assertEqual(len(scene.entities), 2)

    def test_audition_requires_matching_resource_and_playable_file_hashes(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            wav_path = base / "audition.wav"
            with wave.open(str(wav_path), "wb") as audio:
                audio.setparams((1, 1, 8000, 0, "NONE", "not compressed"))
                audio.writeframes(b"\x80\x81")
            variants = {hardware: {"tag": tag, "status": "absent_from_resource"}
                        for hardware, (_, tag) in HARDWARE_NAMES.items()}
            checksum = "a" * 64
            variants["soundblaster"].update(status="decoded_native_audio", wav=wav_path.name,
                                           audition=audition_wav(wav_path), native_rendition_sha256=checksum)
            manifest = {"schema": "scummbucket-hardware-audition/1", "sound": 11, "variants": variants}
            record = {"metadata": {"id": 11, "renditions": [{"tag": "SBL ", "sha256": checksum}]}}
            path = base / "hardware.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            rows = load_auditions(path, record)
            self.assertEqual(rows[-1][2], wav_path)
            record["metadata"]["renditions"][0]["sha256"] = "b" * 64
            with self.assertRaisesRegex(ValueError, "source fingerprint"):
                load_auditions(path, record)
            record["metadata"]["renditions"][0]["sha256"] = checksum
            with wav_path.open("ab") as output:
                output.write(b"tamper")
            with self.assertRaisesRegex(ValueError, "WAV differs"):
                load_auditions(path, record)
