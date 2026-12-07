"""Generated names, descriptions and evidence-backed roles for Explore.

Every overlay here is generated from data the Workbench already has (the catalogue, the room
object inventory, local music labels and object-state evidence). Curated semantics always take
precedence. Rooms, fonts and scripts are not role-classified at all (no classification applies);
they get names and descriptions only.
"""

from collections import defaultdict

SCHEMA = "scummbucket-semantic-overlay/1"
NOT_CLASSIFIED_KINDS = frozenset({"room", "font", "script"})
# Validated on MI2: all 91 Special Edition music cues have an MT-32 (ROL) rendition and none has
# a digital (SBL) one; unnamed MIDI cues split cleanly at 10 s (<= 8.1 s effects started by room
# scripts, >= 10 s pieces no room script starts).
MUSIC_SECONDS = 10.0


def _row(catalogue, key, *, name=None, description=None, classification="unclassified", tags=(),
         evidence=(), verification="suggested"):
    row = {"game": catalogue["game"], "edition": catalogue["edition"], "key": key,
           "classification": classification, "tags": list(tags), "verification": verification,
           "evidence": list(evidence) or ["ARCHIVE DECODED: generated from the game import catalogue"]}
    if name:
        row["display_name"] = name
    if description:
        row["description"] = description
    return row


def _assets(catalogue, kind):
    return [asset for asset in catalogue["assets"] if asset["kind"] == kind]


def room_overlay(catalogue, inventory):
    names = {int(number): name for number, name in (inventory or {}).get("room_names", {}).items()}
    objects = {int(number): room["objects"] for number, room in (inventory or {}).get("rooms", {}).items()}
    rows = []
    for asset in _assets(catalogue, "room"):
        metadata = asset["metadata"]
        number = metadata.get("id")
        size = metadata.get("size") or [metadata.get("width"), metadata.get("height")]
        parts = []
        if all(size):
            parts.append(f"{size[0]}×{size[1]} px")
        items = objects.get(number, ())
        if items:
            images = sum(1 for item in items if item["has_image"])
            clicks = sum(1 for item in items if item["role"] == "click_area")
            parts.append(f"{len(items)} objects ({images} with images, {clicks} click areas)")
        if metadata.get("palette_cycles"):
            parts.append(f"{len(metadata['palette_cycles'])} palette cycles")
        name = names.get(number)
        rows.append(_row(catalogue, asset["key"], name=f"Room {number} · {name}" if name else f"Room {number}",
                         description="; ".join(parts) or None,
                         evidence=["ARCHIVE DECODED: room name from the index room-name table"] if name else ()))
    return rows


def font_overlay(catalogue):
    rows = []
    for asset in _assets(catalogue, "font"):
        metadata = asset["metadata"]
        glyphs = metadata.get("glyphs")
        parts = [f"{metadata['font_height']} px" if metadata.get("font_height") else None,
                 f"{metadata['bits_per_pixel']}-bit" if metadata.get("bits_per_pixel") else None,
                 f"{len(glyphs)} glyphs" if glyphs else None]
        detail = ", ".join(part for part in parts if part)
        rows.append(_row(catalogue, asset["key"], name=f"Font {metadata.get('id')}" + (f" · {detail}" if detail else "")))
    return rows


def script_overlay(catalogue, evidence, inventory):
    """Global scripts: what the verified object-state evidence says each one does."""
    object_room = {item["object"]: (int(number), room.get("name"))
                   for number, room in (inventory or {}).get("rooms", {}).items() for item in room["objects"]}
    by_id = {row.get("id"): row for row in (evidence or {}).get("scripts", ()) if row.get("kind") == "global"}
    rows = []
    for asset in _assets(catalogue, "script"):
        metadata = asset["metadata"]
        number = metadata.get("id")
        parts, tags = [], []
        if metadata.get("source_room") is not None:
            parts.append(f"stored with room {metadata['source_room']}")
        script = by_id.get(number)
        if script and script.get("status") == "verified":
            touched = defaultdict(set)
            calls = set()
            for event in script["events"]:
                if event["kind"] == "object":
                    operand = event["operands"].get("object", {})
                    if operand.get("mode") == "constant" and operand["value"] in object_room:
                        touched[object_room[operand["value"]]].add(operand["value"])
                elif event["kind"] == "call" and event.get("script") is not None:
                    calls.add(event["script"])
            for (room, name), objects in sorted(touched.items(), key=lambda item: -len(item[1]))[:3]:
                parts.append(f"changes {len(objects)} object{'s' * (len(objects) != 1)} in room {room}"
                             + (f" ({name})" if name else ""))
            if calls:
                listed = ", ".join(str(call) for call in sorted(calls)[:6])
                parts.append(f"starts script{'s' * (len(calls) != 1)} {listed}" + ("…" if len(calls) > 6 else ""))
            tags.append("descumm verified")
        evidence_rows = (["SCRIPT-STATIC ALIGNED: object-state evidence (descumm-verified instruction boundaries)"]
                         if script else ())
        rows.append(_row(catalogue, asset["key"], name=f"Global script {number}",
                         description="; ".join(parts) or None, tags=tags, evidence=evidence_rows))
    return rows


def sound_overlay(catalogue, labels):
    """MI2 sound roles from renditions, Special Edition naming and MIDI length (rule validated on MI2)."""
    if catalogue.get("game") != "monkey2":
        return []
    sounds = (labels or {}).get("sounds", {})
    rows = []
    for asset in _assets(catalogue, "sound"):
        number = asset["metadata"].get("id")
        label = sounds.get(str(number), {})
        if label.get("status") == "named":
            continue  # music labels already name these as music
        tags = {row["tag"].strip() for row in asset["metadata"].get("renditions", ())}
        renditions = ", ".join(sorted(tags)) or "none"
        evidence = [f"ARCHIVE DECODED: renditions {renditions}"]
        if "ROL" not in tags or "SBL" in tags:
            classification = "sound_effect"
            evidence.append("No MT-32 (ROL) rendition or a digital (SBL) sample; every Special Edition "
                            "music cue has ROL and none has SBL")
        else:
            seconds = next((row["duration_seconds"] for row in label.get("midi", ()) if row["tag"] == "ROL"), None)
            if seconds is None:
                continue
            classification = "music" if seconds >= MUSIC_SECONDS else "sound_effect"
            evidence.append(f"MT-32 MIDI lasts {seconds:.1f} s and the cue is not in the Special Edition "
                            f"music bank; unnamed cues under {MUSIC_SECONDS:.0f} s are room-script effects, "
                            "longer ones are music")
        rows.append(_row(catalogue, asset["key"], name=label.get("display_name"), classification=classification,
                         tags=["music" if classification == "music" else "sound effect"], evidence=evidence))
    return rows


def picked_up_overlay(catalogue, inventory, evidence):
    """Objects a verified script picks up or gives an owner: inventory props (SCRIPT-STATIC ALIGNED)."""
    items = {item["object"]: (room_id, item) for room_id, room in (inventory or {}).get("rooms", {}).items()
             for item in room["objects"]}
    rows = []
    for number, references in sorted((evidence or {}).get("references", {}).items(), key=lambda pair: int(pair[0])):
        taken = sorted({row.get("script") for row in references
                        if row.get("operation") in ("pickupObject", "setOwnerOf") and row.get("script")})
        if not taken or int(number) not in items:
            continue
        room_id, item = items[int(number)]
        rows.append(_row(catalogue, f"object:{room_id}:{number}",
                         name=item["name"] or f"Inventory item {number}", classification="prop",
                         tags=["inventory item", "picked up by script"],
                         evidence=[f"SCRIPT-STATIC ALIGNED: pickupObject/setOwnerOf in {', '.join(taken)}"]))
    return rows


def overlays(catalogue, *, inventory=None, labels=None, evidence=None):
    """All generated overlays for one game import, as a single overlay document."""
    rows = (room_overlay(catalogue, inventory) + font_overlay(catalogue)
            + script_overlay(catalogue, evidence, inventory) + sound_overlay(catalogue, labels)
            + picked_up_overlay(catalogue, inventory, evidence))
    return {"schema": SCHEMA, "assets": rows}
