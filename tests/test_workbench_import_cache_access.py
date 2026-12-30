import os
from pathlib import Path
import shutil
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
        # Whether a plain mkdir gets inherited "(I)" entries or explicit copies of the parent's
        # depends on the machine (GitHub's runner gives explicit copies), so the staging folder
        # is compared with a plain mkdir beside it rather than with a fixed expectation.
        def acl(folder):
            lines = subprocess.run(["icacls", str(folder)], capture_output=True, text=True,
                                   check=True).stdout.splitlines()
            return sorted(line.replace(str(folder), "").strip() for line in lines
                          if ":" in line and not line.startswith("Successfully"))

        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "cache"
            cache.mkdir()
            control = cache / "plain-mkdir"
            control.mkdir()
            with staging_directory(cache, ".import-") as folder:
                entries = acl(folder)
            self.assertTrue(entries)
            self.assertEqual(entries, acl(control))
            if sys.version_info >= (3, 13):
                # Python 3.13+ gives mkdtemp folders an owner-only ACL; staging must not.
                owner_only = Path(tempfile.mkdtemp(dir=cache))
                try:
                    self.assertNotEqual(entries, acl(owner_only))
                finally:
                    shutil.rmtree(owner_only, ignore_errors=True)


class RestoreLockedLibraryTests(unittest.TestCase):
    def test_saved_import_this_account_cannot_open_is_forgotten_not_failed(self):
        from scummbucket import workbench

        class Status:
            value = ""

            def set(self, value):
                self.value = value

        class Preferences:
            def __init__(self, data):
                self.data = data

            def save(self, data):
                self.data = data

        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "game-libraries"
            locked = cache / "abc" / "catalogue.json"
            row = {"path": str(locked), "edition": "dos-vga", "origin": "game-files"}
            fake = mock.Mock()
            fake.import_cache = cache
            fake.paths, fake.editions, errors = {}, {}, []
            fake.game.get.return_value = ""
            fake.status = Status()
            fake.preferences = Preferences({"libraries": {"a": row}})
            fake.report_error = lambda operation, error: errors.append((operation, error))
            fake.submit = lambda label, prepare, complete, failed=None: complete(prepare())

            def denied(path):
                raise PermissionError(13, "Permission denied", str(Path(path).with_name("game-import.json")))

            with mock.patch.object(workbench, "import_receipt", denied):
                workbench.Workbench.restore_libraries(fake, (row,), str(locked))
            self.assertEqual(errors, [])
            self.assertEqual(fake.preferences.data["libraries"], {})
            self.assertIn("Skipped 1 saved game import", fake.status.value)
            fake.mount.assert_not_called()


    def test_an_import_during_the_start_check_does_not_leave_an_error(self):
        """The import replaced the saved library while the check was still on its way to it."""
        from scummbucket import workbench

        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "game-libraries"
            old, new = (cache / name / "catalogue.json" for name in ("old", "new"))
            row = {"path": str(old), "edition": "1.9", "origin": "game-files"}
            fake = mock.Mock()
            fake.import_cache, fake.paths, fake.editions = cache, {}, {}
            fake.game.get.return_value = "Doom II"
            fake.preferences.data = {"libraries": {"a": row}}

            def submit(label, prepare, complete, failed=None):
                result = prepare()
                fake.preferences.data = {"libraries": {"b": dict(row, path=str(new))}}
                fake.paths["Doom II"], fake.editions["Doom II"] = new, ("doom2", "1.9")
                complete(result)

            fake.submit = submit
            workbench.Workbench.restore_libraries(fake, (row,), str(old))
            fake.report_error.assert_not_called()
            fake.mount.assert_not_called()
            fake.change_library.assert_not_called()


if __name__ == "__main__":
    unittest.main()
