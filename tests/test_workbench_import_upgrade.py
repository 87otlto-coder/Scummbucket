from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scummbucket.workbench_import import IMPORT_SCHEMA, OutdatedImport, import_receipt


class ImportUpgradeTests(unittest.TestCase):
    def write(self, folder, schema, **extra):
        catalogue = Path(folder) / "catalogue.json"
        catalogue.write_text("{}", encoding="utf-8")
        receipt = {"schema": schema, "catalogue_sha256": sha256(b"{}").hexdigest(), **extra}
        (Path(folder) / "game-import.json").write_text(json.dumps(receipt), encoding="utf-8")
        return catalogue

    def test_current_receipt_is_accepted(self):
        with TemporaryDirectory() as folder:
            self.assertEqual(import_receipt(self.write(folder, IMPORT_SCHEMA))["schema"], IMPORT_SCHEMA)

    def test_earlier_receipt_asks_for_a_rebuild_from_its_source(self):
        with TemporaryDirectory() as folder:
            catalogue = self.write(folder, "scummbucket-game-import/1", source="F:/GAMES/MI2")
            with self.assertRaises(OutdatedImport) as raised:
                import_receipt(catalogue)
            self.assertEqual(raised.exception.source, "F:/GAMES/MI2")

    def test_foreign_receipt_is_still_rejected(self):
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "Expected a Workbench") as raised:
                import_receipt(self.write(folder, "something-else/1", source="x"))
            self.assertNotIsInstance(raised.exception, OutdatedImport)


if __name__ == "__main__":
    unittest.main()


class ProgressStepTests(unittest.TestCase):
    def test_steps_are_strings_that_carry_a_bounded_fraction(self):
        from scummbucket.workbench_import import Step

        step = Step("Decoding costume animations… 3 of 10 costumes", 0.12)
        self.assertEqual(step, "Decoding costume animations… 3 of 10 costumes")
        self.assertIsInstance(step, str)
        self.assertEqual(step.fraction, 0.12)
        self.assertEqual(Step("done", 1.4).fraction, 1.0)
        self.assertEqual(Step("start", -1).fraction, 0.0)
