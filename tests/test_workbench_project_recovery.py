from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from scummbucket.workbench_assets import coverage_summary
from scummbucket.workbench_project import resolve_project_package
from scummbucket.workbench_sources import resolve_project_source


class ProjectRecoveryTest(unittest.TestCase):
    def test_exact_sibling_package_can_recover_an_outdated_path(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            old = root / "old" / "woodtick.zip"
            sibling = root / "woodtick.zip"
            project = root / "woodtick.scummscene"
            payload = b"saved background bytes"
            background = {"package": str(old), "sha256": sha256(payload).hexdigest()}
            with self.assertRaisesRegex(FileNotFoundError, "Place the original woodtick.zip beside"):
                resolve_project_package(project, background)
            sibling.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed fingerprint"):
                resolve_project_package(project, background)
            old.parent.mkdir()
            old.write_bytes(b"changed original path")
            sibling.write_bytes(payload)
            self.assertEqual(resolve_project_package(project, background), sibling.resolve())
            self.assertEqual(background["package"], str(old))

    def test_project_source_errors_distinguish_wrong_edition_and_changed_catalogue(self):
        identity = "monkey2", "dos-vga"
        reference = {"sha256": "a" * 64, "path": "saved.json", "game": identity[0], "edition": identity[1]}
        library = Mock()
        library.catalogue_digest.return_value = "b" * 64
        with self.assertRaisesRegex(ValueError, "Wrong project edition.*Register the matching catalogue"):
            resolve_project_source(reference, identity, [(Path("wrong.json"), library, ("monkey2", "other"))])
        with self.assertRaisesRegex(ValueError, "fingerprint differs.*Register the matching catalogue"):
            resolve_project_source(reference, identity, [(Path("other.json"), library, identity)])
        with self.assertRaisesRegex(ValueError, "Project library is missing"):
            resolve_project_source(reference, identity, [])
        with self.assertRaisesRegex(ValueError, "identity disagrees"):
            resolve_project_source(dict(reference, edition="other"), identity, [])

    def test_stale_registration_does_not_block_the_matching_relocated_copy(self):
        identity = "monkey2", "dos-vga"
        reference = {"sha256": "a" * 64, "path": "old.json"}
        library = Mock()
        library.catalogue_digest.return_value = reference["sha256"]
        registered = [(Path("old.json"), library, identity), (Path("moved.json"), library, identity)]
        binding = Mock()
        with patch("scummbucket.workbench_sources.SourceLibrary",
                   side_effect=[FileNotFoundError("old.json"), binding]):
            self.assertIs(resolve_project_source(reference, identity, registered), binding)


class CoverageTests(unittest.TestCase):
    def test_packaged_media_and_native_status_are_counted_separately(self):
        rows = [
            {"kind": "object", "metadata": {"status": "empty"}},
            {"kind": "object", "metadata": {"status": "decoded"}, "media": [{}, {}]},
            {"kind": "sound", "metadata": {"structural_status": "unresolved"}},
            {"kind": "font", "metadata": {}},
        ]
        summary = coverage_summary(rows)
        self.assertEqual(summary["object"], {"records": 2, "with_media": 1, "media_references": 2,
                                             "statuses": {"empty": 1, "decoded": 1}})
        self.assertEqual(summary["sound"]["statuses"], {"unresolved": 1})
        self.assertEqual(summary["font"]["statuses"], {"unreported": 1})
