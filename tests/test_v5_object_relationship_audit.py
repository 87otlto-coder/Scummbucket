"""Regression checks for C6 structural and pixel evidence."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from scummbucket.inspector import inspect_archive
from scummbucket.object_relationship_audit import audit_v5, v5_incomplete
from test_inspector import index, make_zip
from test_object_images import synthetic_resource


class V5RelationshipAuditTest(unittest.TestCase):
    def audit(self, data):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "synthetic.zip"
            make_zip(archive, a=index(), b=data)
            report, decoded = inspect_archive(archive)
            self.assertIsNotNone(decoded, report["diagnostics"])
            return audit_v5(report, decoded)

    def test_transparent_indices_and_depth_planes_are_independent(self):
        result = self.audit(synthetic_resource())
        obj, = result["objects"]
        first, second = obj["states"]
        self.assertTrue(obj["alternate_stored_states"])
        self.assertEqual(obj["original_animation"], "unverified")
        self.assertEqual(obj["code"][0]["header"]["position"], [0, 0])
        self.assertEqual(first["indexed_sha256"], sha256(bytes([5]) * 64).hexdigest())
        self.assertEqual(first["alpha_sha256"], sha256(bytes(64)).hexdigest())
        self.assertEqual(first["palette_indices"], [])
        self.assertEqual(second["palette_indices"], [1])
        self.assertEqual([mask["set_pixels"] for mask in first["masks"]], [16, 16, 16])

    def test_unsupported_state_retains_source_and_other_states(self):
        result = self.audit(synthetic_resource(bad_code=251))
        self.assertTrue(v5_incomplete(result["summary"]))
        obj, = result["objects"]
        first, second = obj["states"]
        self.assertEqual(obj["bitmap_status"], "partial")
        self.assertEqual(first["status"], "unsupported")
        self.assertEqual(first["diagnostic"], "STRIP_CODEC_UNSUPPORTED")
        self.assertEqual(len(first["sha256"]), 64)
        self.assertEqual(second["status"], "decoded")

    def test_missing_image_header_preserves_every_stored_state(self):
        data = synthetic_resource().replace(b"IMHD", b"TEST", 1)
        result = self.audit(data)
        self.assertEqual(result["objects"][0]["status"], "unpaired")
        missing, = result["unresolved_chunks"]
        self.assertEqual(missing["status"], "unresolved")
        self.assertEqual([(s["tag"], s["status"]) for s in missing["states"]],
                         [("IM01", "unresolved"), ("IM02", "unresolved")])
        self.assertEqual(result["summary"]["stored_states"], 2)

