import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import wave

from PIL import Image

from scummbucket.asset_library import AssetId, AssetLibrary
from scummbucket.compiled_scene import Scene
from scummbucket.mi2_audio_render import audition_wav
from scummbucket.workbench_playback import filter_room, hidden_room_tracks, room_component_rows
from scummbucket.workbench_assets import matches, media_options
from scummbucket.workbench_studio import HARDWARE_NAMES, font_text_codes, load_auditions, render_auditions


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

    def test_named_music_search_checks_native_hardware_without_packaged_wav(self):
        library = AssetLibrary()
        asset = AssetId("monkey2", "dos-vga", "sound:154")
        record = {"key": asset.key, "kind": "sound", "semantics": library.semantics(asset),
                  "metadata": {"id": 154, "renditions": [{"tag": "ADL "}]}}
        self.assertTrue(matches(record, {}, "Music", "main theme adlib"))
        self.assertFalse(matches(record, {}, "Music", "main theme roland"))
        self.assertFalse(matches(record, {}, "Music", "main theme", exported=True))
        record["media"] = [{"role": "audio_adlib", "path": "theme.wav"}]
        self.assertEqual(media_options(record), [("AdLib", "audio_adlib", ".wav")])
        self.assertTrue(matches(record, {}, "Music", "audio_adlib"))

    def test_related_music_keeps_source_edition_and_evidence_status(self):
        library = AssetLibrary()
        mi1_theme = library.semantics(AssetId("monkey", "dos-vga-floppy", "sound:110"))
        mi2_laundry = library.semantics(AssetId("monkey2", "dos-vga", "sound:110"))
        self.assertEqual((mi1_theme["classification"], mi1_theme["verification"]), ("music", "verified"))
        self.assertEqual((mi2_laundry["display_name"], mi2_laundry["verification"]), ("Laundromat", "suggested"))
        self.assertIn("woodtick", mi2_laundry["tags"])

    def test_bundled_costume_candidates_preserve_verified_identity(self):
        library = AssetLibrary()
        verified = library.semantics(AssetId("monkey", "dos-vga-floppy", "costume:1"))
        self.assertEqual(verified["verification"], "verified")
        candidate = library.semantics(AssetId("monkey", "dos-vga-floppy", "costume:35"))
        self.assertEqual(candidate["verification"], "suggested")
        self.assertEqual(candidate["character_group"]["id"], "guybrush")

    def test_custom_text_uses_the_explicit_unicode_mapping(self):
        font = {"glyphs": [{"code": 83}, {"code": 99}]}
        self.assertEqual(font_text_codes(font, "ScS", {"83": "S", "99": "c"}), [83, 99, 83])
        with self.assertRaisesRegex(ValueError, r"U\+0053"):
            font_text_codes(font, "S", None)

    def test_zip_render_stages_exact_members_and_keeps_original_provenance(self):
        asset = AssetId("monkey2", "dos-vga", "sound:154")
        record = {"metadata": {"id": 154}}
        with TemporaryDirectory() as directory:
            source = Path(directory) / "source.zip"
            output = Path(directory) / "export"
            provenance = [{"label": "source.zip!MONKEY2.000"}]

            def capture(game, renderer, target, **options):
                self.assertEqual((game / "MONKEY2.000").read_bytes(), b"index")
                self.assertEqual((game / "MONKEY2.001").read_bytes(), b"data")
                self.assertEqual(options["sound"], 154)
                target.mkdir()
                (target / "hardware.json").write_text("{}")

            with (patch("scummbucket.workbench_studio.matching_archive",
                        return_value=Mock(sources=provenance)) as matching,
                  patch("scummbucket.workbench_studio._read_pair", return_value=(b"index", b"data", "", "")),
                  patch("scummbucket.workbench_studio.render_hardware", side_effect=capture),
                  patch("scummbucket.workbench_studio.load_auditions", return_value=[]) as load):
                self.assertEqual(render_auditions(source, asset, None, record, "renderer", output, 2), [])
                self.assertEqual(matching.call_count, 2)
                load.assert_called_once_with(output / "hardware.json", record)
            self.assertEqual(json.loads((output / "hardware.json").read_bytes())["original_archive_sources"],
                             provenance)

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
            # load_auditions resolves the path; on a Windows runner the temp folder can be a short
            # 8.3 name (RUNNER~1) that resolve() expands, so compare resolved paths.
            self.assertEqual(rows[-1][2], wav_path.resolve())
            record["metadata"]["renditions"][0]["sha256"] = "b" * 64
            with self.assertRaisesRegex(ValueError, "source fingerprint"):
                load_auditions(path, record)
            record["metadata"]["renditions"][0]["sha256"] = checksum
            with wav_path.open("ab") as output:
                output.write(b"tamper")
            with self.assertRaisesRegex(ValueError, "WAV differs"):
                load_auditions(path, record)
