"""Versioning and Windows release packaging (docs/RELEASING.md). Synthetic: no game files."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import tempfile
import unittest

import scummbucket
from scummbucket.cli import main as cli_main
from scummbucket.self_check import run_checks

ROOT = Path(__file__).resolve().parents[1]
PACKAGING = ROOT / "packaging" / "windows"


def load(name):
    spec = importlib.util.spec_from_file_location(f"release_{name}", PACKAGING / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


notes = load("release_notes")
package = load("package_release")


class VersionSourceTests(unittest.TestCase):
    def test_one_version_source(self):
        self.assertEqual(notes.read_version(ROOT), scummbucket.__version__)
        self.assertRegex(scummbucket.__version__, notes.VERSION)
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('dynamic = ["version"]', pyproject)
        self.assertIn('version = {attr = "scummbucket.__version__"}', pyproject)
        self.assertNotRegex(pyproject, r'(?m)^version\s*=\s*"')

    def test_changelog_has_current_version(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(notes.problems(scummbucket.__version__, changelog), [])

    def test_cli_prints_version(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as stop:
            cli_main(["--version"])
        self.assertEqual(stop.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), f"ScummBucket {scummbucket.__version__}")

    def test_workbench_title_uses_version(self):
        source = (ROOT / "scummbucket" / "workbench.py").read_text(encoding="utf-8")
        self.assertIn('root.title(f"ScummBucket {__version__}")', source)


class ReleaseNotesTests(unittest.TestCase):
    CHANGELOG = "# Changelog\n\n## [Unreleased]\n\n## [1.2.0] - 2027-01-05\n\n- New thing\n\n## [1.1.0] - 2026-12-01\n\n- Old\n"

    def test_section_body_stops_at_next_heading(self):
        self.assertEqual(notes.changelog_section(self.CHANGELOG, "1.2.0"), ("2027-01-05", "- New thing"))
        self.assertIsNone(notes.changelog_section(self.CHANGELOG, "1.3.0"))

    def test_tag_and_release_date_checks(self):
        self.assertEqual(notes.problems("1.2.0", self.CHANGELOG, tag="v1.2.0", released=True), [])
        self.assertTrue(any("does not match" in p for p in notes.problems("1.2.0", self.CHANGELOG, tag="v1.2.1")))
        undated = "## [2.0.0] - not yet released\n\n- x\n"
        self.assertEqual(notes.problems("2.0.0", undated), [])
        self.assertTrue(any("no release date" in p for p in notes.problems("2.0.0", undated, released=True)))
        self.assertTrue(any("not X.Y.Z" in p for p in notes.problems("2.0", "## [2.0]\n")))

    def test_prerelease(self):
        self.assertTrue(notes.is_prerelease("0.2.0rc1"))
        self.assertTrue(notes.is_prerelease("0.2.0b2"))
        self.assertFalse(notes.is_prerelease("0.2.0"))


class PackageTests(unittest.TestCase):
    def folder(self, root, files):
        for name, data in files.items():
            path = Path(root) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return Path(root)

    def test_guard_refuses_game_data_and_media(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = self.folder(temp, {
                "ScummBucket.exe": b"MZ", "_internal/scummbucket/cli.py": b"",
                "_internal/_tk_data/images/logo.gif": b"GIF89a",  # Tk's own image: allowed
                "_internal/MONKEY2.000": b"x", "exports/room.png": b"x", "_internal/PIL/x.wav": b"x",
            })
            self.assertEqual(package.guard_no_game_data(folder),
                             ["_internal/MONKEY2.000", "_internal/PIL/x.wav", "exports/room.png"])

    def test_clean_folder_passes_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = self.folder(temp, {"ScummBucket.exe": b"MZ", "_internal/scummbucket/curated_semantics.json": b"{}"})
            self.assertEqual(package.guard_no_game_data(folder), [])

    def test_checksum_file(self):
        with tempfile.TemporaryDirectory() as temp:
            setup = Path(temp) / "ScummBucket-9.9.9-setup.exe"
            setup.write_bytes(b"MZ setup")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(package.main(["checksum", str(setup)]), 0)
            expected = hashlib.sha256(b"MZ setup").hexdigest()
            self.assertEqual((Path(temp) / "ScummBucket-9.9.9-setup.exe.sha256").read_text(),
                             f"{expected} *ScummBucket-9.9.9-setup.exe\n")

    def test_prepare_writes_build_info(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = self.folder(Path(temp) / "frozen", {"ScummBucket.exe": b"MZ"})
            note = Path(temp) / "CHANGELOG.md"
            note.write_text("notes")
            args = ["prepare", "--folder", str(folder), "--version", "9.9.9", "--commit", "abc",
                    "--commit-time", "1800000000", "--skip-smoke", "--notes", str(note)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(package.main(args), 0)
            info = json.loads((folder / "BUILD-INFO.json").read_text())
            self.assertEqual((info["version"], info["source_commit"], info["contains_game_data"]), ("9.9.9", "abc", False))
            self.assertEqual(info["source_commit_time_utc"], "2027-01-15T08:00:00Z")
            self.assertEqual({row["path"] for row in info["files"]}, {"ScummBucket.exe", "CHANGELOG.md"})

    def test_main_stops_on_game_data(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = self.folder(Path(temp) / "frozen", {"ScummBucket.exe": b"MZ", "monkey.000": b"x"})
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(package.main(["prepare", "--folder", str(folder), "--version", "9.9.9", "--commit",
                                               "abc", "--commit-time", "0", "--skip-smoke"]), 2)
            self.assertIn("GAME_DATA_IN_RELEASE: monkey.000", err.getvalue())
            self.assertFalse((folder / "BUILD-INFO.json").exists())


class SelfCheckTests(unittest.TestCase):
    def test_source_checkout_has_data_and_sources(self):
        rows = {row["check"]: row for row in run_checks()}
        self.assertTrue(rows["bundled data"]["ok"], rows["bundled data"])
        self.assertTrue(rows["source digest"]["ok"], rows["source digest"])
        self.assertIn("modules", rows)

    def test_spec_bundles_sources_and_data(self):
        spec = (PACKAGING / "scummbucket.spec").read_text(encoding="utf-8")
        self.assertIn('collect_data_files("scummbucket", include_py_files=True)', spec)
        self.assertIn('collect_submodules("scummbucket")', spec)

    def test_installer_keeps_its_identity_and_user_data(self):
        script = (PACKAGING / "scummbucket.iss").read_text(encoding="utf-8")
        tester = (PACKAGING / "test_installer.ps1").read_text(encoding="utf-8")
        # Changing the AppId would make upgrades install beside the old version.
        self.assertIn("AppId={{2C9E5525-A625-4256-B4B3-705A2B9E586A}", script)
        self.assertIn("2C9E5525-A625-4256-B4B3-705A2B9E586A}_is1", tester)
        self.assertIn("PrivilegesRequired=lowest", script)
        self.assertIn("OutputBaseFilename=ScummBucket-{#AppVersion}-setup", script)
        self.assertNotIn("[UninstallDelete]", script)  # settings in %LOCALAPPDATA%\ScummBucket stay

    def test_build_requirements_are_pinned_with_hashes(self):
        text = (PACKAGING / "requirements-build.txt").read_text(encoding="utf-8")
        pins = re.findall(r"(?m)^([A-Za-z0-9_.-]+)==(\S+) \\$", text)
        self.assertIn("pyinstaller", {name for name, _ in pins})
        for block in re.split(r"(?m)^(?=[A-Za-z0-9_.-]+==)", text)[1:]:
            self.assertIn("--hash=sha256:", block, block.splitlines()[0])


if __name__ == "__main__":
    unittest.main()
