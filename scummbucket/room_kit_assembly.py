"""One assembly of a room-object kit, shared by Explore's assembled room and Create's room objects.

Pure logic: everything comes from the room-object inventory (ARCHIVE DECODED) and the
object-states evidence document (SCRIPT-STATIC ALIGNED). The Workbench window only remembers the
user's choices (arrangement, phase, switches) and passes them in, so Explore and Create always
see the same kit.
"""

from .object_states import entered_arrangement
from .room_kit_ownership import ownerless_objects
from .workbench_phases import apply_phase, default_phase, phase_options, restarted_scripts
from .workbench_room_kit import (DEFAULT_ARRANGEMENT, kit_configuration, room_actors, suggested_keyframes,
                                 typical_arrangement)
from .workbench_room_overrides import apply_actor_overrides, filter_runs, room_camera, room_override


def entered_states(document, room_id):
    """object id -> state the room's entry script settles on, or None without evidence."""
    room = (document or {}).get("entry_states", {}).get(str(room_id))
    if room is None:
        return None
    return {int(obj): value for obj, value in room["settled"].items()}


def room_sequences(document, room_id):
    """Evidence sequences of a room, plus one "random-loop" run per random flipbook (a loop that draws
    a random one of several objects each pass) so phase filtering treats both alike."""
    runs = [run for run in (document or {}).get("sequences", ()) if run.get("room") == room_id]
    seen = set()
    for record in (document or {}).get("counted_loops", {}).get("scripts", ()):
        for visit in record.get("visits", ()):
            if visit.get("room") != room_id:
                continue
            for draw in visit.get("random_draws", ()):
                key = record["script"], draw["offset"]
                if key in seen:
                    continue
                seen.add(key)
                runs.append({"origin": "random-loop", "room": room_id, "script": record["script"],
                             "objects": draw["objects"], "offset": draw["offset"], "source": draw["source"],
                             "period_ms": draw["period_ms"], "timing_evidence": draw.get("timing_evidence", []),
                             "call_path": visit.get("call_path", [])})
    return runs


def phase_view(document, game, room_id, phase=None, *, external_actors=False):
    """(room context, sequence runs, phase object states, notes) under a room phase.

    `phase` None means the room's game-start default (story variables at 0)."""
    context = (document or {}).get("room_context", {}).get(str(room_id)) or {}
    runs = filter_runs(room_sequences(document, room_id), room_override(game, room_id))
    if phase is None:
        phase = default_phase(phase_options(context, document))
    return apply_phase(context, document, room_id, phase, runs, external_actors=external_actors)


def kit_actors(document, inventory, game, room_id, costumes, phase=None, *, external_actors=False):
    """Actors the room's scripts place here whose costume the library has, with researched corrections."""
    context, _, _, _ = phase_view(document, game, room_id, phase, external_actors=external_actors)
    actors = [actor for actor in room_actors(context, room_id, inventory) if actor["costume"] in costumes]
    if phase is None:
        phase = default_phase(phase_options(context, document))
    return apply_actor_overrides(actors, room_override(game, room_id), phase)


def suggestions(document, inventory, game, room_id, phase=None, *, external_actors=False):
    """(entered states or None, suggested sequences) for a room's kit."""
    _, runs, _, _ = phase_view(document, game, room_id, phase, external_actors=external_actors)
    restarted = restarted_scripts(document, room_id)
    return entered_states(document, room_id), suggested_keyframes(runs, inventory, room_id, restarted,
                                                                  document=document)


def assemble(asset, record, inventory, document, *, arrangement=DEFAULT_ARRANGEMENT, user_states=None,
             phase=None, sequences=True, actors=True, camera=True, external_actors=False, costumes=(), draw_order="number", owned_objects="hide"):
    """(kit configuration or None, entity names the kit starts hidden).

    The single implementation behind Explore's assembled room and Create's "add room objects"."""
    room_id = record["metadata"].get("id")
    game = asset.game
    user_states = dict(user_states or {})
    entered, suggested = suggestions(document, inventory, game, room_id, phase, external_actors=external_actors)
    if arrangement == "start":
        chosen, gone, _ = entered_arrangement(inventory, room_id, entered or {})
    elif arrangement == "typical":
        chosen, gone = typical_arrangement(inventory, room_id, entered)
    else:
        chosen, gone = {}, set()
    keyframes = suggested if sequences else None
    if keyframes:
        keyframes = hidden_until_first_change(keyframes, gone)
    context, _, phase_states, _ = phase_view(document, game, room_id, phase, external_actors=external_actors)
    override = room_override(game, room_id)
    gone = set(gone) | set(override.get("hide_objects", ()))
    # Objects a script animates are shown so their sequence plays.
    hidden = {f"room-object-{obj}" for obj in gone if obj not in user_states and obj not in (keyframes or {})
              and not phase_states.get(obj)}
    hidden |= {f"room-object-{obj}" for obj, state in phase_states.items() if state == 0 and obj not in user_states}
    if owned_objects == "hide" and arrangement != "first":
        # Objects the scripts hand away or pick up are not in the picture (MI1 Room 28 mugs).
        hidden |= {f"room-object-{obj}" for obj in ownerless_objects(document, inventory, game, room_id, phase)
                   if obj not in user_states and obj not in (keyframes or {}) and not phase_states.get(obj)}
    states = {**chosen, **{obj: state for obj, state in phase_states.items() if state}, **user_states}
    placed = kit_actors(document, inventory, game, room_id, set(costumes), phase,
                        external_actors=external_actors) if actors else []
    hidden |= {actor["id"] for actor in placed if actor["hidden"]}
    metadata = record["metadata"]
    width, height = metadata.get("size") or (metadata.get("width"), metadata.get("height"))
    view = room_camera(context, width, height) if camera else None
    return kit_configuration(asset, record, inventory, states, keyframes, placed, view, draw_order), hidden


def hidden_until_first_change(keyframes, gone):
    """An animated object the arrangement hides (a same-spot sibling is shown, or it is a cover) stays
    hidden until its sequence first changes it, instead of showing its image from the start on top of
    the sibling (MI1 Room 37 484/485, MI2 Room 107)."""
    out = {}
    for obj, entry in keyframes.items():
        frames = entry["keyframes"]
        if obj in gone and frames and frames[0][0] > 0:
            entry = dict(entry, keyframes=[(0, 0), *frames],
                         description=entry["description"] + " · hidden until its first change (same spot as a "
                                                           "piece already shown)")
        out[obj] = entry
    return out
