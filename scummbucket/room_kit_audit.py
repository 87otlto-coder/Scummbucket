"""Audit of compiled room kits, every room of a game: what the kit shows against what the scripts do.

Uses the same assembly as Explore and Create (``room_kit_assembly``) in the default arrangement and
phase, so the findings are about what the owner sees. Four checks, matching the owner's task:

(a) passes that do not repeat: which piece of a spot rests on screen between passes, and whether
    that is the piece the pass starts on;
(b) transparency outliers (from ``object_transparency_audit``) per room;
(c) objects the kit shows for the whole preview that only a conditional or later script turns on,
    and objects animated by sequences from more than one script, or by sequences from different
    scripts that overlap on screen;
(d) spots (same position and size) where more than one piece is visible at once.

Evidence: kit rows are SCRIPT-STATIC ALIGNED (object-states) and ARCHIVE DECODED (inventory);
the checks themselves are heuristics (AUTHORED), so every hit is *suggested* until checked against
the original.
"""

from collections import defaultdict

from .room_kit_ownership import ownerless_objects
from .room_kit_assembly import assemble, phase_view, room_sequences, suggestions
from .workbench_room_kit import _overlap, script_draw_order, shared_boxes, state_tag

SCHEMA = "scummbucket-room-kit-audit/1"


class _Asset:
    def __init__(self, game, edition, room):
        self.game, self.edition, self.key = game, edition, f"room:{room}"


def state_at(keyframes, time):
    current = None
    for at, state in keyframes:
        if at > time:
            break
        current = state
    return current


def _rects_overlap(a, b):
    (ax, ay), (aw, ah) = a["position"], a["size"]
    (bx, by), (bw, bh) = b["position"], b["size"]
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def _component_timeline(component, duration):
    """[(time, visible)] for a kit component, from its compiled timeline."""
    timeline = component.get("timeline")
    if not timeline:
        return [(0, True)]
    out = [(0, True)] if timeline[0][0] != 0 else []
    for at, tag in timeline:
        if at < duration:
            out.append((at, tag is not None))
    return out


def audit_room(game, edition, room_id, inventory, document, transparency_rows=()):
    room = inventory["rooms"].get(str(room_id))
    if not room:
        return None
    record = {"metadata": {"id": room_id, "source_sha256": "audit", "size": [0, 0]}, "kind": "room"}
    configuration, hidden = assemble(_Asset(game, edition, room_id), record, inventory, document,
                                     actors=False, camera=False, draw_order="number")
    by_number_all = {item["object"]: item for item in room["objects"]}
    findings = {"room": room_id, "name": room.get("name"), "rest": [], "transparency": [], "conditional": [],
                "multi_script": [], "overlapping_sequences": [], "stacked": [], "draw_order": [], "draw_unknown": [], "owned": [], "owned_unknown": []}
    for row in transparency_rows:
        if row.get("room") == room_id and row.get("flags"):
            findings["transparency"].append({"object": row["object"], "state": row["state"],
                                             "see_through": row["see_through_share"], "flags": row["flags"]})
    if configuration is None:
        return findings if any(findings[key] for key in ("transparency",)) else None
    # (f) objects the scripts hand away or pick up.
    applied = ownerless_objects(document, inventory, game, room_id)
    numbers_with_image = {c["object"] for c in configuration["components"]}
    other = defaultdict(set)
    for script in (document or {}).get("scripts", ()):
        for event in script.get("events", ()):
            operand = (event.get("operands") or {}).get("object") or {}
            if event.get("operation") in ("setOwnerOf", "pickupObject") and operand.get("mode") == "constant" \
                    and operand.get("value") in numbers_with_image and operand["value"] not in applied:
                other[operand["value"]].add(f"{script.get('kind')}:{script.get('label')} {event['operation']}")
    for number in sorted(applied):
        item = by_number_all.get(number, {})
        findings["owned"].append({"object": number, "name": item.get("name"), "by": applied[number]["script"],
                                  "operation": applied[number]["operation"], "owner": applied[number]["owner"],
                                  "had_image": number in numbers_with_image,
                                  "evidence": applied[number]["evidence"]})
    for number, names in sorted(other.items()):
        findings["owned_unknown"].append({"object": number, "name": by_number_all.get(number, {}).get("name"),
                                          "scripts": sorted(names)[:4]})
    duration = configuration.get("duration_ms", 12000)
    _, suggested = suggestions(document, inventory, game, room_id)
    components = {component["object"]: component for component in configuration["components"]
                  if f"room-object-{component['object']}" not in hidden}
    by_number = {item["object"]: item for item in room["objects"]}
    visible = {number: _component_timeline(component, duration) for number, component in components.items()}

    # (e) draw order: a shown static piece that the object-number order draws over a script-drawn piece.
    sizes = {item["object"]: item["size"] for item in room["objects"]}
    shown = [c for c in configuration["components"] if f"room-object-{c['object']}" not in hidden]
    reordered, moved = script_draw_order(shown, sizes)
    for static in sorted({m[0] for m in moved}):
        item = by_number.get(static, {})
        findings["draw_order"].append({
            "object": static, "name": item.get("name"), "box": [item.get("position"), item.get("size")],
            "now_below": sorted({m[1] for m in moved if m[0] == static}),
            "evidence": "ARCHIVE DECODED boxes; SCRIPT-STATIC ALIGNED sequences; order rule AUTHORED"})
    moved_pairs = set(moved)
    for static in shown:
        if "keyframes" in static:
            continue
        over = sorted(c["object"] for c in shown if "keyframes" in c and c["object"] > 0
                      and _overlap(static, c, sizes) and (static["object"], c["object"]) not in moved_pairs
                      and shown.index(c) < shown.index(static))
        if over:
            item = by_number.get(static["object"], {})
            findings["draw_unknown"].append({"object": static["object"], "name": item.get("name"),
                                             "box": [item.get("position"), item.get("size")], "over": over})
    # (a) and (d): spots with several pieces.
    for box in shared_boxes(inventory, room_id):
        numbers = [item["object"] for item in box if item["object"] in components]
        if len(numbers) < 2:
            continue
        animated = [n for n in numbers if components[n].get("keyframes")]
        times = sorted({time for n in numbers for time, _ in visible[n]})
        for time in times:
            shown = [n for n in numbers if state_at(visible[n], time)]
            if len(shown) > 1:
                findings["stacked"].append({"objects": numbers, "time_ms": time, "visible": shown,
                                            "evidence": "SCRIPT-STATIC ALIGNED kit; overlap check AUTHORED"})
                break
        if not animated:
            continue
        component = components[animated[0]]
        repeat = component.get("repeat_ms")
        description = suggested.get(animated[0], {}).get("description", "")
        one_shot = repeat is None or "bindings" in description or "random" in description
        if not one_shot:
            continue
        end = (repeat or duration) - 1
        resting = [n for n in numbers if state_at(visible[n], end)]
        first = min(((components[n]["keyframes"][0][0], n) for n in animated
                     if any(state for _, state in components[n]["keyframes"])), default=(None, None))[1]
        findings["rest"].append({"objects": numbers, "rests_on": resting,
                                 "starts_on": first, "returns_to_start": resting == [first],
                                 "evidence": "SCRIPT-STATIC ALIGNED (drawObject leaves the last piece drawn)"})

    # (c) conditional or late objects the kit shows all the time.
    context, runs, _, _ = phase_view(document, game, room_id)
    turned_on = defaultdict(list)
    for row in list(context.get("object_operations", ())) + [
            dict(row, script=row.get("source_script")) for row in context.get("external", ())
            if row.get("kind") == "object"]:
        if row.get("operation") in ("setState", "drawObject") and isinstance(row.get("object"), int) \
                and row.get("state"):
            turned_on[row["object"]].append(row)
    for number, component in components.items():
        if component.get("keyframes"):
            continue
        item = by_number.get(number, {})
        if item.get("initial_state"):
            continue  # the index already shows it
        rows = turned_on.get(number)
        if not rows:
            continue
        entry = [row for row in rows if row.get("script", "").endswith(" entry") and not row.get("conditional")]
        if entry:
            continue
        findings["conditional"].append({
            "object": number, "name": item.get("name"),
            "turned_on_by": sorted({row.get("script") or "?" for row in rows})[:4],
            "conditional": any(row.get("conditional") or row.get("guard") for row in rows),
            "evidence": "ARCHIVE DECODED initial state 0; SCRIPT-STATIC ALIGNED setState/drawObject"})
    scripts = defaultdict(set)
    for run in runs:
        if isinstance(run.get("object"), int):
            scripts[run["object"]].add(run["script"])
    for number, names in sorted(scripts.items()):
        if len(names) > 1 and number in components:
            findings["multi_script"].append({"object": number, "scripts": sorted(names),
                                             "kit_uses": suggested.get(number, {}).get("script")})
    animated = [(number, component) for number, component in components.items() if component.get("keyframes")]
    for index, (a, first) in enumerate(animated):
        for b, second in animated[index + 1:]:
            sa = by_number.get(a, {}).get("size") and by_number[a]
            sb = by_number.get(b, {}).get("size") and by_number[b]
            if not sa or not sb or (sa["position"], sa["size"]) == (sb["position"], sb["size"]):
                continue
            if not _rects_overlap(sa, sb):
                continue
            script_a = suggested.get(a, {}).get("script")
            script_b = suggested.get(b, {}).get("script")
            if script_a == script_b:
                continue
            times = sorted({time for time, _ in visible[a]} | {time for time, _ in visible[b]})
            together = next((time for time in times if state_at(visible[a], time) and state_at(visible[b], time)),
                            None)
            if together is not None:
                findings["overlapping_sequences"].append({"objects": [a, b], "scripts": [script_a, script_b],
                                                          "time_ms": together})
    if not any(findings[key] for key in ("rest", "transparency", "conditional", "multi_script",
                                         "overlapping_sequences", "stacked", "draw_order", "draw_unknown", "owned", "owned_unknown")):
        return None
    return findings


def audit_game(game, edition, inventory, document, transparency=None):
    rows = (transparency or {}).get("rows", ())
    rooms = sorted(int(room) for room in inventory["rooms"])
    found = [result for room in rooms
             if (result := audit_room(game, edition, room, inventory, document, rows)) is not None]
    return {"schema": SCHEMA, "game": game, "edition": edition, "rooms": found,
            "evidence": "kit SCRIPT-STATIC ALIGNED + ARCHIVE DECODED; checks are heuristics (AUTHORED); "
                        "every hit is suggested until compared with the original"}


def markdown(audit):
    lines = [f"## {audit['game']} / {audit['edition']}", ""]
    rows = audit["rooms"]
    lines += ["### (a) Passes that do not repeat: resting piece", "",
              "| Room | Spot (objects) | Rests on | Pass starts on | Returns to start |", "| --- | --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["rest"]:
            lines.append(f"| {room['room']} | {', '.join(map(str, hit['objects']))} | "
                         f"{', '.join(map(str, hit['rests_on'])) or 'nothing (all hidden)'} | {hit['starts_on']} | "
                         f"{'yes' if hit['returns_to_start'] else '**no**'} |")
    lines += ["", "### (b) Transparency outliers per room (counts in the transparency audit)", ""]
    any_b = False
    for room in rows:
        if room["transparency"]:
            any_b = True
            objects = sorted({hit["object"] for hit in room["transparency"]})
            flags = sorted({flag for hit in room["transparency"] for flag in hit["flags"]})
            lines.append(f"- Room {room['room']}: objects {', '.join(map(str, objects[:12]))}"
                         f"{' …' if len(objects) > 12 else ''} ({', '.join(flags)})")
    if not any_b:
        lines.append("None.")
    lines += ["", "### (c) Shown all the time, but a later or conditional script turns them on", "",
              "| Room | Object | Name | Turned on by | Conditional |", "| --- | --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["conditional"]:
            lines.append(f"| {room['room']} | {hit['object']} | {hit['name'] or ''} | "
                         f"{'; '.join(hit['turned_on_by'])} | {'yes' if hit['conditional'] else 'no'} |")
    lines += ["", "### (c) Objects animated by more than one script", "",
              "| Room | Object | Scripts | Kit uses |", "| --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["multi_script"]:
            lines.append(f"| {room['room']} | {hit['object']} | {'; '.join(hit['scripts'])} | {hit['kit_uses']} |")
    lines += ["", "### (c) Sequences from different scripts visible together on overlapping areas", "",
              "| Room | Objects | Scripts | First together at |", "| --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["overlapping_sequences"]:
            lines.append(f"| {room['room']} | {hit['objects'][0]}, {hit['objects'][1]} | "
                         f"{hit['scripts'][0]}; {hit['scripts'][1]} | {hit['time_ms']} ms |")
    lines += ["", "### (d) Pieces of one spot visible at the same time", "",
              "| Room | Spot (objects) | Visible together | At |", "| --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["stacked"]:
            lines.append(f"| {room['room']} | {', '.join(map(str, hit['objects']))} | "
                         f"{', '.join(map(str, hit['visible']))} | {hit['time_ms']} ms |")
    lines += ["", "### (e) Draw order: static pieces the number order draws over script-drawn pieces", "",
              "Only static pieces whose box lies *inside* a script-drawn piece's box move (the mug in the patron's box). Default now draws the static piece *below* these script-drawn pieces. Setting `draw_order=\"number\"` "
              "restores the old order. Rooms not listed are unchanged.", "",
              "| Room | Static piece | Name | Box | Now below |", "| --- | --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["draw_order"]:
            lines.append(f"| {room['room']} | {hit['object']} | {hit['name'] or ''} | {hit['box'][0]} {hit['box'][1]} | "
                         f"{', '.join(map(str, hit['now_below']))} |")
    lines += ["", "### (e) Overlap that is not contained: order UNKNOWN, left as it was", "",
              "A static piece drawn over a script-drawn piece it only partly covers (or that is smaller than it the other way "
              "round) may be deliberate foreground. Evidence does not settle it; the number order is kept.", "",
              "| Room | Static piece | Name | Box | Drawn over |", "| --- | --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["draw_unknown"]:
            lines.append(f"| {room['room']} | {hit['object']} | {hit['name'] or ''} | {hit['box'][0]} {hit['box'][1]} | "
                         f"{', '.join(map(str, hit['over']))} |")
    lines += ["", "### (f) Objects the scripts hand away or pick up (hidden at the start)", "",
              "Rule in `room_kit_ownership`. Before the rule these showed as permanent scenery whenever they had an "
              "image (\"had image\"); they now start hidden and a Workbench checkbox shows them.", "",
              "| Room | Object | Name | Set by | Operation | Owner | Had image |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["owned"]:
            lines.append(f"| {room['room']} | {hit['object']} | {hit['name'] or ''} | {hit['by']} | {hit['operation']} | "
                         f"{hit['owner'] if hit['owner'] is not None else ''} | {'yes' if hit['had_image'] else 'no'} |")
    lines += ["", "### (f) Ownership operations NOT applied (UNKNOWN: later in the story, boot warp table or player verbs)",
              "", "| Room | Object | Name | Scripts |", "| --- | --- | --- | --- |"]
    for room in rows:
        for hit in room["owned_unknown"]:
            lines.append(f"| {room['room']} | {hit['object']} | {hit['name'] or ''} | {'; '.join(hit['scripts'])} |")
    lines.append("")
    return "\n".join(lines)


__all__ = ["audit_game", "audit_room", "markdown", "state_tag", "room_sequences"]
