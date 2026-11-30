from copy import deepcopy
import unittest

from scummbucket.asset_catalogue import build_catalogue, query_catalogue


class IncrementalCatalogueTests(unittest.TestCase):
    def test_selected_refresh_matches_clean_build(self):
        report = {
            "schema": "mi2-asset-coverage/1", "sources": [{"sha256": "source"}],
            "summary": {"rooms": {"decoded": 1}, "sounds": {"raw_resolved": 1}},
            "rooms": [{"id": 3}], "objects": [], "costumes": [], "fonts": [],
            "scripts": [], "sounds": [{"id": 5, "source_room": 3}],
        }
        previous = build_catalogue(report)
        fresh = deepcopy(report)
        fresh["sounds"] = [{"id": 6, "source_room": 3, "structural_status": "parsed"}]
        fresh["summary"]["sound_containers"] = {"parsed": 1}
        refresh = {key: fresh[key] for key in ("schema", "sources", "summary", "sounds")}
        updated = build_catalogue(refresh, previous=previous, kinds=["sound"])
        self.assertEqual(updated, build_catalogue(fresh))
        self.assertEqual([asset["key"] for asset in query_catalogue(updated, room=3)],
                         ["room:3", "sound:6"])

        refresh["sounds"][0]["source_room"] = 4
        with self.assertRaisesRegex(ValueError, "references missing room:4"):
            build_catalogue(refresh, previous=previous, kinds=["sound"])
        refresh["sources"] = [{"sha256": "different source"}]
        with self.assertRaisesRegex(ValueError, "different archive provenance"):
            build_catalogue(refresh, previous=previous, kinds=["sound"])
