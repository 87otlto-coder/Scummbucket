"""Generated names, descriptions and evidence-backed roles for Explore.

Every overlay here is generated from data the Workbench already has (the catalogue, the room
object inventory, local music labels and object-state evidence). Curated semantics always take
precedence. Rooms, fonts and scripts are not role-classified at all (no classification applies);
they get names and descriptions only.
"""

from collections import defaultdict

SCHEMA = "scummbucket-semantic-overlay/1"
NOT_CLASSIFIED_KINDS = frozenset({"room", "font", "script"})
# Research check on MI2 (against the parked Special Edition cue list, docs/SPECIAL_EDITION_PARKED.md):
# every music cue has an MT-32 (ROL) rendition and none a digital (SBL) one, and MIDI lengths split
# cleanly at 10 s (<= 8.1 s effects started by room scripts, >= 10 s pieces). The rule itself uses
# only game-file facts: renditions and MIDI length.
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


PAIR_WORDS = {"agree": "notes agree", "partly": "notes partly agree", "differ": "arrangement differs"}


def _where_played(entry, rooms):
    """'rooms 2 (monkey-1), 3 (monkey-2); global scripts 149' from a labels entry."""
    parts = []
    places = [f"{row['room']} ({row['name'] or rooms.get(str(row['room'])) or 'unnamed'})"
              for row in entry.get("rooms", ())]
    if places:
        parts.append(("room " if len(places) == 1 else "rooms ") + ", ".join(places[:6])
                     + (", …" if len(places) > 6 else ""))
    scripts = [str(row["script"]) for row in entry.get("global_scripts", ())]
    if scripts:
        parts.append(("global script " if len(scripts) == 1 else "global scripts ") + ", ".join(scripts[:6])
                     + (", …" if len(scripts) > 6 else ""))
    return "; ".join(parts)


def _pair_text(pair, own, other, hardware):
    comparison = pair.get("comparison") or {}
    verdict = comparison.get("verdict")
    share = f"{comparison.get('mt32_matched', 0) * 100:.0f}% of the MT-32 notes"
    script = pair["script"].replace("global ", "global script ", 1)
    picked = f"{script} picks it or sound {other} by sound card"
    if verdict == "agree":
        return f"{hardware} version of sound {other}: {picked}, and the notes agree ({share} match)."
    if verdict == "partly":
        return f"Plays instead of sound {other}: {picked}; the notes only partly agree ({share} match)."
    if verdict == "differ":
        return (f"Plays instead of sound {other}: {picked}; the notes mostly differ ({share} match), "
                "so treat it as a different arrangement for the same moment.")
    return f"Plays instead of sound {other}: {picked}."


def mi1_sound_overlay(catalogue, labels=None):
    sounds = {asset["metadata"].get("id"): asset for asset in _assets(catalogue, "sound")}
    entries = (labels or {}).get("sounds", {})
    rooms = (labels or {}).get("rooms", {})
    pairs = {}
    for pair in (labels or {}).get("pairs", ()):
        pairs[pair["mt32"]] = (pair, pair["adlib"], "MT-32")
        pairs[pair["adlib"]] = (pair, pair["mt32"], "AdLib")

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
        if any(row.get("recovery") for row in asset["metadata"].get("renditions", ())):
            evidence.append("ARCHIVE DECODED (bounded-prefix recovery): a trailing chunk overruns the resource; "
                            "only the complete leading renditions are kept")
        entry = entries.get(str(number), {})
        where = _where_played(entry, rooms)
        script = entry.get("script", {})
        context = []
        if where:
            context.append(f"Started in {where}.")
            modes = ", ".join(sorted(script.get("modes", {})))
            evidence.append(f"SCRIPT-STATIC ALIGNED: descumm-verified startSound in {where} ({modes})")
        midi = {row["tag"]: row for row in entry.get("midi", ())}
        pair = pairs.get(number)
        tags = []
        if set(found) == {"ROL"} or found.get("ADL", 0) >= MI1_MUSIC_ADLIB_BYTES:
            mt32 = set(found) == {"ROL"}
            hardware = "MT-32" if mt32 else "AdLib + PC speaker"
            partner = (pair[1] if pair else number - MI1_PAIR_OFFSET if mt32 else number + MI1_PAIR_OFFSET)
            adlib_number = partner if mt32 else number
            piece = adlib_number - 99 if adlib_music(adlib_number) else None
            tags = ["music", "MT-32 version" if mt32 else "AdLib version"]
            if pair:
                tags.append("script-paired")
                comparison = pair[0].get("comparison") or {}
                if comparison.get("verdict"):
                    tags.append(PAIR_WORDS[comparison["verdict"]])
                    evidence.append(
                        f"ENGINE-SOURCE BACKED note comparison: {comparison['mt32_matched'] * 100:.0f}% of "
                        f"{comparison['mt32_notes']} MT-32 notes and {comparison['adlib_matched'] * 100:.0f}% of "
                        f"{comparison['adlib_notes']} AdLib notes matched (verdict {comparison['verdict']})")
                evidence.append(pair[0]["evidence"])
                context.insert(0, _pair_text(pair[0], number, partner, "MT-32" if mt32 else "AdLib"))
            elif mt32:
                evidence.append("MT-32-only sound in the 150+ range; MI1 music pieces pair an AdLib sound 50 lower "
                                "(sizes track pair by pair; curated main theme 110 / 160)")
                if piece:
                    context.insert(0, f"Likely the MT-32 version of sound {partner}.")
            else:
                evidence.append(f"AdLib part of {found['ADL']} bytes; effects stay under ~300 bytes")
                if partner in sounds:
                    context.insert(0, f"Likely paired with the MT-32 sound {partner}.")
            row = midi.get("ROL" if mt32 else "ADL")
            if row:
                context.append(f"{row['duration_seconds']:.1f} s" + (", loops" if row.get("loops") else "") + ".")
            rows.append(_row(catalogue, asset["key"], classification="music", tags=tags,
                             name=f"Music piece {piece} · {hardware}" if piece else None, evidence=evidence,
                             description=" ".join(context) or None))
        else:
            evidence.append("Small AdLib part (effects are at most ~300 bytes; music parts start at 1.6 KB)")
            tags = ["sound effect"]
            if where:
                tags.append("script context")
            elif entries:
                tags.append("no script starts it")
                context.append("No descumm-verified script starts it with a fixed number "
                               "(costume sound commands were not checked).")
            first = entry.get("rooms", [{}])[0] if entry.get("rooms") else None
            name = (f"Sound effect {number} · {first['name']}" if first and first.get("name") else None)
            rows.append(_row(catalogue, asset["key"], classification="sound_effect", tags=tags, name=name,
                             evidence=evidence, description=" ".join(context) or None))
    return rows


def sound_overlay(catalogue, labels):
    """Sound roles from game files: MI2 from renditions and MIDI length; MI1 from its renditions."""
    if catalogue.get("game") == "monkey":
        return mi1_sound_overlay(catalogue, labels)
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
            evidence.append("No MT-32 (ROL) rendition, or a digital (SBL) sample: MI2 music always has an "
                            "MT-32 version and is never sampled")
        else:
            seconds = next((row["duration_seconds"] for row in label.get("midi", ()) if row["tag"] == "ROL"), None)
            if seconds is None:
                continue
            classification = "music" if seconds >= MUSIC_SECONDS else "sound_effect"
            evidence.append(f"MT-32 MIDI lasts {seconds:.1f} s; cues under {MUSIC_SECONDS:.0f} s are "
                            "room-script effects, longer ones are music")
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
    from .doom_import import is_doom, overlay_rows

    if is_doom(catalogue.get("game")):
        return {"schema": SCHEMA, "assets": overlay_rows(catalogue)}
    rows = (room_overlay(catalogue, inventory) + font_overlay(catalogue)
            + script_overlay(catalogue, evidence, inventory) + sound_overlay(catalogue, labels)
            + picked_up_overlay(catalogue, inventory, evidence))
    return {"schema": SCHEMA, "assets": rows}
