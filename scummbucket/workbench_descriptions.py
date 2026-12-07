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


# MI1 (v4) stores each music piece twice: an AdLib + PC-speaker sound (100-118) whose AdLib part is
# 1.6-8.7 KB, and an MT-32-only sound 50 numbers higher (150-168); sizes track pair by pair and the
# curated main theme is 110 / 160. Effects (1-71) have AdLib parts of at most ~300 bytes.
MI1_MUSIC_ADLIB_BYTES = 1000
MI1_PAIR_OFFSET = 50


def mi1_sound_overlay(catalogue):
    sounds = {asset["metadata"].get("id"): asset for asset in _assets(catalogue, "sound")}

    def parts(asset):
        return {row["tag"].strip(): row.get("size", 0) for row in asset["metadata"].get("renditions", ())}

    def adlib_music(number):
        asset = sounds.get(number)
        return bool(asset) and parts(asset).get("ADL", 0) >= MI1_MUSIC_ADLIB_BYTES

    rows = []
    for number, asset in sorted(sounds.items()):
        found = parts(asset)
        source = asset["metadata"].get("source", {})
        if not found:
            if source.get("status") == "unresolved":
                rows.append(_row(catalogue, asset["key"], name=f"Missing sound slot {number}",
                                 tags=["missing resource"], verification="verified",
                                 evidence=["ARCHIVE DECODED: the index entry points to no resource in these game files"],
                                 description="Nothing to classify: the index lists this slot but the data is absent."))
            continue
        sizes = ", ".join(f"{tag} {size} bytes" for tag, size in sorted(found.items()))
        evidence = [f"ARCHIVE DECODED: renditions {sizes}"]
        if set(found) == {"ROL"}:
            pair = number - MI1_PAIR_OFFSET
            piece = pair - 99 if adlib_music(pair) else None
            evidence.append("MT-32-only sound in the 150+ range; MI1 music pieces pair an AdLib sound 50 lower "
                            "(sizes track pair by pair; curated main theme 110 / 160)")
            rows.append(_row(catalogue, asset["key"], classification="music", tags=["music", "MT-32 version"],
                             name=f"Music piece {piece} · MT-32" if piece else None, evidence=evidence,
                             description=f"Likely the MT-32 version of sound {pair}." if piece else None))
        elif found.get("ADL", 0) >= MI1_MUSIC_ADLIB_BYTES:
            piece = number - 99
            paired = number + MI1_PAIR_OFFSET in sounds
            evidence.append(f"AdLib part of {found['ADL']} bytes; effects stay under ~300 bytes")
            rows.append(_row(catalogue, asset["key"], classification="music", tags=["music", "AdLib version"],
                             name=f"Music piece {piece} · AdLib + PC speaker", evidence=evidence,
                             description=f"Likely paired with the MT-32 sound {number + MI1_PAIR_OFFSET}." if paired else None))
        else:
            evidence.append("Small AdLib part (effects are at most ~300 bytes; music parts start at 1.6 KB)")
            rows.append(_row(catalogue, asset["key"], classification="sound_effect", tags=["sound effect"],
                             evidence=evidence))
    return rows


def sound_overlay(catalogue, labels):
    """Sound roles: MI2 from renditions, Special Edition naming and MIDI length; MI1 from its renditions."""
    if catalogue.get("game") == "monkey":
        return mi1_sound_overlay(catalogue)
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
