"""Experimental v2 asset-intelligence overlay validator.

This module is deliberately not wired into AssetLibrary or the Workbench yet.
It provides a synthetic-data schema spike for C1 while the taxonomy is reviewed.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

from .asset_semantics import CLASSIFICATIONS, SCHEMA as V1_SCHEMA, parse_overlay


SCHEMA = "scummbucket-asset-intelligence/2"
STATUSES = frozenset({"verified", "inferred", "suggested", "unverified", "rejected"})
EVIDENCE_TYPES = frozenset({
    "archive_structure",
    "decoded_output",
    "static_disassembly",
    "source_code_reference",
    "runtime_trace",
    "reference_render",
    "visual_review",
    "owner_observation",
    "derived_inference",
    "legacy_text",
})
FACET_VALUES = {
    "semantic_class": CLASSIFICATIONS,
    "role": frozenset({
        "structural_scenery",
        "decorative_scenery",
        "foreground_scenery",
        "interactive_scenery",
        "inventory_item",
        "navigation_object",
        "logic_only",
        "room_variant_component",
        "environmental_animation_component",
        "occlusion_or_mask_component",
    }),
    "behavior": frozenset({
        "static",
        "object_state_change",
        "frame_sequence",
        "costume_animation",
        "palette_cycle",
        "script_controlled",
        "interaction_triggered",
        "conditional_visibility",
        "randomized",
        "scrolling_or_camera_dependent",
        "one_shot",
        "looping",
        "unknown",
    }),
    "timing_origin": frozenset({
        "source_defined",
        "runtime_observed",
        "inferred",
        "authored_preview",
        "unknown",
    }),
    "playback_mode": frozenset({"static", "one_shot", "looping", "conditional", "unknown"}),
    "room_role": frozenset({
        "physical_room", "logical_location", "room_configuration", "room_transition",
    }),
    "sound_role": frozenset({
        "music", "sound_effect", "ambience", "speech", "interface_feedback", "unknown",
    }),
    "font_role": frozenset({
        "dialogue", "user_interface", "credits", "subtitles", "labels", "save_load", "inventory", "unknown",
    }),
}
FREE_VALUE_FACETS = frozenset({"character_group", "asset_group"})
RELATIONSHIPS = frozenset({
    "stored_in",
    "directory_resolves_to",
    "image_state_of",
    "image_of",
    "code_for",
    "component_of",
    "alternative_to",
    "animation_component_of",
    "controlled_by",
    "triggered_by",
    "actor_uses_costume",
    "member_of_character_group",
    "affected_by_palette",
    "occludes",
    "occluded_by",
    "logical_location_maps_to",
    "uses_sound",
    "uses_font",
})
IDENTITY_FIELDS = {"game", "edition", "key"}


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{label} must be nonempty trimmed text")
    return value


def _identity(value, label):
    if not isinstance(value, dict) or set(value) != IDENTITY_FIELDS:
        raise ValueError(f"{label} must contain exactly game, edition and key")
    return tuple(_text(value[field], f"{label}.{field}") for field in ("game", "edition", "key"))


def _status(value, label):
    _text(value, f"{label}.status")
    if value not in STATUSES:
        raise ValueError(f"Invalid {label} status: {value!r}")
    return value


def _string_list(value, label, *, normalize=False):
    if not isinstance(value, list):
        raise ValueError(f"{label} must be a list")
    if any(not isinstance(item, str) or not item.strip() or item != item.strip() for item in value):
        raise ValueError(f"{label} must contain nonempty trimmed strings")
    result = [item.casefold() if normalize else item for item in value]
    if len(set(result)) != len(result):
        raise ValueError(f"{label} contains duplicates")
    return result


def _evidence_references(values, evidence_ids, label):
    refs = _string_list(values, f"{label}.evidence_ids")
    missing = sorted(set(refs) - evidence_ids)
    if missing:
        raise ValueError(f"{label} references missing evidence: {', '.join(missing)}")
    return refs


def parse_intelligence_overlay(document):
    """Validate and normalize a v2 overlay without changing the supplied document."""
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ValueError(f"Expected {SCHEMA}")
    if set(document) != {"schema", "assets", "relationships", "evidence"}:
        raise ValueError("Invalid asset-intelligence document fields")

    evidence_rows = document["evidence"]
    if not isinstance(evidence_rows, list):
        raise ValueError("Asset-intelligence evidence must be a list")
    evidence_by_id = {}
    for row in evidence_rows:
        fields = {"id", "type", "source", "method", "observation", "scope"}
        if not isinstance(row, dict) or row.keys() - fields or not {"id", "type", "source", "method", "observation"} <= row.keys():
            raise ValueError("Invalid evidence record fields")
        evidence_id = _text(row["id"], "evidence.id")
        if evidence_id in evidence_by_id:
            raise ValueError(f"Duplicate evidence ID: {evidence_id}")
        evidence_type = _text(row["type"], f"evidence[{evidence_id}].type")
        if evidence_type not in EVIDENCE_TYPES:
            raise ValueError(f"Invalid evidence type for {evidence_id}: {evidence_type!r}")
        if not isinstance(row["source"], dict) or not row["source"]:
            raise ValueError(f"Evidence {evidence_id} requires a nonempty source locator")
        _text(row["method"], f"evidence[{evidence_id}].method")
        _text(row["observation"], f"evidence[{evidence_id}].observation")
        normalized = deepcopy(row)
        normalized["type"] = evidence_type
        if "scope" in row:
            normalized["scope"] = _identity(row["scope"], f"evidence[{evidence_id}].scope")
        evidence_by_id[evidence_id] = normalized

    assets_rows = document["assets"]
    if not isinstance(assets_rows, list):
        raise ValueError("Asset-intelligence assets must be a list")
    assets_by_id = {}
    for row in assets_rows:
        fields = {"game", "edition", "key", "claims", "display_name", "description", "tags", "parent"}
        if not isinstance(row, dict) or row.keys() - fields:
            raise ValueError("Invalid asset record fields")
        identity = _identity({field: row.get(field) for field in IDENTITY_FIELDS}, "asset.identity")
        if identity in assets_by_id:
            raise ValueError(f"Duplicate asset identity: {identity}")
        for field in ("display_name", "description"):
            if field in row:
                _text(row[field], f"asset.{field}")
        tags = _string_list(row.get("tags", []), f"asset[{identity}].tags", normalize=True)
        claims = row.get("claims", [])
        if not isinstance(claims, list):
            raise ValueError(f"Claims must be a list for {identity}")
        normalized_claims = []
        seen_claims = set()
        for claim in claims:
            claim_fields = {"facet", "value", "status", "evidence_ids", "notes", "attributes"}
            if not isinstance(claim, dict) or claim.keys() - claim_fields:
                raise ValueError(f"Invalid claim fields for {identity}")
            if not {"facet", "value", "status", "evidence_ids"} <= claim.keys():
                raise ValueError(f"Claim requires facet, value, status and evidence_ids for {identity}")
            facet = _text(claim["facet"], "claim.facet")
            value = _text(claim["value"], "claim.value")
            if facet in FACET_VALUES and value not in FACET_VALUES[facet]:
                raise ValueError(f"Invalid {facet} value for {identity}: {value!r}")
            if facet not in FACET_VALUES and facet not in FREE_VALUE_FACETS:
                raise ValueError(f"Unknown claim facet for {identity}: {facet!r}")
            status = _status(claim["status"], "claim")
            refs = _evidence_references(claim["evidence_ids"], set(evidence_by_id), f"claim[{identity}]")
            if status in {"verified", "inferred", "rejected"} and not refs:
                raise ValueError(f"{status.capitalize()} claims require evidence for {identity}")
            marker = (facet, value, status)
            if marker in seen_claims:
                raise ValueError(f"Duplicate claim for {identity}: {marker}")
            seen_claims.add(marker)
            normalized_claim = {
                "facet": facet, "value": value, "status": status, "evidence_ids": refs,
            }
            if "notes" in claim:
                normalized_claim["notes"] = _text(claim["notes"], "claim.notes")
            if "attributes" in claim:
                if not isinstance(claim["attributes"], dict):
                    raise ValueError(f"Claim attributes must be an object for {identity}")
                normalized_claim["attributes"] = deepcopy(claim["attributes"])
            normalized_claims.append(normalized_claim)
        normalized_asset = {
            "game": identity[0], "edition": identity[1], "key": identity[2],
            "claims": normalized_claims, "tags": tags,
        }
        for field in ("display_name", "description"):
            if field in row:
                normalized_asset[field] = row[field]
        if "parent" in row:
            parent = _identity(row["parent"], f"asset[{identity}].parent")
            if parent == identity:
                raise ValueError(f"Asset cannot be its own parent: {identity}")
            normalized_asset["parent"] = parent
        assets_by_id[identity] = normalized_asset

    for identity, row in assets_by_id.items():
        parent = row.get("parent")
        if parent is not None and parent not in assets_by_id:
            raise ValueError(f"Asset {identity} references missing parent {parent}")

    for evidence_id, row in evidence_by_id.items():
        scope = row.get("scope")
        if scope is not None and scope not in assets_by_id:
            raise ValueError(f"Evidence {evidence_id} references missing asset scope {scope}")

    relationships_rows = document["relationships"]
    if not isinstance(relationships_rows, list):
        raise ValueError("Asset-intelligence relationships must be a list")
    normalized_relationships = []
    seen_relationships = set()
    for row in relationships_rows:
        fields = {"from", "predicate", "to", "status", "evidence_ids", "attributes"}
        if not isinstance(row, dict) or row.keys() - fields:
            raise ValueError("Invalid relationship fields")
        if not {"from", "predicate", "to", "status", "evidence_ids"} <= row.keys():
            raise ValueError("Relationship requires from, predicate, to, status and evidence_ids")
        source = _identity(row["from"], "relationship.from")
        target = _identity(row["to"], "relationship.to")
        if source not in assets_by_id or target not in assets_by_id:
            raise ValueError(f"Relationship endpoint is missing: {source} -> {target}")
        predicate = _text(row["predicate"], "relationship.predicate")
        if predicate not in RELATIONSHIPS:
            raise ValueError(f"Unknown relationship predicate: {predicate!r}")
        status = _status(row["status"], "relationship")
        refs = _evidence_references(row["evidence_ids"], set(evidence_by_id), "relationship")
        if status in {"verified", "inferred", "rejected"} and not refs:
            raise ValueError(f"{status.capitalize()} relationships require evidence")
        marker = (source, predicate, target, status)
        if marker in seen_relationships:
            raise ValueError(f"Duplicate relationship: {marker}")
        seen_relationships.add(marker)
        normalized = {
            "from": source, "predicate": predicate, "to": target,
            "status": status, "evidence_ids": refs,
        }
        if "attributes" in row:
            if not isinstance(row["attributes"], dict):
                raise ValueError("Relationship attributes must be an object")
            normalized["attributes"] = deepcopy(row["attributes"])
        normalized_relationships.append(normalized)

    return {
        "schema": SCHEMA,
        "assets": assets_by_id,
        "relationships": normalized_relationships,
        "evidence": evidence_by_id,
    }


def migrate_v1_overlay(document):
    """Preserve v1 annotations as v2 claims without upgrading their status."""
    parsed = parse_overlay(document)
    evidence_rows = []
    asset_rows = []

    def add_legacy_evidence(identity, index, text, label):
        digest = hashlib.sha256(
            ("|".join(identity) + f"|{label}|{index}|" + text).encode("utf-8")
        ).hexdigest()[:20]
        evidence_id = f"legacy-{digest}"
        evidence_rows.append({
            "id": evidence_id,
            "type": "legacy_text",
            "source": {
                "legacy_schema": V1_SCHEMA,
                "asset_identity": {"game": identity[0], "edition": identity[1], "key": identity[2]},
            },
            "method": "Migrated without reinterpretation from semantic overlay v1",
            "observation": text,
            "scope": {"game": identity[0], "edition": identity[1], "key": identity[2]},
        })
        return evidence_id

    for identity, annotation in sorted(parsed.items()):
        evidence_ids = [
            add_legacy_evidence(identity, index, text, "asset")
            for index, text in enumerate(annotation["evidence"])
        ]
        claims = [{
            "facet": "semantic_class",
            "value": annotation["classification"],
            "status": annotation["verification"],
            "evidence_ids": evidence_ids,
            "notes": "Migrated from v1. Legacy evidence text is preserved verbatim and has not been independently normalized.",
        }]
        for facet in ("character_group", "asset_group"):
            group = annotation.get(facet)
            if group is None:
                continue
            group_evidence = [
                add_legacy_evidence(identity, index, text, facet.replace("_", "-"))
                for index, text in enumerate(group["evidence"])
            ]
            claims.append({
                "facet": facet,
                "value": group["id"],
                "status": group["verification"],
                "evidence_ids": group_evidence,
                "attributes": {"name": group["name"]},
                "notes": "Migrated group membership; identity and membership remain at their original v1 status.",
            })
        row = {
            "game": identity[0], "edition": identity[1], "key": identity[2],
            "claims": claims, "tags": annotation["tags"],
        }
        for field in ("display_name", "description"):
            if field in annotation:
                row[field] = annotation[field]
        asset_rows.append(row)

    return parse_intelligence_overlay({
        "schema": SCHEMA,
        "assets": asset_rows,
        "relationships": [],
        "evidence": evidence_rows,
    })


def read_intelligence_overlay(path):
    """Read and validate a UTF-8 JSON v2 overlay."""
    return parse_intelligence_overlay(json.loads(Path(path).read_bytes()))
