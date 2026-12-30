"""Curated annotations keyed by game, edition and existing catalogue key."""

import json

SCHEMA = "scummbucket-semantic-overlay/1"
CLASSIFICATIONS = frozenset({
    "character", "character_component", "creature", "prop", "prop_or_component",
    "interactive_scenery", "room_variant_component",
    "animated_prop", "environmental_effect", "special_purpose_sprite", "surface_texture", "interface_picture", "music", "sound_effect", "unclassified",
})
VERIFICATION = frozenset({"unverified", "suggested", "verified"})
# Producers can check this set before they write a field that an older ScummBucket would reject.
OVERLAY_FIELDS = frozenset({"game", "edition", "key", "classification", "display_name", "tags", "description",
                            "evidence", "verification", "character_group", "asset_group"})


def group_of(semantic):
    """The group an asset is listed under, or {}: `asset_group` (any asset) before `character_group`."""
    return semantic.get("asset_group") or semantic.get("character_group") or {}


def _parse_group(group, label, identity):
    if not isinstance(group, dict) or set(group) != {"id", "name", "verification", "evidence"}:
        raise ValueError(f"Invalid {label.lower()} fields for {identity}")
    if any(not isinstance(group[field], str) or not group[field].strip()
           or group[field] != group[field].strip() for field in ("id", "name")):
        raise ValueError(f"{label} ID and name must be nonempty text for {identity}")
    if not isinstance(group["verification"], str) or group["verification"] not in VERIFICATION:
        raise ValueError(f"Invalid {label.lower()} verification for {identity}")
    support = group["evidence"]
    if not isinstance(support, list) or any(not isinstance(v, str) or not v.strip() for v in support):
        raise ValueError(f"{label} evidence must be a list of nonempty strings for {identity}")
    if group["verification"] != "unverified" and not support:
        raise ValueError(f"Suggested or verified {label.lower()}s require evidence for {identity}")
    return dict(group, evidence=list(support))


def parse_overlay(document):
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ValueError(f"Expected {SCHEMA}")
    records = document.get("assets")
    if not isinstance(records, list):
        raise ValueError("Semantic overlay assets must be a list")
    result = {}
    for row in records:
        if not isinstance(row, dict) or row.keys() - OVERLAY_FIELDS:
            raise ValueError("Invalid semantic overlay fields")
        identity = tuple(row.get(key) for key in ("game", "edition", "key"))
        if any(not isinstance(part, str) or not part.strip() or part != part.strip() for part in identity):
            raise ValueError("Semantic entries require a game, edition and asset key")
        if identity in result:
            raise ValueError(f"Duplicate semantic asset identifier: {identity}")
        classification = row.get("classification", "unclassified")
        verification = row.get("verification", "unverified")
        if not isinstance(classification, str) or classification not in CLASSIFICATIONS:
            raise ValueError(f"Invalid classification for {identity}")
        if not isinstance(verification, str) or verification not in VERIFICATION:
            raise ValueError(f"Invalid verification status for {identity}")
        for field in ("display_name", "description"):
            if field in row and (not isinstance(row[field], str) or not row[field].strip()):
                raise ValueError(f"{field} must be nonempty text for {identity}")
        tags, evidence = row.get("tags", []), row.get("evidence", [])
        for field, values in (("tags", tags), ("evidence", evidence)):
            if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError(f"{field} must be a list of nonempty strings for {identity}")
        normalized = [tag.strip().casefold() for tag in tags]
        if len(set(normalized)) != len(normalized):
            raise ValueError(f"Duplicate semantic tag for {identity}")
        if verification == "verified" and not evidence:
            raise ValueError(f"Verified semantics require evidence for {identity}")
        annotation = {key: row[key] for key in ("display_name", "description") if key in row}
        if "character_group" in row:
            if classification not in {"character", "creature"}:
                raise ValueError(f"Character groups require a character or creature for {identity}")
            annotation["character_group"] = _parse_group(row["character_group"], "Character group", identity)
        if "asset_group" in row:        # any classification: a group says what belongs together, not what it is
            annotation["asset_group"] = _parse_group(row["asset_group"], "Asset group", identity)
        result[identity] = dict(annotation, classification=classification, verification=verification,
                                tags=normalized, evidence=list(evidence))
    return result


def read_overlay(path):
    return parse_overlay(json.loads(path.read_bytes()))
