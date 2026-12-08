"""Room phases: the conditions around every operation that changes a room, who writes the
variables those conditions read, and every script (not only a room's own) that changes a room.

Input rows come from ``object_states.disassemble``: descumm-verified instruction starts with
operands decoded from the original bytes. This module adds, without changing any existing
field:

* ``guard``: the enclosing conditions of an operation, outermost first. A forward
  ``unless (c) goto T`` makes the instructions up to T its ``then`` branch (c true); when that
  branch ends in ``goto E`` (E > T) the instructions from T to E are its ``else`` branch; when it
  ends in stopObjectCode/chainScript, the rest of the enclosing branch is its ``else`` branch
  (``else_kind: "after_stop"``), provided no other forward jump lands there. Loops (backward
  jumps) are not guards. This is descumm's own if/else reading of the jumps, statically: it
  says which condition an operation needs, not that the condition is ever true.
* ``variable_writers``: every verified write to a variable (or object state, owner, class)
  that appears in any guard, across all scripts.
* per room ``phase_variables``, ``external`` operations (other scripts that target the room),
  ``walk_destinations`` and ``script_composed``.

Instruction meanings (ENGINE-SOURCE BACKED, ScummVM tree TOOLS\\ScummVM-MI2-iMUSE-Trace-20261128):

* ``script_v5.cpp`` ``o5_isEqual``, ``o5_isNotEqual``, ``o5_isGreater``, ``o5_isLess``,
  ``o5_isLessEqual``, ``o5_isGreaterEqual``, ``o5_equalZero``, ``o5_notEqualZero``,
  ``o5_ifClassOfIs``, ``o5_getObjectOwner``, ``o5_getObjectState``, ``jumpRelative`` (the jump is
  taken when the condition is false); ``o5_putActorInRoom``, ``o5_loadRoom``,
  ``o5_loadRoomWithEgo``, ``o5_startScript``, ``o5_chainScript``, ``o5_cutscene``,
  ``o5_endCutscene``, ``o5_beginOverride`` (``ScummEngine::beginOverride`` in ``script.cpp``
  skips the jump that follows, which only runs when the player skips the cutscene),
  ``o5_walkActorTo``, ``o5_walkActorToObject``, ``o5_walkActorToActor``, ``o5_drawObject``.
* ``script_v4.cpp`` ``o4_ifState``, ``o4_ifNotState``.
* ``object.cpp`` ``ScummEngine::getOwner``, ``getState``, ``getClass``.

Evidence: a condition decoded at a descumm-verified start whose bytes and printed text agree,
with a known variable and a known compared value, is SCRIPT-STATIC ALIGNED. Anything else is
UNKNOWN with a reason. Nothing here is RUNTIME OBSERVED.
"""

from collections import Counter, defaultdict
import re

from .script_relationships import decode_condition, printed_numbers, variable_name

ALIGNED = "SCRIPT-STATIC ALIGNED"
UNKNOWN = "UNKNOWN"
MAX_CALL_DEPTH = 3
MAX_PATHS_KEPT = 6
# o5_isGreater etc. compare b (the value) with a (the variable): descumm prints "a OP b".
COMPARE_TESTS = {"isEqual": "==", "isNotEqual": "!=", "isGreater": "<", "isLess": ">",
                 "isLessEqual": ">=", "isGreaterEqual": "<=", "equalZero": "falsy", "notEqualZero": "truthy"}
ACTOR_OPERATIONS = ("actorOps", "putActorInRoom", "putActor", "putActorAtObject", "animateActor",
                    "walkActorTo", "walkActorToObject", "walkActorToActor", "faceActor")
WALKS = ("walkActorTo", "walkActorToObject", "walkActorToActor")
OBJECT_OPERATIONS = ("setState", "drawObject", "setOwnerOf", "pickupObject", "setClass")
ENGINE_NAME = re.compile(r"^(?:unless \(!?)?(VAR_[A-Z0-9_]+)")
WRITE_OPS = ("move", "add", "subtract", "multiply", "divide", "increment", "decrement", "expression", "random",
             "opaque_write")
TRIGGERS = ("room_entry", "cutscene", "verb", "global", "room_exit", "room_local")
LIMITS = {"call_depth": MAX_CALL_DEPTH, "reached_from_paths_kept": MAX_PATHS_KEPT}
ENGINE_SOURCE = {
    "tree": "TOOLS/ScummVM-MI2-iMUSE-Trace-20261128",
    "functions": ["script_v5.cpp: o5_isEqual, o5_isNotEqual, o5_isGreater, o5_isLess, o5_isLessEqual, "
                  "o5_isGreaterEqual, o5_equalZero, o5_notEqualZero, o5_ifClassOfIs, o5_getObjectOwner, "
                  "o5_getObjectState, jumpRelative, o5_putActorInRoom, o5_loadRoom, o5_loadRoomWithEgo, "
                  "o5_startScript, o5_chainScript, o5_cutscene, o5_endCutscene, o5_beginOverride, "
                  "o5_walkActorTo, o5_walkActorToObject, o5_walkActorToActor, o5_drawObject",
                  "script_v4.cpp: o4_ifState, o4_ifNotState",
                  "script.cpp: ScummEngine::beginOverride (skips the following jump)",
                  "object.cpp: ScummEngine::getOwner, getState, getClass"],
}
INTERPRETATION = ("Static reading. A guard is the chain of conditions an operation needs, read from the jump "
                  "structure; it does not say a condition is ever true. External operations are attributed to "
                  "a room in static instruction order (the actor's last putActorInRoom, the last loadRoom, or "
                  "the object's room), following startScript/chainScript up to three calls deep. Trigger "
                  "room_local marks room-local scripts no entry script, verb handler or global starts with a "
                  "constant number (for example sentence scripts the engine runs through VAR_VERB_SCRIPT); "
                  "room_exit marks exit scripts.")


# -- conditions -------------------------------------------------------------------------------------

def _ref_text(ref):
    if ref is None:
        return None
    if "const" in ref:
        return str(ref["const"])
    if "var" in ref:
        return ref["var"]
    return f"{variable_name(ref['base'] & ~0x2000)} + {ref['index']}"


def _operand_value(operand):
    """(value, text, reason) of an object_operand-style operand."""
    if operand["mode"] in ("constant", "implied"):
        return operand["value"], None, None
    if operand.get("indexed") or not operand.get("variable"):
        return None, "indexed variable", "indexed"
    return None, operand["variable"], "set elsewhere"


def _engine_name(text):
    found = ENGINE_NAME.match(text)
    return found[1] if found else None


def _random_source(events, index, name):
    """'random' when the nearest earlier write to ``name`` in this script draws a random number."""
    for event in reversed(events[:index]):
        text = event["text"]
        if text.startswith(name + " = ") or text.startswith("Exprmode " + name + " = "):
            return "random" if "getRandomNr" in text else None
    return None


def condition_for(row, index, decoded, conditions, version):
    """The condition of the conditional jump ``row["events"][index]`` (a dict), or None."""
    events = row["events"]
    event = events[index]
    if event["kind"] != "control" or event.get("operation") != "goto" or not event["text"].startswith("unless"):
        return None
    offset = event["offset"]
    base = {"jump_offset": offset, "text": event["text"].split(" goto")[0][len("unless "):]}
    item = decoded.get(offset)
    test = conditions.get(offset)
    if item is not None and item.get("op") == "compare":
        return _compare_condition(row, index, item, decoded, conditions, base)
    if test is not None and test.get("test"):
        return _object_condition(test, base)
    return dict(base, variable=None, test=None, value=None, evidence=UNKNOWN,
                reason=f"undecoded condition (opcode {event['opcode']:#04x})")


def _compare_condition(row, index, item, decoded, conditions, base):
    events = row["events"]
    out = dict(base, test=COMPARE_TESTS[item["compare"]])
    ref = item["var"]
    out["variable"] = ref.get("var") if "var" in ref else None
    name = _engine_name(item["text"])
    if name:
        out["name"] = name
    reasons = []
    if not item["verified"]:
        reasons.append("unverified")
    if "var" not in ref:
        out["operand_variable"] = _ref_text(ref)
        reasons.append("indexed")
    value = item.get("value")
    if value is None:
        out["value"] = None
    elif "const" in value:
        out["value"] = value["const"]
    else:
        out["value"] = None
        out["operand"] = _ref_text(value)
        engine = re.search(r"(VAR_[A-Z0-9_]+)\)", item["text"])
        if engine:
            out["operand_name"] = engine[1]
        if engine and engine[1] == "VAR_EGO" and "var" in value:
            # Compared with the player's actor: a symbolic value the script names, not a game flag.
            out["value_symbol"] = "VAR_EGO"
        else:
            reasons.append("indexed" if "var" not in value else "set elsewhere")
    if name == "VAR_RESULT":
        probe = _probe(row, index, conditions)
        if probe is None:
            reasons.append("probe not found")
        else:
            comparison = out["test"]
            out.pop("name", None)
            call = probe["fields"]["probe"][len("VAR_RESULT = "):]
            out["text"] = out["text"].replace("VAR_RESULT", call)
            out.update(probe["fields"])
            if "probe_kind" in probe["fields"]:
                out["comparison"] = comparison  # getObjectOwner(n) == value, getObjectState(n) == value
            reasons.extend(probe["reasons"])
    elif out["variable"] and out["variable"].startswith("Local"):
        out["scope"] = "script-local"
        source = _random_source(events, index, out["variable"])
        if source:
            out["variable_source"] = source
    return _finish(out, reasons)


def _probe(row, index, conditions):
    """What VAR_RESULT holds: the instruction just before the test that set it."""
    events = row["events"]
    if index == 0:
        return None
    previous = events[index - 1]
    text = previous["text"]
    if not text.startswith("VAR_RESULT = "):
        return None
    found = re.match(r"^VAR_RESULT = ([A-Za-z]+)\((.*)\);$", text)
    call = found[1] if found else text[len("VAR_RESULT = "):].rstrip(";")
    fields = {"probe": text.rstrip(";"), "probe_offset": previous["offset"]}
    decoded = conditions.get(previous["offset"])
    if decoded is not None and decoded.get("probe"):
        obj, obj_text, obj_reason = _operand_value(decoded["object"])
        kind = decoded["probe"]
        fields["object"] = obj
        reasons = [] if decoded["verified"] else ["unverified"]
        if obj is None:
            fields["object_operand"] = obj_text
            reasons.append("variable object" if obj_reason == "set elsewhere" else obj_reason)
            fields["variable"] = f"{kind.capitalize()}[{obj_text}]"
        else:
            fields["variable"] = f"{kind.capitalize()}[{obj}]"
        return {"fields": dict(fields, test=kind, probe_kind=kind), "reasons": reasons}
    if call == "getRandomNr":
        return {"fields": dict(fields, variable=f"random:{previous['offset']}"), "reasons": ["random"]}
    return {"fields": dict(fields, variable=f"{call}({found[2] if found else ''})"), "reasons": ["engine state"]}


def _object_condition(test, base):
    out = dict(base, test=test["test"])
    obj, obj_text, obj_reason = _operand_value(test["object"])
    reasons = [] if test["verified"] else ["unverified"]
    out["object"] = obj
    if obj is None:
        out["object_operand"] = obj_text
        reasons.append("variable object" if obj_reason == "set elsewhere" else obj_reason)
    key = obj if obj is not None else obj_text
    if test["test"] == "state":
        out["variable"] = f"State[{key}]"
        out["comparison"] = test["comparison"]
        value, value_text, value_reason = _operand_value(test["value"])
        out["value"] = value
        if value is None:
            out["operand"] = value_text
            reasons.append(value_reason)
    else:
        out["variable"] = f"Class[{key}]"
        classes = []
        for operand in test["classes"]:
            value, value_text, value_reason = _operand_value(operand)
            if value is None:
                classes.append({"operand": value_text})
                reasons.append(value_reason)
            else:
                classes.append({"class": value & 0x7F, "set": bool(value & 0x80)})
        out["classes"] = classes
        out["value"] = classes[0]["class"] if len(classes) == 1 and "class" in classes[0] else None
    return _finish(out, reasons)


def _finish(out, reasons):
    reasons = list(dict.fromkeys(reasons))
    if reasons:
        out.update(evidence=UNKNOWN, reason=reasons[0])
        if len(reasons) > 1:
            out["reasons"] = reasons
    else:
        out["evidence"] = ALIGNED
    return out


def script_conditions(row, version, decoded):
    """offset -> decoded object test / probe of one verified script."""
    body = row["raw"][row["body_start"]:]
    events = row["events"]
    out = {}
    for index, event in enumerate(events):
        limit = events[index + 1]["offset"] if index + 1 < len(events) else len(body)
        found = decode_condition(body, event["offset"], limit, event["opcode"], event["text"], version)
        if found is not None:
            out[event["offset"]] = found
    return out


# -- if/else regions --------------------------------------------------------------------------------

def _is_unconditional_goto(event):
    return event["kind"] == "control" and event.get("operation") == "goto" \
        and (event["text"].startswith("goto ") or event["text"].startswith("/* goto"))


def _ends_script(event):
    if event["kind"] == "control" and event.get("operation") == "stopObjectCode":
        return True
    if event["kind"] == "call" and event.get("operation") == "chainScript":
        return True
    return event["kind"] == "script" and event.get("operation") == "stopScript" \
        and event["text"].replace(" ", "") == "stopScript(0);"


def regions(row, condition_at):
    """[(start, end, condition, branch, else_kind)] for every forward conditional jump of a script.

    ``condition_at(index)`` gives the condition dict of the conditional jump at events[index].
    """
    events = row["events"]
    if not events:
        return []
    offsets = [event["offset"] for event in events]
    script_end = offsets[-1] + 1
    override_jumps = {events[i + 1]["offset"] for i, event in enumerate(events[:-1])
                      if event["kind"] == "cutscene" and event.get("operation") == "beginOverride"}
    forward = [(event["offset"], event["target"]) for event in events
               if event["kind"] == "control" and event.get("operation") == "goto"
               and event["offset"] not in override_jumps and event["target"] > event["offset"]]
    found = []
    for index, event in enumerate(events):
        if event["kind"] != "control" or event.get("operation") != "goto" or not event["text"].startswith("unless"):
            continue
        start, target = event["offset"], event["target"]
        if target <= start:
            continue  # loop exit test, not a guard
        inner = [item for item in events if start < item["offset"] < target]
        if not inner:
            continue
        condition = condition_at(index)
        found.append([inner[0]["offset"], target, condition, "then", None, start])
        last = inner[-1]
        if _is_unconditional_goto(last) and last["offset"] not in override_jumps and last["target"] > target:
            found.append([target, last["target"], condition, "else", "goto", start])
        elif _ends_script(last):
            found.append([target, None, condition, "else", "after_stop", start])
    # An "after stop" else branch runs to the end of the smallest branch enclosing its jump.
    for region in found:
        if region[1] is not None:
            continue
        jump = region[5]
        enclosing = [other for other in found if other is not region and other[1] is not None
                     and other[0] <= jump < other[1]]
        end = min((other[1] for other in enclosing), default=script_end)
        others = [at for at, to in forward if at != jump and at < region[0] and region[0] < to < end]
        region[1] = end if not others and end > region[0] else region[0]
    return [tuple(region[:5]) for region in found if region[1] > region[0]]


class GuardIndex:
    """Guards of one script's instructions."""

    def __init__(self, row, version, decoded):
        self.row = row
        self.conditions = script_conditions(row, version, decoded) if row.get("raw") is not None else {}
        cache = {}

        def condition_at(index):
            if index not in cache:
                cache[index] = condition_for(row, index, decoded, self.conditions, version)
            return cache[index]

        self.regions = regions(row, condition_at)
        self.condition_at = condition_at
        # Writes inside this script, to flag a tested variable that changes before the operation.
        self.writes = defaultdict(list)
        for offset, item in decoded.items():
            if item.get("op") not in WRITE_OPS:
                continue
            name = item.get("variable") if item["op"] == "opaque_write" else (item.get("target") or {}).get("var")
            if name:
                self.writes[name].append(offset)

    def guard(self, offset):
        inside = [region for region in self.regions if region[0] <= offset < region[1]]
        inside.sort(key=lambda region: (region[0], -region[1]))
        out = []
        for start, end, condition, branch, else_kind in inside:
            item = dict(condition, branch=branch)
            if else_kind:
                item["else_kind"] = else_kind
            rewritten = [at for at in self.writes.get(condition.get("variable"), ())
                         if condition["jump_offset"] < at < offset]
            if rewritten:
                # Dialog menus and loops reuse a variable: the test read an earlier value.
                item["rewritten_at"] = rewritten[:8]
            out.append(item)
        return out

    def disagreements(self):
        """Decoded conditions whose bytes and descumm text disagree."""
        return sum(1 for item in self.conditions.values() if not item["verified"])


def guard_status(guard):
    """'none', 'resolved', or the first UNKNOWN reason of a guard."""
    if not guard:
        return "none"
    for condition in guard:
        if condition.get("evidence") != ALIGNED:
            return condition.get("reason") or "unknown"
    return "resolved"


def _compact(condition, script=None):
    out = {key: value for key, value in condition.items() if value is not None or key == "value"}
    if script is not None:
        out["script"] = script
    return out


# -- the index of every script --------------------------------------------------------------------

class Game:
    """Guards and decoded instructions of every verified script of one game."""

    def __init__(self, rows, version):
        from . import script_loops

        self.version = version
        self.rows = [row for row in rows if row.get("status") == "verified" and row.get("events")]
        self.by_label = {row["label"]: row for row in self.rows}
        self.decoded = {row["label"]: script_loops.instructions(row, version) if row.get("raw") is not None else {}
                        for row in self.rows}
        self.guards = {row["label"]: GuardIndex(row, version, self.decoded[row["label"]]) for row in self.rows}
        self.locals = {(row["room"], row.get("id")): row for row in self.rows if row["kind"] == "local"}
        self.globals = {row.get("id"): row for row in self.rows if row["kind"] == "global"}

    def guard(self, label, offset, prefix=()):
        index = self.guards.get(label)
        own = [_compact(condition) for condition in index.guard(offset)] if index else []
        return [dict(item) for item in prefix] + own

    def call_guard(self, label, offset, prefix=()):
        """Guard of a call site, each condition marked with the calling script."""
        index = self.guards.get(label)
        own = [_compact(condition, label) for condition in index.guard(offset)] if index else []
        return [dict(item) for item in prefix] + own


# -- variable writers -------------------------------------------------------------------------------

def _verb_of(row, offset, verb_names):
    entries = sorted(row.get("verb_entries") or (), key=lambda item: item["chunk_offset"])
    found = None
    for item in entries:
        if item["chunk_offset"] <= offset:
            found = item
    if found is None:
        return None
    verbs = [item["verb"] for item in entries if item["chunk_offset"] == found["chunk_offset"]]
    return {"object": row["object"], "verb": verbs[0] if len(verbs) == 1 else verbs,
            "verb_name": verb_names.get(str(verbs[0]), {}).get("name")}


def _write_value(item):
    """(value, expression) of a decoded write."""
    op = item["op"]
    if op == "move" and "const" in item.get("value", {}):
        return item["value"]["const"], None
    return None, item["text"].replace("Exprmode ", "").rstrip(";")


def variable_writers(game, wanted, verb_names=None):
    """Variable name -> every verified write to it in any script (only names in ``wanted``)."""
    from .object_states import unconditional_offsets

    verb_names = verb_names or {}
    writers = defaultdict(list)
    unresolved = Counter()
    for row in game.rows:
        label = row["label"]
        sure = unconditional_offsets(row["events"])
        for offset, item in sorted(game.decoded[label].items()):
            if item.get("op") not in WRITE_OPS:
                continue
            if item["op"] == "opaque_write":
                name = item.get("variable") if item.get("trusted") else None
            else:
                target = item.get("target") or {}
                name = target.get("var")
            if name is None:
                unresolved["indexed or undecoded target"] += 1
                continue
            if name not in wanted:
                continue
            value, expression = _write_value(item)
            record = {"script": label, "room": row.get("room"), "offset": offset, "operation": item["op"]}
            if value is not None:
                record["value"] = value
            else:
                record["expression"] = expression
            if not item.get("verified", True):
                record["verified"] = False
            guard = game.guard(label, offset)
            record["conditional"] = offset not in sure or bool(guard)
            if guard:
                record["guard"] = guard
            if row["kind"] == "verb":
                verb = _verb_of(row, offset, verb_names)
                if verb:
                    record["verb"] = verb
            writers[name].append(record)
        # Object state, owner and class changes (object guards read these).
        for event in row["events"]:
            if event["kind"] != "object" or not event.get("text_agrees"):
                continue
            operands = event["operands"]
            obj = operands["object"].get("value") if operands["object"]["mode"] == "constant" else None
            if obj is None:
                continue
            pairs = []
            if event["operation"] in ("setState", "drawObject"):
                state = operands.get("state")
                if state is not None:
                    pairs.append((f"State[{obj}]", state))
            if event["operation"] == "pickupObject":
                pairs.append((f"State[{obj}]", {"mode": "implied", "value": 1}))
                pairs.append((f"Owner[{obj}]", {"mode": "variable", "variable": "VAR_EGO"}))
            if event["operation"] == "setOwnerOf":
                pairs.append((f"Owner[{obj}]", operands["owner"]))
            if event["operation"] == "setClass":
                pairs.append((f"Class[{obj}]", None))
            for name, operand in pairs:
                if name not in wanted:
                    continue
                record = {"script": label, "room": row.get("room"), "offset": event["offset"],
                          "operation": event["operation"]}
                if operand is None:
                    record["classes"] = [item.get("value") if item["mode"] == "constant" else item.get("variable")
                                         for item in operands["classes"]]
                elif operand["mode"] in ("constant", "implied"):
                    record["value"] = operand["value"]
                else:
                    record["expression"] = operand.get("variable") or "indexed variable"
                guard = game.guard(label, event["offset"])
                record["conditional"] = event["offset"] not in sure or bool(guard)
                if guard:
                    record["guard"] = guard
                if row["kind"] == "verb":
                    verb = _verb_of(row, event["offset"], verb_names)
                    if verb:
                        record["verb"] = verb
                writers[name].append(record)
    return {name: writers[name] for name in sorted(writers, key=_variable_order)}, dict(unresolved)


def _variable_order(name):
    found = re.match(r"^([A-Za-z]+)\[(-?\d+)\]$", name)
    return (found[1], int(found[2]), "") if found else ("~", 0, name)


# -- every script that touches a room ---------------------------------------------------------------

def _number(operand):
    if operand is None:
        return None
    if operand.get("mode") in ("constant", "implied", "resolved_variable"):
        return operand["value"]
    return None


def _actor_key(operand):
    value = _number(operand)
    if value is not None:
        return value
    return operand.get("variable") if operand and operand.get("mode") == "variable" else None


VAR_ROOM_NAMES = ("VAR_ROOM",)


def _room_operand(event):
    """(room number or None, basis) of a putActorInRoom / loadRoom operand."""
    operand = event["operands"].get("room")
    value = _number(operand)
    if value is not None:
        return value, "constant"
    return None, operand.get("variable") if operand else None


class Walker:
    """Walk scripts in static instruction order, attributing operations to rooms."""

    def __init__(self, game, rects, covered, verb_names, room_names):
        from .object_states import object_room

        self.game = game
        self.rects = rects
        self.object_room = object_room
        self.covered = covered          # room -> labels already reported in room_context
        self.verb_names = verb_names
        self.room_names = room_names
        self.records = {}               # (room, script, offset) -> record
        self.unattributed = Counter()
        self.loop_objects = {}          # script -> offset -> objects a counted loop unrolled there
        # Global id -> the one room whose scripts start it (no global starts it), else None.
        rooms = defaultdict(set)
        for row in game.rows:
            for event in row["events"]:
                if event["kind"] == "call" and event.get("operation") in ("startScript", "chainScript") \
                        and event.get("script") is not None and event.get("text_agrees"):
                    rooms[event["script"]].add(row.get("room") if row["kind"] != "global" else None)
        self.single_room = {script: next(iter(found)) for script, found in rooms.items()
                            if len(found) == 1 and None not in found}

    def walk(self, row, trigger, call_path, current_room, actor_rooms, prefix, depth, in_cutscene=False,
             start=None, stop=None):
        from .script_scene_evidence import actor_record, event_summary, resolved_events, verified

        actor_rooms = dict(actor_rooms)
        cutscene = in_cutscene
        # current_room is (room, basis). A room script runs in its own room; a global only knows its
        # room from a loadRoom, or from an entry script that started it (a global started from a verb
        # handler or a room-local script is often a shared dispatcher, so it does not inherit one),
        # unless every script that starts the global by number belongs to one room.
        if row["kind"] in ("entry", "exit", "local", "verb") and current_room is None:
            current_room = (row["room"], "entry script room" if row["kind"] == "entry" else "script room")
        if row["kind"] == "global" and current_room is None and row.get("id") in self.single_room:
            current_room = (self.single_room[row["id"]], "only started from this room's scripts")
        events = resolved_events(row)
        for event in events:
            offset = event["offset"]
            if start is not None and not start <= offset < stop:
                continue
            kind, operation = event["kind"], event.get("operation")
            if kind == "cutscene":
                if operation == "cutscene":
                    cutscene = True
                elif operation == "endCutscene":
                    cutscene = in_cutscene
                continue
            if kind == "room" and operation in ("loadRoom", "loadRoomWithEgo"):
                room, basis = _room_operand(event)
                if room is not None:
                    current_room = (room, "loaded room")
                    if operation == "loadRoomWithEgo":
                        actor_rooms["Var[1]"] = (room, "loadRoomWithEgo")
                continue
            if kind == "call" and operation in ("startScript", "chainScript"):
                self._follow(row, event, trigger, call_path, current_room, actor_rooms, prefix, depth, cutscene)
                continue
            if kind == "actor" and operation in ACTOR_OPERATIONS and verified(event):
                key = _actor_key(event["operands"].get("actor"))
                room, basis = None, None
                if operation == "putActorInRoom":
                    target, how = _room_operand(event)
                    if target is None and how == "Var[4]" and current_room is not None:
                        target, how = current_room[0], "VAR_ROOM"
                    previous = actor_rooms.get(key)
                    if target == 0 and previous:
                        room, basis = previous[0], "removed from the room it was put in"
                    elif target:
                        room, basis = target, "putActorInRoom"
                    if key is not None:
                        actor_rooms[key] = (target, "putActorInRoom") if target is not None else (None, how)
                else:
                    placed = actor_rooms.get(key)
                    if placed and placed[0]:
                        room, basis = placed[0], "actor last put in this room"
                    elif placed is None and current_room is not None:
                        room, basis = current_room
                if not room:
                    self.unattributed["actor operation without a known room"] += 1
                    continue
                record = actor_record(event)
                record.pop("offset", None)
                self._record(room, row, offset, trigger, call_path, prefix, cutscene, basis, record, "actor")
                continue
            if kind == "object" and operation in OBJECT_OPERATIONS and verified(event):
                obj = _number(event["operands"].get("object"))
                record = {k: v for k, v in event_summary(event).items() if k not in ("offset", "kind")}
                if obj is None:
                    # A counted loop over object numbers (script_loops) may have unrolled this one.
                    unrolled = self.loop_objects.get(row["label"], {}).get(offset)
                    if not unrolled:
                        self.unattributed["object operation on a variable object"] += 1
                        continue
                    for value in sorted(unrolled):
                        room = self.object_room(self.rects, value, current_room[0] if current_room else None)
                        if room is None:
                            self.unattributed["object not in a known room"] += 1
                            continue
                        self._record(room, row, offset, trigger, call_path, prefix, cutscene,
                                     "object room (counted loop unrolled)",
                                     dict(record, object=value, object_operand=record.get("object")), "object",
                                     extra_key=value)
                    continue
                room = self.object_room(self.rects, obj, current_room[0] if current_room else None)
                if room is None:
                    self.unattributed["object not in a known room"] += 1
                    continue
                self._record(room, row, offset, trigger, call_path, prefix, cutscene, "object room", record, "object")

    def _follow(self, row, event, trigger, call_path, current_room, actor_rooms, prefix, depth, cutscene):
        script = event.get("script")
        if script is None or depth >= MAX_CALL_DEPTH or not event.get("text_agrees", True):
            return
        here = current_room[0] if current_room else None
        child = self.game.locals.get((row.get("room"), script)) or self.game.locals.get((here, script)) \
            or self.game.globals.get(script)
        if child is None or any(step["script"] == child["label"] for step in call_path):
            return
        guard = self.game.call_guard(row["label"], event["offset"], prefix)
        path = call_path + [{"script": child["label"], "called_from": row["label"], "offset": event["offset"],
                             "operation": event["operation"], "in_cutscene": cutscene}]
        inherited = current_room if current_room and current_room[1] in ("loaded room", "entry script room") \
            else None
        if child["kind"] == "local" and child.get("room") == row.get("room"):
            inherited = current_room
        self.walk(child, trigger, path, inherited, actor_rooms, guard, depth + 1, cutscene)

    def _record(self, room, row, offset, trigger, call_path, prefix, cutscene, basis, record, kind, extra_key=None):
        label = row["label"]
        if label in self.covered.get(room, ()):
            return
        key = (room, label, offset, extra_key)
        guard = self.game.guard(label, offset, prefix)
        trigger = "cutscene" if cutscene else trigger
        path = [step["script"] for step in call_path]
        out = dict(record, source_script=label, offset=offset, kind=kind, room_basis=basis, trigger=trigger,
                   call_path=path, guard=guard, conditional=bool(guard), own_room=row.get("room") == room,
                   triggers=[trigger], reached_from=[path])
        if row["kind"] == "verb":
            verb = _verb_of(row, offset, self.verb_names)
            if verb:
                out["verb"] = verb
        if len(call_path) > 1:
            out["call_sites"] = [{key: step[key] for key in ("called_from", "offset", "operation")}
                                 for step in call_path[1:]]
        previous = self.records.get(key)
        if previous is None:
            self.records[key] = out
            return
        triggers = sorted(set(previous["triggers"]) | {trigger}, key=TRIGGERS.index)
        reached = previous["reached_from"] + ([path] if path not in previous["reached_from"]
                                              and len(previous["reached_from"]) < MAX_PATHS_KEPT else [])
        paths = previous.get("paths", 1) + 1
        if len(path) < len(previous["call_path"]):
            previous = self.records[key] = out
        previous.update(triggers=triggers, reached_from=reached, paths=paths)

    def by_room(self):
        callers = defaultdict(list)
        for row in self.game.rows:
            for event in row["events"]:
                if event["kind"] == "call" and event.get("operation") in ("startScript", "chainScript") \
                        and event.get("script") is not None and event.get("text_agrees"):
                    callers[event["script"]].append(f"{row['label']} @{event['offset']}")
        for record in self.records.values():
            root = record["call_path"][0]
            if root.startswith("global "):
                started = callers.get(int(root.split()[1]), [])
                record["root_started_by"] = started[:8] + ([f"... {len(started) - 8} more"] if len(started) > 8 else [])
        rooms = defaultdict(list)
        for (room, label, offset, _), record in sorted(self.records.items(), key=lambda item: (item[0][0], item[0][1],
                                                                                          item[0][2])):
            rooms[room].append(record)
        return rooms


def external_operations(game, rects, room_context, verb_names, room_names, counted_loops=()):
    """Per room: operations that scripts other than its entry script (and the locals that starts)
    make on it, found by walking every script and following its calls (depth 3)."""
    covered = defaultdict(set)
    reached = set()
    for room, context in room_context.items():
        covered[int(room)].add(context["entry_script"])
        for item in context["locals_started"]:
            row = game.locals.get((int(room), item["script"]))
            if row is not None:
                covered[int(room)].add(row["label"])
    walker = Walker(game, rects, covered, verb_names, room_names)
    for record in counted_loops:
        for visit in record.get("visits", ()):
            for flipbook in visit.get("flipbooks", ()):
                if flipbook.get("draws_total", 0) > len(flipbook.get("draws", ())):
                    continue  # only complete unrolls
                for obj, _state, at, _time in flipbook["draws"]:
                    walker.loop_objects.setdefault(record["script"], {}).setdefault(at, set()).add(obj)
    for row in game.rows:
        reached.add(row["label"])
    roots = {"entry": "room_entry", "verb": "verb", "global": "global", "exit": "room_exit", "local": "room_local"}
    for kind in ("entry", "verb", "global", "exit", "local"):
        for row in game.rows:
            if row["kind"] != kind:
                continue
            if kind == "verb":
                entries = sorted({item["chunk_offset"] for item in row.get("verb_entries") or ()})
                ends = entries[1:] + [max(event["offset"] for event in row["events"]) + 1]
                for start, stop in zip(entries, ends):
                    walker.walk(row, "verb", [{"script": row["label"]}], None, {}, (), 0, start=start, stop=stop)
                continue
            walker.walk(row, roots[kind], [{"script": row["label"]}], None, {}, (), 0)
    return walker.by_room(), dict(walker.unattributed)


# -- walk destinations, composition and phases ------------------------------------------------------

def walk_destinations(records, rects, inventory_room):
    """Walk operations in script order: each actor's walks numbered, the last one marked."""
    objects = {item["object"]: item for item in (inventory_room or {}).get("objects", ())}
    by_script = defaultdict(list)
    for record in records:
        script = record.get("source_script") or record.get("script")
        by_script[(script, record.get("via_entry_offset"))].append(record)
    out = []
    for (script, via), items in by_script.items():
        items.sort(key=lambda record: record["offset"])
        marks, counts = {}, Counter()
        walks = []
        for record in items:
            actor = json_key(record.get("actor"))
            if record.get("operation") == "putActor":
                marks[actor] = {"x": record.get("x"), "y": record.get("y"), "offset": record["offset"]}
            if record.get("operation") not in WALKS:
                continue
            counts[actor] += 1
            walk = {"script": script, "offset": record["offset"], "actor": record.get("actor"),
                    **({"via_entry_offset": via} if via is not None else {}),
                    "operation": record["operation"], "order": counts[actor],
                    "guard": record.get("guard", []), "conditional": record.get("conditional")}
            for key in ("x", "y", "object", "target_actor", "distance", "trigger", "call_path"):
                if key in record:
                    walk[key] = record[key]
            if record["operation"] == "walkActorToObject" and isinstance(record.get("object"), int):
                target = objects.get(record["object"])
                if target:
                    walk["object_name"] = target.get("name")
                    walk["object_position"] = target.get("position")
                    if target.get("walk_position"):
                        walk["object_walk_position"] = target["walk_position"]
            if actor in marks:
                walk["starting_mark"] = marks[actor]
            walks.append(walk)
        last = {}
        for walk in walks:
            last[json_key(walk["actor"])] = walk
        for walk in walks:
            walk["last_in_script"] = last[json_key(walk["actor"])] is walk
        out.extend(walks)
    return out


def json_key(value):
    return value if isinstance(value, (int, str)) or value is None else repr(sorted(value.items()))


def composition(object_records):
    """Object operations that place or choose objects from script values (positions or variables)."""
    positioned, variable, variables = [], [], set()
    for record in object_records:
        if record.get("operation") not in ("drawObject", "setState"):
            continue
        guard_vars = [condition.get("variable") or condition.get("probe") for condition in record.get("guard", ())]
        operand_vars = [value["variable"] for key, value in record.items()
                        if key in ("object", "state", "x", "y") and isinstance(value, dict) and value.get("variable")]
        script = record.get("source_script") or record.get("script")
        entry = {"script": script, "offset": record["offset"], "operation": record["operation"],
                 "object": record.get("object")}
        if operand_vars:
            variable.append(dict(entry, variables=operand_vars))
            variables.update(operand_vars)
        x = record.get("x")
        if record["operation"] == "drawObject" and x is not None and x != 255:
            positioned.append(dict(entry, x=x, y=record.get("y"), guard_variables=[name for name in guard_vars if name]))
            variables.update(name for name in guard_vars if name)
    return positioned, variable, sorted(variables, key=_variable_order)


def phase_variables(records):
    """Variables that guard more than one operation of a room, most first."""
    counts, values, tests, names = Counter(), defaultdict(set), defaultdict(set), {}
    for record in records:
        seen = set()
        for condition in record.get("guard", ()):
            name = condition.get("variable")
            if not name or "Local[" in name or name.startswith("random:") or name in seen:
                continue
            seen.add(name)
            counts[name] += 1
            if condition.get("value") is not None:
                values[name].add(condition["value"])
            tests[name].add(condition.get("test"))
            if condition.get("name"):
                names[name] = condition["name"]
    out = []
    for name, count in sorted(counts.items(), key=lambda item: (-item[1], _variable_order(item[0]))):
        if count < 2:
            continue
        entry = {"variable": name, "operations": count, "values": sorted(values[name]),
                 "tests": sorted(test for test in tests[name] if test)}
        if name in names:
            entry["name"] = names[name]
        out.append(entry)
    return out


# -- the whole pass -----------------------------------------------------------------------------------

def annotate(document, rows, version, rects, inventory):
    """Add guards, variable_writers, phase variables, external operations, walk destinations and
    script_composed to an evidence document built by ``object_states.build_evidence``. Returns
    the summary counts."""
    game = Game(rows, version)
    verb_names = document.get("verbs", {})
    room_names = {int(room): value.get("name") for room, value in inventory["rooms"].items()}
    contexts = document.get("room_context", {})
    # A. guards on the room's own operations.
    for room, context in contexts.items():
        entry = context["entry_script"]
        prefixes = {}
        for item in context["locals_started"] + context["globals_started"]:
            item["guard"] = game.guard(entry, item["offset"])
            prefixes[item["offset"]] = game.call_guard(entry, item["offset"])
        for section in ("actors", "object_operations", "sound_starts", "sound_stops"):
            for record in context[section]:
                prefix = prefixes.get(record.get("via_entry_offset"), ()) if "via_entry_offset" in record else ()
                record["guard"] = game.guard(record["script"], record["offset"], prefix)
    for room, value in document.get("entry_states", {}).items():
        for record in value.get("conditional", ()):
            record["guard"] = game.guard(record["script"], record["offset"])
    # B. every other script that changes a room.
    external, unattributed = external_operations(game, rects, contexts, verb_names, room_names,
                                                 document.get("counted_loops", {}).get("scripts", ()))
    for room, records in external.items():
        context = contexts.get(str(room))
        if context is None:
            context = contexts[str(room)] = {"room_name": room_names.get(room), "entry_script": None,
                                             "sound_starts": [], "sound_stops": [], "actors": [],
                                             "object_operations": [], "locals_started": [], "globals_started": [],
                                             "evidence": ALIGNED, "no_entry_script": True}
        context["external"] = records
    for room, context in contexts.items():
        context.setdefault("external", [])
        own = [dict(record, kind="actor") for record in context["actors"]] + \
              [dict(record, kind="object") for record in context["object_operations"]]
        everything = own + context["external"] + context["locals_started"] + context["globals_started"]
        context["phase_variables"] = phase_variables(everything)
        actor_records = [record for record in own + context["external"] if record["kind"] == "actor"]
        context["walk_destinations"] = walk_destinations(actor_records, rects, inventory["rooms"].get(room))
        object_records = [record for record in own + context["external"] if record["kind"] == "object"]
        positioned, variable, variables = composition(object_records)
        # Composed: the scripts place objects at script-given positions (drawObject with a position),
        # so the room's look is assembled by script values. Operations on variable objects alone
        # (flipbooks, loops over object numbers) are reported but do not set the flag.
        context["script_composed"] = bool(positioned)
        if positioned or variable:
            context["composition"] = {"positioned_draws": len(positioned), "variable_object_operations": len(variable),
                                      "variables": variables, "positioned": positioned[:48],
                                      "variable_examples": variable[:12], "evidence": ALIGNED,
                                      "flag_basis": "drawObject with a script-given position"}
    # The variables guards read, and who writes them.
    wanted = set()
    for context in contexts.values():
        for section in ("actors", "object_operations", "sound_starts", "sound_stops", "external",
                        "locals_started", "globals_started"):
            for record in context.get(section, ()):
                wanted.update(condition.get("variable") for condition in record.get("guard", ())
                              if condition.get("variable"))
    wanted = {name for name in wanted if "Local[" not in name and not name.startswith("random:")}
    writers, unresolved_writes = variable_writers(game, wanted, verb_names)
    document["variable_writers"] = writers
    return _summary(contexts, writers, unresolved_writes, unattributed, game, wanted)


def _summary(contexts, writers, unresolved_writes, unattributed, game, wanted):
    status = Counter()
    for context in contexts.values():
        for section in ("actors", "object_operations", "external", "locals_started", "globals_started"):
            for record in context.get(section, ()):
                status[guard_status(record.get("guard"))] += 1
    resolved = status.pop("resolved", 0)
    none = status.pop("none", 0)
    conditions = sum(len(index.conditions) for index in game.guards.values())
    return {
        "operations_unconditional": none,
        "operations_with_resolved_guard": resolved,
        "operations_with_unknown_guard_by_reason": dict(status.most_common()),
        "external_operations": sum(len(context.get("external", ())) for context in contexts.values()),
        "external_operations_per_room": {room: len(context["external"]) for room, context in
                                         sorted(contexts.items(), key=lambda item: int(item[0]))
                                         if context.get("external")},
        "external_unattributed": unattributed,
        "rooms_with_phase_variables": sum(bool(context.get("phase_variables")) for context in contexts.values()),
        "script_composed_rooms": sorted(int(room) for room, context in contexts.items()
                                        if context.get("script_composed")),
        "guard_variables": len(wanted),
        "guard_variables_with_writers": len(writers),
        "variable_writes": sum(len(items) for items in writers.values()),
        "variable_writes_unresolved": unresolved_writes,
        "decoded_condition_instructions": conditions,
        "condition_text_disagreements": sum(index.disagreements() for index in game.guards.values()),
        "compare_text_disagreements": sum(1 for decoded in game.decoded.values() for item in decoded.values()
                                          if item.get("op") == "compare" and not item["verified"]),
    }
