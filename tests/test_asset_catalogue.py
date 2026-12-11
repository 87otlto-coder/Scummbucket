from copy import deepcopy
import unittest

from scummbucket.asset_catalogue import build_catalogue, inventory_candidates, query_catalogue


class IncrementalCatalogueTests(unittest.TestCase):
    def test_inventory_requires_decoded_graphics_and_explicit_pickup_room(self):
        def pickup(room):
            return {"operation": "pickupObject", "body_offset": room,
                    "operands": {"object_id": {"mode": "constant", "value": 8},
                                 "room_id": {"mode": "constant", "value": room}}}
        catalogue = {"assets": [
            {"key": "script:2", "metadata": {"operand_audit": {
                "source_offset": 100, "relationships": [pickup(0), pickup(9), pickup(4)],
            }}},
            {"key": "object:4:8", "metadata": {"states": [{"tag": "IM01", "status": "decoded"}]}},
            {"key": "object:9:8", "metadata": {"states": []}},
        ]}
        self.assertEqual(inventory_candidates(catalogue), [
            {"key": "object:4:8", "decoded_states": ["IM01"], "runtime_verified": False,
             "pickup_evidence": [{"script_asset": "script:2", "script_source_offset": 100,
                                  "instruction_offset": 4}]},
        ])

    def test_room_audit_checks_script_chunk_layout(self):
        chunk = {"tag": "LSCR", "source_offset": 42, "byte_length": 12}
        report = dict(schema="mi2-asset-coverage/1", sources=[], summary={},
                      rooms=[{"id": 3, "local_script_chunks": [chunk]}],
                      scripts=[], costumes=[], objects=[], fonts=[], sounds=[])
        script = dict(tag="LSCR", source_room=3, source_offset=42, source_length=12)
        audit = dict(schema="mi2-script-relationships/1", sources=[],
                     disassembler={}, room_scripts=[script])
        result = build_catalogue(report, script_audit=audit)
        row, = query_catalogue(result, key="room:3")
        self.assertEqual(row["metadata"]["room_script_audit"], [script])
        script["source_length"] = 11
        with self.assertRaisesRegex(ValueError, "provenance mismatch"):
            build_catalogue(report, script_audit=audit)

    def test_script_audit_checks_resource_fingerprint(self):
        script = {"id": 2, "sha256": "script", "source_offset": 10, "source_length": 9}
        sources = [{"sha256": "archive"}]
        report = dict(schema="mi2-asset-coverage/1", sources=sources, summary={},
                      scripts=[script], rooms=[], objects=[], costumes=[], fonts=[], sounds=[])
        audit = dict(schema="mi2-script-relationships/1", sources=sources,
                     disassembler={"sha256": "tool"}, scripts=[dict(script, relationships=[])])
        result = build_catalogue(report, script_audit=audit)
        row, = query_catalogue(result, key="script:2")
        self.assertEqual(row["metadata"]["operand_audit"], audit["scripts"][0])
        audit["scripts"][0]["source_offset"] += 1
        with self.assertRaisesRegex(ValueError, "provenance mismatch"):
            build_catalogue(report, script_audit=audit)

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
