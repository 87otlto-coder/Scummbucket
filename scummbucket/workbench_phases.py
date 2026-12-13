"""Room phases for assembled rooms: pick values for the variables that split a room into story
states, and keep only the actors, object states and script sequences whose guards allow them.

Evidence: the object-states file's room-phases additions (guard, phase_variables,
variable_writers, external, walk_destinations), SCRIPT-STATIC ALIGNED. Conditions marked UNKNOWN,
and conditions on variables no phase is chosen for, never exclude anything.
"""
import re

MAX_PHASE_VARIABLES = 4
INFERRED_RESET = ("objects this script's own sequences animate, reset by a loop over a variable object "
                  "(range inferred)")


def _phase_variable(row):
    return re.fullmatch(r"(Var|Bit)\[\d+\]", row["variable"]) is not None


def _holds(test, value, actual):
    if test == "truthy":
        return bool(actual)
    if test == "falsy":
        return not actual
    if value is None:
        return None
    return {"==": actual == value, "!=": actual != value, "<": actual < value, "<=": actual <= value,
            ">": actual > value, ">=": actual >= value}.get(test)


def condition_passes(condition, chosen):
    """True / False under the chosen values, or None when the condition is not about them."""
    variable = condition.get("variable")
    if variable not in chosen or condition.get("evidence") == "UNKNOWN" or condition.get("rewritten_at"):
        return None
    outcome = _holds(condition.get("test"), condition.get("value"), chosen[variable])
    if outcome is None:
        return None
    return outcome if condition.get("branch", "then") == "then" else not outcome


def guard_passes(guard, chosen):
    return all(condition_passes(condition, chosen) is not False for condition in guard or ())


def phase_options(context, document=None):
    """Up to four phase variables with the distinct value ranges their conditions separate.

    [{"variable", "writers", "options": [{"label", "value"}]}]. Bits offer clear / set; numbers
    offer one representative per range of values that changes some condition's outcome.
    """
    out = []
    rows = [row for row in (context or {}).get("phase_variables", ()) if _phase_variable(row)]
    # Variables guarding a single operation are not listed as phase variables, but a single
    # guarded start can still split the room (MI1 Room 36: the poodles' awake script, !Bit[15]).
    counts = {}
    for condition in _conditions(context):
        variable = condition.get("variable")
        if isinstance(variable, str) and condition.get("evidence") != "UNKNOWN":
            counts.setdefault(variable, {"variable": variable, "operations": 0, "values": set(), "tests": set()})
            counts[variable]["operations"] += 1
            if isinstance(condition.get("value"), int):
                counts[variable]["values"].add(condition["value"])
    listed = {row["variable"] for row in rows}
    rows += sorted((dict(row, values=sorted(row["values"])) for name, row in counts.items()
                    if name not in listed and _phase_variable(row)), key=lambda row: -row["operations"])
    for row in rows[:MAX_PHASE_VARIABLES]:
        variable = row["variable"]
        conditions = [condition for condition in _conditions(context) if condition.get("variable") == variable]
        if variable.startswith("Bit") or not row.get("values"):
            options = [{"label": f"{variable} clear", "value": 0}, {"label": f"{variable} set", "value": 1}]
        else:
            values = sorted(set(row["values"]))
            candidates = sorted({0} | {v for base in values for v in (base - 1, base, base + 1) if v >= 0})
            groups = []
            for value in candidates:
                signature = tuple(_holds(c.get("test"), c.get("value"), value) for c in conditions)
                if groups and groups[-1][0] == signature:
                    groups[-1][1].append(value)
                else:
                    groups.append((signature, [value]))
            options = []
            for index, (_, members) in enumerate(groups):
                low, high = members[0], members[-1]
                if index + 1 < len(groups):
                    high = groups[index + 1][1][0] - 1  # the range runs up to the next group
                if index == len(groups) - 1:
                    label = f"{variable} ≥ {low}" if low else f"{variable} any"
                elif index == 0 and low == 0 and high > 0:
                    label = f"{variable} ≤ {high}"
                else:
                    label = f"{variable} = {low}" if low == high else f"{variable} = {low}–{high}"
                options.append({"label": label, "value": low})
        out.append({"variable": variable, "writers": writers(document, variable), "options": options,
                    "operations": row.get("operations", 0)})
    return out


def writers(document, variable, limit=4):
    """A short 'set by …' text from variable_writers."""
    rows = (document or {}).get("variable_writers", {}).get(variable, ())
    names = []
    for row in rows:
        verb = row.get("verb")
        name = (f"{verb.get('verb_name', 'verb')} on object {verb.get('object')}" if verb else row.get("script"))
        if name and name not in names and row.get("script") != "global 1":  # global 1: the debug script
            names.append(name)
    if not names:
        return ""
    more = f" and {len(names) - limit} more" if len(names) > limit else ""
    return "set by " + ", ".join(names[:limit]) + more


def _conditions(context):
    for key in ("actors", "object_operations", "locals_started", "globals_started", "external",
                "walk_destinations"):
        for row in (context or {}).get(key, ()):
            yield from row.get("guard", ())


def _records(context):
    for key in ("actors", "object_operations", "locals_started", "globals_started", "sound_starts",
                "sound_stops", "walk_destinations"):
        for row in (context or {}).get(key, ()):
            if isinstance(row.get("offset"), int):
                yield row["script"], row
    for row in (context or {}).get("external", ()):
        if isinstance(row.get("offset"), int):
            yield row["source_script"], row


def _same(a, b):
    return (a.get("text"), a.get("branch"), a.get("script")) == (b.get("text"), b.get("branch"), b.get("script"))


def _guard_at(records, offset):
    """Conditions enclosing an offset: the shared outer conditions of the nearest guarded records
    before and after it (nested ifs cover contiguous ranges). Empty when one side is missing."""
    before = [row for row in records if row["offset"] <= offset]
    after = [row for row in records if row["offset"] > offset]
    if not before or not after:
        return []
    a = max(before, key=lambda row: row["offset"]).get("guard", [])
    b = min(after, key=lambda row: row["offset"]).get("guard", [])
    shared = []
    for left, right in zip(a, b):
        if not _same(left, right):
            break
        shared.append(left)
    return shared


def script_guards(document, room_id, context):
    """Guard under which each script of the room is started: 'room R local N' -> conditions."""
    by_script = {}
    for script, row in _records(context):
        by_script.setdefault(script, []).append(row)
    starts = {}
    for script in (document or {}).get("scripts", ()):
        if script.get("room") != room_id or script.get("kind") not in ("entry", "local", "exit"):
            continue
        for event in script.get("events", ()):
            if event.get("operation") in ("startScript", "chainScript") and isinstance(event.get("script"), int):
                starts.setdefault(f"room {room_id} local {event['script']}", []).append(
                    (script["label"], event["offset"]))
    for row in (context or {}).get("locals_started", ()):
        if isinstance(row.get("script"), int):
            starts.setdefault(f"room {room_id} local {row['script']}", []).insert(0, ("@direct", row))
    guards = {}

    def resolve(label, seen=()):
        if label in guards:
            return guards[label]
        if label in seen or label not in starts:
            return []
        caller, where = starts[label][0]
        if caller == "@direct":
            guard = list(where.get("guard", ()))
        elif by_script.get(caller):
            guard = _guard_at(by_script[caller], where)
            inherited = resolve(caller, (*seen, label))
            if not guard or not any(_same(guard[0], condition) for condition in inherited):
                guard = [*inherited, *guard]
        else:
            guard = resolve(caller, (*seen, label))
        guards[label] = guard
        return guard

    for label in list(starts):
        resolve(label)
    callers = {label: rows[0][0] for label, rows in starts.items() if rows[0][0] != "@direct"}
    for label, rows in starts.items():
        if rows[0][0] == "@direct" and len(rows) > 1:
            callers[label] = rows[1][0]
    return guards, callers


def apply_phase(context, document, room_id, chosen, runs, *, external_actors=False):
    """Filter a room for the chosen phase values.

    Returns (context for room_actors, sequence runs, object states {object: state}, notes).
    With nothing chosen everything is returned unchanged.
    """
    if not chosen and not external_actors:
        return context, runs, {}, []
    if not chosen:
        # External actors only: with no phase chosen every branch passes, and applying both
        # sides' object states (MI1 Room 28: the "after" loop that resets the pirates) would mix
        # phases, so object states are left to the typical view.
        actors = list(context.get("actors", ())) + [
            dict(row, script=row["source_script"]) for row in context.get("external", ())
            if row.get("kind") == "actor"]
        return dict(context, actors=actors), runs, {}, []
    guards, callers = script_guards(document, room_id, context)

    def allowed(script, row):
        return guard_passes(guards.get(script, ()), chosen) and guard_passes(row.get("guard"), chosen)

    actors = [row for row in context.get("actors", ()) if allowed(row["script"], row)]
    if external_actors:
        actors += [dict(row, script=row["source_script"]) for row in context.get("external", ())
                   if row.get("kind") == "actor" and guard_passes(row.get("guard"), chosen)]
    walks = [row for row in context.get("walk_destinations", ()) if allowed(row["script"], row)]
    filtered = dict(context, actors=actors, walk_destinations=walks)
    kept_runs = [run for run in runs or () if guard_passes(guards.get(run.get("script"), ()), chosen)
                 and all(guard_passes(guards.get(step.get("script")), chosen)
                         for step in run.get("call_path", ()) if isinstance(step, dict))]
    states, notes = {}, []
    for row in context.get("object_operations", ()):
        if row.get("operation") not in ("setState", "drawObject") or not allowed(row["script"], row):
            continue
        if isinstance(row.get("object"), int) and isinstance(row.get("state"), int):
            states[row["object"]] = row["state"]
        elif isinstance(row.get("object"), dict) and row.get("state") == 0:
            # setState(Local[n], 0) in a loop: reset the objects this script's sequences animate.
            animated = {obj for run in runs or () if _started_by(run, row["script"], callers)
                        for obj in (run.get("objects") or [run["object"]])}  # random loops list several
            for obj in animated:
                states[obj] = 0
            if animated:
                notes.append(f"{row['script']}: {len(animated)} {INFERRED_RESET}")
    return filtered, kept_runs, states, notes


def _started_by(run, script, callers):
    """Whether a sequence's script is `script` or started (directly or not) from it."""
    path = [step.get("script") for step in run.get("call_path", ()) if isinstance(step, dict)]
    if script in path:
        return True
    label, seen = run.get("script"), set()
    while label and label not in seen:
        if label == script:
            return True
        seen.add(label)
        label = callers.get(label)
    return False


RESTART_SITES = 3


def restarted_scripts(document, room_id):
    """'room R local N' -> number of places that start it, for locals started from at least
    RESTART_SITES places (the room's own scripts, or global scripts, which start a local of
    whichever room is current). A blink or a face movement restarted through a conversation
    qualifies; a door opened from its verb does not."""
    counts = {}
    for script in (document or {}).get("scripts", ()):
        if script.get("kind") != "global" and script.get("room") != room_id:
            continue
        for event in script.get("events", ()):
            if event.get("operation") in ("startScript", "chainScript") and isinstance(event.get("script"), int) \
                    and event["script"] >= 200:
                label = f"room {room_id} local {event['script']}"
                counts[label] = counts.get(label, 0) + 1
    return {label: count for label, count in counts.items() if count >= RESTART_SITES}


FIRST_STORY_VAR = 100  # lower Var numbers include engine variables (ego, room, timers)


def default_phase(options):
    """The game-start version of a room: story variables (bits, and variables from Var[100])
    at 0, as the engine initialises them; other variables are left at "Any". AUTHORED default,
    so a room opens in one consistent version instead of mixing both branches (MI1 Room 28: the
    drinking and the crying pirate leaders)."""
    chosen = {}
    for row in options:
        name = row["variable"]
        number = int(name[name.index("[") + 1:-1])
        if name.startswith("Bit") or number >= FIRST_STORY_VAR:
            zero = next((option for option in row["options"] if option["value"] == 0), None)
            if zero:
                chosen[name] = 0
    return chosen
