import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from scummbucket import workbench_import
from scummbucket.workbench_import import LIBRARY_SLOTS, library_folder, staging_directory


class ImportCacheAccessTests(unittest.TestCase):
    def test_unreadable_earlier_import_is_skipped_and_left_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            locked = cache / "abc"
            locked.mkdir()
            (locked / "game-import.json").write_text("{}", encoding="utf-8")
            real_listdir = os.listdir

            def listdir(path):
                if Path(path) == locked:
                    raise PermissionError(13, "Access is denied", str(path))
                return real_listdir(path)

            with mock.patch.object(workbench_import.os, "listdir", listdir):
                target, skipped = library_folder(cache, "abc")
            self.assertEqual(target, cache / "abc-1")
            self.assertEqual(skipped, [str(locked)])
            self.assertTrue((locked / "game-import.json").is_file())

    def test_readable_earlier_import_is_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "abc").mkdir()
            self.assertEqual(library_folder(cache, "abc"), (cache / "abc", []))
            self.assertEqual(library_folder(cache, "new"), (cache / "new", []))

    def test_every_slot_locked_reports_the_folders(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            for index in range(LIBRARY_SLOTS):
                (cache / ("abc" if index == 0 else f"abc-{index}")).mkdir()

            def listdir(path):
                raise PermissionError(13, "Access is denied", str(path))

            with mock.patch.object(workbench_import.os, "listdir", listdir):
                with self.assertRaisesRegex(PermissionError, "another Windows account"):
                    library_folder(cache, "abc")

    def test_staging_folder_is_removed_after_use(self):
        with tempfile.TemporaryDirectory() as directory:
            with staging_directory(directory, ".import-") as folder:
                (folder / "x").write_text("x", encoding="utf-8")
                self.assertTrue(folder.name.startswith(".import-"))
            self.assertFalse(folder.exists())

    @unittest.skipUnless(sys.platform == "win32", "Windows ACL inheritance")
    def test_staging_folder_inherits_the_cache_permissions(self):
        # tempfile.mkdtemp folders carry an explicit owner-only ACL on Python 3.13+.
        # The staging folder must carry only inherited entries so a renamed library
        # gets the same access as the rest of the cache.
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "cache"
            cache.mkdir()
            with staging_directory(cache, ".import-") as folder:
                lines = subprocess.run(["icacls", str(folder)], capture_output=True, text=True,
                                       check=True).stdout.splitlines()
            entries = [line.replace(str(folder), "").strip() for line in lines
                       if ":" in line and not line.startswith("Successfully")]
            self.assertTrue(entries)
            self.assertTrue(all("(I)" in entry for entry in entries), entries)


if __name__ == "__main__":
    unittest.main()
