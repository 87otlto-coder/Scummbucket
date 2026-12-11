from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scummbucket.asset_catalogue import SCHEMA
from scummbucket.asset_library import AssetId, AssetLibrary

SOURCES = [{"label": "monkey/000.LFL", "size": 100, "sha256": "a" * 64, "xor_key": "0x00"}]
WAV = b"RIFF....WAVE-test-audio"


def library(root, sources=SOURCES):
    catalogue = root / "library" / "catalogue.json"
    catalogue.parent.mkdir(exist_ok=True)
    catalogue.write_text(json.dumps({
        "schema": SCHEMA, "game": "monkey", "edition": "dos-vga-floppy", "sources": sources,
        "assets": [{"kind": "sound", "key": "sound:118", "references": [], "metadata": {"id": 118}},
                   {"kind": "room", "key": "room:7", "references": [], "metadata": {"id": 7}}],
    }), encoding="utf-8")
    found = AssetLibrary()
    found.register(catalogue, edition="dos-vga-floppy")
    return found, catalogue


def delivery(root, *, sources=SOURCES, key="sound:118", digest=None, role="audio_adlib_0123456789abcdef"):
    folder = root / "delivery"
    (folder / "links").mkdir(parents=True, exist_ok=True)
    (folder / "links" / "118.wav").write_bytes(WAV)
    (folder / "media.json").write_text(json.dumps({
        "schema": "scummbucket-media-input/1", "sources": sources,
        "media": [{"key": key, "role": role, "sha256": digest or sha256(WAV).hexdigest(),
                   "path": "links/118.wav"}]}), encoding="utf-8")
    return folder


class AttachAudioTests(unittest.TestCase):
    def test_attached_audio_is_listed_playable_and_leaves_the_catalogue_alone(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            found, catalogue = library(root)
            before = catalogue.read_bytes()
            digest = found.catalogue_digest("monkey", "dos-vga-floppy")
            identity, count, present = found.attach_audio(delivery(root))
            self.assertEqual(present, 0)
            self.assertEqual((identity, count), (("monkey", "dos-vga-floppy"), 1))
            asset = AssetId("monkey", "dos-vga-floppy", "sound:118")
            [(_, record)] = found.query("monkey", "dos-vga-floppy", key="sound:118")
            self.assertEqual([ref["role"] for ref in record["media"]], ["audio_adlib_0123456789abcdef"])
            self.assertEqual(found.media_path(asset, "audio_adlib_0123456789abcdef").read_bytes(), WAV)
            self.assertEqual(found.capabilities(asset)["audio_roles"], ["audio_adlib_0123456789abcdef"])
            self.assertEqual(found.audio_attached("monkey", "dos-vga-floppy"), 1)
            self.assertEqual(found.attach_audio(delivery(root))[1:], (1, 0))  # re-attaching replaces
            self.assertEqual(catalogue.read_bytes(), before)
            self.assertEqual(found.catalogue_digest("monkey", "dos-vga-floppy"), digest)
            copy = root / "export.wav"
            self.assertEqual(found.export_media(asset, "audio_adlib_0123456789abcdef", copy), "written")

    def test_rejects_other_games_bad_hashes_unknown_sounds_and_changed_files(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            found, _ = library(root)
            other = [dict(SOURCES[0], sha256="b" * 64)]
            with self.assertRaisesRegex(ValueError, "different original game files"):
                found.attach_audio(delivery(root, sources=other))
            with self.assertRaisesRegex(ValueError, "differs from its recorded hash"):
                found.attach_audio(delivery(root, digest="c" * 64))
            with self.assertRaisesRegex(ValueError, "unknown sound"):
                found.attach_audio(delivery(root, key="sound:5"))
            with self.assertRaisesRegex(ValueError, "unknown sound"):
                found.attach_audio(delivery(root, key="room:7"))
            self.assertEqual(found.audio_attached("monkey", "dos-vga-floppy"), 0)
            folder = delivery(root)
            found.attach_audio(folder)
            (folder / "links" / "118.wav").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Media hash differs"):
                found.media_path(AssetId("monkey", "dos-vga-floppy", "sound:118"),
                                 "audio_adlib_0123456789abcdef")


if __name__ == "__main__":
    unittest.main()


class AudioLabelTests(unittest.TestCase):
    def test_capture_token_only_shows_when_one_hardware_has_several_renders(self):
        from scummbucket.workbench_assets import media_options

        record = {"kind": "sound", "media": [
            {"role": "audio_adlib_9ea22af226ad8117", "path": "a.wav"},
            {"role": "audio_mt32_1111", "path": "b.wav"}]}
        self.assertEqual([row[0] for row in media_options(record)], ["AdLib", "Roland MT-32"])
        record["media"].append({"role": "audio_adlib_2222", "path": "c.wav"})
        self.assertEqual(sorted(row[0] for row in media_options(record)),
                         ["AdLib · 2222", "AdLib · 9ea22af226ad8117", "Roland MT-32"])
