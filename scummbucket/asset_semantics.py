"""Curated annotations keyed by game, edition and existing catalogue key."""

import json

SCHEMA = "scummbucket-semantic-overlay/1"
CLASSIFICATIONS = frozenset({
    "character", "character_component", "creature", "prop", "prop_or_component",
    "interactive_scenery", "room_variant_component",
    "animated_prop", "environmental_effect", "special_purpose_sprite", "music", "sound_effect", "unclassified",
})
VERIFICATION = frozenset({"unverified", "suggested", "verified"})


def parse_overlay(document):
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ValueError(f"Expected {SCHEMA}")
    records = document.get("assets")
    if not isinstance(records, list):
        raise ValueError("Semantic overlay assets must be a list")
    fields = {"game", "edition", "key", "classification", "display_name", "tags",
              "description", "evidence", "verification", "character_group"}
    result = {}
    for row in records:
        if not isinstance(row, dict) or row.keys() - fields:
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
            group = row["character_group"]
            if classification not in {"character", "creature"}:
                raise ValueError(f"Character groups require a character or creature for {identity}")
            if not isinstance(group, dict) or set(group) != {"id", "name", "verification", "evidence"}:
                raise ValueError(f"Invalid character group fields for {identity}")
            if any(not isinstance(group[field], str) or not group[field].strip()
                   or group[field] != group[field].strip() for field in ("id", "name")):
                raise ValueError(f"Character group ID and name must be nonempty text for {identity}")
            if not isinstance(group["verification"], str) or group["verification"] not in VERIFICATION:
                raise ValueError(f"Invalid character group verification for {identity}")
            support = group["evidence"]
            if not isinstance(support, list) or any(not isinstance(v, str) or not v.strip() for v in support):
                raise ValueError(f"Character group evidence must be a list of nonempty strings for {identity}")
            if group["verification"] != "unverified" and not support:
                raise ValueError(f"Suggested or verified character groups require evidence for {identity}")
            annotation["character_group"] = dict(group, evidence=list(support))
        result[identity] = dict(annotation, classification=classification, verification=verification,
                                tags=normalized, evidence=list(evidence))
    return result


def read_overlay(path):
    return parse_overlay(json.loads(path.read_bytes()))
