import json
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from scummbucket.workbench_import import IMPORT_SCHEMA, build_import, import_receipt, source_path


class GameImportTests(unittest.TestCase):
    def test_selecting_a_dos_member_uses_its_companion_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            member = root / "DISK01.LEC"
            member.touch()
            self.assertEqual(source_path(member), root)
            member = root / "monkey2.001"
            member.touch()
            self.assertEqual(source_path(member), root)
            zip_path = root / "game.zip"
            zip_path.touch()
            self.assertEqual(source_path(zip_path), zip_path)

    def test_unsupported_input_does_not_create_local_media(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "unrecognized"
            source.mkdir()
            cache = root / "cache"
            with self.assertRaisesRegex(ValueError, "matching MONKEY2"):
                build_import(source, cache)
            self.assertFalse(cache.exists())

    def test_import_receipt_cannot_relabel_changed_catalogue(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalogue.json"
            payload = b"{}"
            path.write_bytes(payload)
            receipt = {"schema": IMPORT_SCHEMA, "catalogue_sha256": sha256(payload).hexdigest()}
            path.with_name("game-import.json").write_text(json.dumps(receipt), encoding="utf-8")
            self.assertEqual(import_receipt(path), receipt)
            path.write_bytes(b'{"assets":[]}')
            with self.assertRaisesRegex(ValueError, "differs"):
                import_receipt(path)
