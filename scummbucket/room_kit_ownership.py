"""Objects the scripts hand away or pick up are not part of a room's picture.

A SCUMM object that belongs to someone other than the room (owner 15 means "in the room") is not drawn
at room entry: MI1 Room 28's entry script only sets state 1 on the mugs 373-377 whose owner is still 15
(a loop over getObjectOwner), and global 119 sets every mug's owner to 0 once the game starts. Showing
them as permanent scenery put 16x16 solid rectangles over the patrons (MI1 Room 28 chest).

Rule (SCRIPT-STATIC ALIGNED, read from object-states.json; no engine code involved):

1. a constant ``setOwnerOf(object, owner)`` with owner other than 15, in a global script that the boot
   script (global 1) starts or chains: the game-start setup (MI1 global 119, started for the new-game
   boot parameter);
2. a constant ``pickupObject(object)`` or ``setOwnerOf(object, owner != 15)`` in the room's own entry
   script, whose guards all hold in the chosen room phase (conditions on an owner always count as holding:
   the object is in the room until the script takes it; a condition on a variable the phase does not
   fix does not hold, so an uncertain operation hides nothing).

Not used: ``pickupObject`` in the boot script itself (a table of debug/warp starts keyed on a room
number, not the normal start), globals that run later in the story (MI1 104, 130, 93, ...), verb
scripts (the player picking things up), and variable operands. Those are listed by the audit as
UNKNOWN and leave the kit as it was.
"""

from .workbench_phases import condition_passes, default_phase, phase_options

IN_ROOM = 15
BOOT_SCRIPT = "global 1"
START_OPERATIONS = ("startScript", "chainScript")


def _constant(event, key):
    operand = (event.get("operands") or {}).get(key) or {}
    return operand.get("value") if operand.get("mode") == "constant" else None


def setup_scripts(document):
    """Labels of the global scripts the boot script starts or chains."""
    started = set()
    for script in (document or {}).get("scripts", ()):
        if script.get("label") == BOOT_SCRIPT:
            started.update(event["script"] for event in script.get("events", ())
                           if event.get("operation") in START_OPERATIONS and isinstance(event.get("script"), int))
    return {f"global {number}" for number in started}


def _holds(guard, phase):
    """Every condition holds under the phase (conditions on an owner always do); a condition on a
    variable the phase does not fix does not count as holding, so uncertain operations hide nothing."""
    return all(condition.get("test") == "owner" or condition_passes(condition, phase) is True
               for condition in guard or ())


def ownerless_objects(document, inventory, game, room_id, phase=None):
    """{object: {"script", "operation", "owner", "evidence"}} for the room's objects that start owned
    by someone else, under the room phase (None = the game-start default)."""
    room = (inventory or {}).get("rooms", {}).get(str(room_id), {})
    numbers = {item["object"] for item in room.get("objects", ())}
    found = {}
    setup = setup_scripts(document)
    for script in (document or {}).get("scripts", ()):
        if script.get("kind") != "global" or script.get("label") not in setup:
            continue
        for event in script.get("events", ()):
            obj, owner = _constant(event, "object"), _constant(event, "owner")
            if event.get("operation") == "setOwnerOf" and obj in numbers and owner is not None \
                    and owner != IN_ROOM:
                found.setdefault(obj, {"script": script["label"], "operation": "setOwnerOf", "owner": owner,
                                       "evidence": "SCRIPT-STATIC ALIGNED (game-start setup)"})
    context = (document or {}).get("room_context", {}).get(str(room_id)) or {}
    if phase is None:
        phase = default_phase(phase_options(context, document))
    for row in context.get("object_operations", ()):
        obj = row.get("object")
        if not isinstance(obj, int) or obj not in numbers or not str(row.get("script", "")).endswith(" entry"):
            continue
        owner = row.get("owner")
        if row.get("operation") == "pickupObject" or (row.get("operation") == "setOwnerOf"
                                                      and owner is not None and owner != IN_ROOM):
            if _holds(row.get("guard"), phase):
                found.setdefault(obj, {"script": row["script"], "operation": row["operation"], "owner": owner,
                                       "evidence": "SCRIPT-STATIC ALIGNED (room entry script)"})
    return found
