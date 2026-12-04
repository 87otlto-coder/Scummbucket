from types import SimpleNamespace
import unittest

from scummbucket.mi1_finalize import audit_costumes, audit_offsets


class FinalizationAuditTests(unittest.TestCase):
    def test_pointer_inside_resource_is_not_remapped(self):
        archive = SimpleNamespace(rooms={3: ("DISK01.LEC", 100, 200)}, entries=[
            {"kind": "room", "id": 3, "status": "located", "source": "DISK01.LEC",
             "offset": 100, "size": 80, "tag": "RO"},
            {"kind": "costume", "id": 7, "status": "unresolved", "location": 3,
             "relative_offset": 20, "reason": "Invalid chunk"},
            {"kind": "sound", "id": 9, "status": "unresolved", "location": 3,
             "relative_offset": 95, "reason": "Invalid chunk"},
        ])
        report = audit_offsets(archive)
        self.assertEqual(report["count"], 2)
        self.assertEqual(report["entries"][0]["disposition"], "pointer_inside_linked_resource")
        self.assertEqual(report["entries"][0]["containing_resource"]["id"], 3)
        self.assertEqual(report["entries"][0]["status"], "unresolved")
        self.assertEqual(report["entries"][1]["disposition"], "unresolved_no_remapping")

    def test_costume_failure_reasons_retained(self):
        report = audit_costumes({"schema": "scummbucket-costume-batch/1", "selections": [
            {"costume": 1, "status": "playable"},
            {"costume": 1, "status": "empty"},
            {"costume": 1, "status": "failed", "reason": "Selection has no drawable cels; supply initialization if it inherits limbs"},
            {"costume": 2, "status": "failed", "reason": "Truncated cel"},
        ]})
        self.assertEqual(report["statuses"], {"playable": 1, "empty": 1, "failed": 2})
        self.assertEqual(report["by_disposition"], {
            "no_drawable_cels_initialization_unestablished": 1,
            "decode_or_export_failure": 1})
        self.assertEqual(report["by_reason"]["Truncated cel"], 1)
