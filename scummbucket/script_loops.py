"""Counted loops: scenery flipbooks that step through object numbers or image states.

Rooms animate scenery with scripts such as MI1 Room 28 local 208::

    Local[1] = Local[0]; drawObject(Local[1]); breakHere; Local[1]++; unless (Local[1] > Local[2]) goto ...

The object-state evidence (``object_states``) only resolves a variable from a constant in the
same straight-line block, so these loops were invisible. This module keeps the instructions
such loops depend on, binds a started script's locals from its caller's arguments, and
unrolls loops whose loop variable, bound and step resolve to numbers.

Instructions (ENGINE-SOURCE BACKED, ScummVM tree ``TOOLS\\ScummVM-MI2-iMUSE-Trace-20261128``):

* ``script_v5.cpp`` ``setupOpcodes``: 0x1A/0x9A ``o5_move``, 0x5A/0xDA ``o5_add``,
  0x3A/0xBA ``o5_subtract``, 0x1B/0x9B ``o5_multiply``, 0x5B/0xDB ``o5_divide``,
  0x46 ``o5_increment``, 0xC6 ``o5_decrement``, 0xAC ``o5_expression`` (stack subops 1 push
  var-or-word, 2 add, 3 sub, 4 mul, 5 div, 6 nested opcode then push VAR_RESULT, 0xFF end),
  0x16/0x96 ``o5_getRandomNr`` (``_rnd.getRandomNumber(max)``: 0..max inclusive),
  0x48/0xC8 ``o5_isEqual``, 0x08/0x88 ``o5_isNotEqual``, 0x78/0xF8 ``o5_isGreater``,
  0x44/0xC4 ``o5_isLess``, 0x38/0xB8 ``o5_isLessEqual``, 0x04/0x84 ``o5_isGreaterEqual``
  (``a = getVar()``, ``b = getVarOrDirectWord(PARAM_1)``, ``jumpRelative(b OP a)``),
  0x28 ``o5_equalZero`` and 0xA8 ``o5_notEqualZero``, 0x18 ``o5_jumpRelative``;
  ``ScummEngine_v5::getResultPos`` and ``ScummEngine::readVar`` (0x2000 marks an indexed
  variable with a second word); ``ScummEngine_v5::jumpRelative`` (signed word, the jump is
  taken when the condition is false); ``getWordVararg`` (all 25 locals zeroed, then the
  arguments); ``o5_startScript`` (``runScript(script, op & 0x20, op & 0x40, data)``: freeze
  resistant, recursive); ``o5_chainScript`` (the current script ends, the chained one gets the
  arguments); ``o5_delayVariable`` (delay = the variable, in jiffies, like ``o5_delay``).
* ``script_v4.cpp``: v4 inherits all of these; 0x0F/0x4F/0x8F/0xCF ``o4_ifState`` and
  0x2F/0x6F/0xAF/0xEF ``o4_ifNotState`` test object state (never resolved here).
* ``script.cpp``: ``runScript`` (``initializeLocals`` with the caller's 25 values; a script
  started without the recursive flag stops a running copy of itself), ``runScriptNested``
  (a started script runs at once, before the caller continues), ``initializeLocals``,
  ``runEntryScript`` (locals zeroed).

Verification is the same rule as ``script_relationships.object_events``: an instruction is used
only at a descumm-verified start, when decoding its bytes consumes exactly the span to the next
start, and when its constants (and its jump target) equal descumm's printed text.

What a run means: one static walk of a script for one binding of its locals. Conditions that
read state the walk cannot know (object states, classes, game flags, engine variables) fork the
walk into both outcomes, each recorded as an assumption. A loop whose own exit test cannot be
decided is not unrolled: it is UNKNOWN with the reason. Nothing here is RUNTIME OBSERVED.
"""

from collections import Counter, defaultdict
from itertools import product
import re

from .script_relationships import signed_numbers, variable_name

MAX_INSTRUCTIONS = 20000   # executed instructions per walk
MAX_DRAWS = 512            # object operations recorded per walk
MAX_PATHS = 16             # walks per script and binding (forks on unknown conditions)
MAX_BINDINGS = 32          # bindings per call site (random arguments are enumerated)
MAX_CHOICE = 64            # largest random value set kept
MAX_DEPTH = 4              # call levels followed from a room's entry script
LOOP_ORIGIN = "counted-loop"
LIMITS = {"instructions_per_walk": MAX_INSTRUCTIONS, "object_operations_per_walk": MAX_DRAWS,
          "walks_per_script_binding": MAX_PATHS, "bindings_per_call": MAX_BINDINGS,
          "values_per_random_set": MAX_CHOICE, "call_depth": MAX_DEPTH}
ENGINE_SOURCE = {
    "tree": "TOOLS/ScummVM-MI2-iMUSE-Trace-20261128",
    "functions": ["script_v5.cpp: setupOpcodes, o5_move, o5_add, o5_subtract, o5_multiply, o5_divide, o5_increment, "
                  "o5_decrement, o5_expression, o5_getRandomNr, o5_isEqual, o5_isNotEqual, o5_isGreater, o5_isLess, "
                  "o5_isLessEqual, o5_isGreaterEqual, o5_equalZero, o5_notEqualZero, o5_jumpRelative, getResultPos, "
                  "jumpRelative, getWordVararg, o5_startScript, o5_chainScript, o5_delayVariable",
                  "script_v4.cpp: ScummEngine_v4::setupOpcodes (inherits the above; o4_ifState, o4_ifNotState)",
                  "script.cpp: runScript, initializeLocals, readVar, runEntryScript",
                  "scumm.cpp: _scummVars allocated with calloc (variables start at 0)"],
}

COMPARES = {  # opcode & 0x7F -> (engine condition on (b, a), name). The jump is taken when it is false.
    0x48: (lambda b, a: b == a, "isEqual"), 0x08: (lambda b, a: b != a, "isNotEqual"),
    0x78: (lambda b, a: b > a, "isGreater"), 0x44: (lambda b, a: b < a, "isLess"),
    0x38: (lambda b, a: b <= a, "isLessEqual"), 0x04: (lambda b, a: b >= a, "isGreaterEqual"),
}
ARITHMETIC = {0x5A: ("add", "+"), 0x3A: ("subtract", "-"), 0x1B: ("multiply", "*"), 0x5B: ("divide", "/")}
_TARGET = re.compile(r"^(?:Local|Var|Bit)\[\d+\]$")
_WRITE_TEXT = re.compile(r"^(?:Exprmode )?(\S+) (?:[-+*/|&]?=|\+\+|--)")


# -- values ---------------------------------------------------------------------------------------

class Unknown:
    """A value the static walk cannot know, with the reason."""

    __slots__ = ("reason",)

    def __init__(self, reason):
        self.reason = reason

    def __repr__(self):
        return f"Unknown({self.reason})"

    def __eq__(self, other):
        return isinstance(other, Unknown) and other.reason == self.reason

    def __hash__(self):
        return hash(("unknown", self.reason))


class Choice:
    """One of several numbers (a getRandomNr result, or a variable every write sets to a constant)."""

    __slots__ = ("values", "source")

    def __init__(self, values, source):
        self.values = frozenset(values)
        self.source = source

    def __repr__(self):
        return f"Choice({describe_values(self.values)}; {self.source})"

    def __eq__(self, other):
        return isinstance(other, Choice) and other.values == self.values and other.source == self.source

    def __hash__(self):
        return hash(("choice", self.values, self.source))


def describe_values(values):
    values = sorted(values)
    if len(values) > 2 and values == list(range(values[0], values[-1] + 1)):
        return f"{values[0]}..{values[-1]}"
    if len(values) > 2:
        steps = {b - a for a, b in zip(values, values[1:])}
        if len(steps) == 1:
            return f"{values[0]}..{values[-1]} step {steps.pop()}"
    return ", ".join(map(str, values))


def choice(values, source):
    values = frozenset(values)
    if len(values) == 1:
        return next(iter(values))
    if len(values) > MAX_CHOICE:
        return Unknown(f"more than {MAX_CHOICE} possible values ({source})")
    return Choice(values, source)


def as_json(value):
    if isinstance(value, int):
        return value
    if isinstance(value, Choice):
        return {"one_of": sorted(value.values), "source": value.source}
    return {"unknown": value.reason}


def apply(op, left, right):
    """Integer arithmetic as the engine does it (C division truncates towards zero)."""
    if isinstance(left, Unknown):
        return left
    if isinstance(right, Unknown):
        return right
    if isinstance(left, Choice) and isinstance(right, Choice):
        return Unknown(f"combines two value sets ({left.source}; {right.source})")

    def one(a, b):
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if b == 0:
            raise ZeroDivisionError
        quotient = abs(a) // abs(b)
        return quotient if (a < 0) == (b < 0) else -quotient

    try:
        if isinstance(left, Choice):
            return choice((one(a, right) for a in left.values), left.source)
        if isinstance(right, Choice):
            return choice((one(left, b) for b in right.values), right.source)
        return one(left, right)
    except ZeroDivisionError:
        return Unknown("division by zero")


def int16(value):
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


# -- decoding -------------------------------------------------------------------------------------

def _var_word(body, cursor, limit):
    """A variable reference (getResultPos / readVar): one word, two when 0x2000 is set.

    With 0x2000 the second word is a constant index (added to the first) or, when it has 0x2000
    itself, a variable whose value is added at run time.
    """
    if cursor + 2 > limit:
        raise ValueError(f"Truncated variable at {cursor:#x}")
    word = int.from_bytes(body[cursor:cursor + 2], "little")
    if not word & 0x2000:
        return {"var": variable_name(word)}, cursor + 2
    if cursor + 4 > limit:
        raise ValueError(f"Truncated indexed variable at {cursor:#x}")
    index = int.from_bytes(body[cursor + 2:cursor + 4], "little")
    if index & 0x2000:
        return {"indexed": True, "base": word, "index": variable_name(index & ~0x2000)}, cursor + 4
    return {"var": variable_name((word + (index & 0xFFF)) & ~0x2000)}, cursor + 4


def _word_operand(body, cursor, limit, variable):
    """getVarOrDirectWord: a variable, or a signed word."""
    if variable:
        return _var_word(body, cursor, limit)
    if cursor + 2 > limit:
        raise ValueError(f"Truncated word at {cursor:#x}")
    return {"const": int.from_bytes(body[cursor:cursor + 2], "little", signed=True)}, cursor + 2


def _byte_operand(body, cursor, limit, variable):
    """getVarOrDirectByte: a variable, or an unsigned byte."""
    if variable:
        return _var_word(body, cursor, limit)
    if cursor + 1 > limit:
        raise ValueError(f"Truncated byte at {cursor:#x}")
    return {"const": body[cursor]}, cursor + 1


def _constants(*operands):
    return [operand["const"] for operand in operands if operand and "const" in operand]


def _name_agrees(printed, operand):
    """A printed plain Local/Var/Bit target must be the decoded one; VAR_ names and indexed
    spellings (``Var[334 + 0]``) are not compared."""
    if _TARGET.match(printed):
        return operand.get("var") == printed
    return True


def _expression(body, cursor, limit):
    """o5_expression subops after the result variable: a stack program, its constants in print order."""
    program = []
    while True:
        if cursor >= limit:
            raise ValueError("Missing expression terminator")
        sub = body[cursor]
        cursor += 1
        if sub == 0xFF:
            return program, cursor
        kind = sub & 0x1F
        if kind == 1:
            operand, cursor = _word_operand(body, cursor, limit, bool(sub & 0x80))
            program.append(("push", operand))
        elif kind in (2, 3, 4, 5):
            program.append(("op", "+-*/"[kind - 2]))
        elif kind == 6:
            if cursor >= limit:
                raise ValueError("Truncated nested opcode")
            nested = body[cursor]
            cursor += 1
            if nested & 0x7F != 0x16:
                raise ValueError(f"nested opcode {nested:#04x} is not decoded (only getRandomNr is)")
            _, cursor = _var_word(body, cursor, limit)
            operand, cursor = _byte_operand(body, cursor, limit, bool(nested & 0x80))
            program.append(("random", operand))
        else:
            program.append(("noop", kind))


_ASSIGN = r"^(.+?) = (.*);$"


def decode(body, offset, limit, opcode, text, version):
    """A variable, arithmetic or jump instruction the loop walk depends on, or None.

    ``verified`` says whether the bytes fill descumm's span and agree with descumm's text.
    An unverified instruction's values are never used: the walk treats its result variable
    (``target``, when it could be read) as unknown, and its jump as an unresolved condition.
    """
    low = opcode & 0x7F
    row = {"offset": offset, "end": limit, "opcode": opcode, "text": text}
    try:
        if low == 0x1A:
            row["op"] = "move"
            row["target"], cursor = _var_word(body, offset + 1, limit)
            row["value"], cursor = _word_operand(body, cursor, limit, bool(opcode & 0x80))
            found = re.match(_ASSIGN, text)
            agrees = bool(found) and _name_agrees(found[1], row["target"]) \
                and signed_numbers(found[2]) == _constants(row["value"])
        elif low in ARITHMETIC:
            row["op"], row["symbol"] = ARITHMETIC[low]
            row["target"], cursor = _var_word(body, offset + 1, limit)
            row["value"], cursor = _word_operand(body, cursor, limit, bool(opcode & 0x80))
            found = re.match(r"^(.+?) " + re.escape(row["symbol"]) + r"= (.*);$", text)
            agrees = bool(found) and _name_agrees(found[1], row["target"]) \
                and signed_numbers(found[2]) == _constants(row["value"])
        elif opcode in (0x46, 0xC6):
            row["op"] = "increment" if opcode == 0x46 else "decrement"
            row["target"], cursor = _var_word(body, offset + 1, limit)
            found = re.match(r"^(.+?)" + re.escape("++" if opcode == 0x46 else "--") + ";$", text)
            agrees = bool(found) and _name_agrees(found[1], row["target"])
        elif opcode == 0xAC:
            row["op"] = "expression"
            row["target"], cursor = _var_word(body, offset + 1, limit)
            row["program"], cursor = _expression(body, cursor, limit)
            found = re.match(r"^Exprmode " + _ASSIGN[1:], text)
            printed = [operand["const"] for step, operand in row["program"]
                       if step in ("push", "random") and "const" in operand]
            agrees = bool(found) and _name_agrees(found[1], row["target"]) and signed_numbers(found[2]) == printed
        elif low == 0x16:
            row["op"] = "random"
            row["target"], cursor = _var_word(body, offset + 1, limit)
            row["value"], cursor = _byte_operand(body, cursor, limit, bool(opcode & 0x80))
            found = re.match(r"^(.+?) = getRandomNr\((.*)\);$", text)
            agrees = bool(found) and _name_agrees(found[1], row["target"]) \
                and signed_numbers(found[2]) == _constants(row["value"])
        elif low in COMPARES or opcode in (0x28, 0xA8):
            row["op"] = "compare"
            row["compare"] = {0x28: "equalZero", 0xA8: "notEqualZero"}.get(opcode) or COMPARES[low][1]
            found = re.match(r"^unless \((.*)\) goto ([0-9A-Fa-f]+);$", text)
            if found:
                row["target"] = int(found[2], 16)  # descumm's; replaced by the decoded target below
            row["var"], cursor = _var_word(body, offset + 1, limit)
            row["value"] = None
            if opcode not in (0x28, 0xA8):
                row["value"], cursor = _word_operand(body, cursor, limit, bool(opcode & 0x80))
            if cursor + 2 > limit:
                raise ValueError("Truncated jump offset")
            decoded_target = cursor + 2 + int.from_bytes(body[cursor:cursor + 2], "little", signed=True)
            cursor += 2
            agrees = bool(found) and row["target"] == decoded_target \
                and signed_numbers(found[1]) == _constants(row["value"])
        elif opcode == 0x18:
            row["op"] = "goto"
            found = re.search(r"goto ([0-9A-Fa-f]+)", text)
            if found:
                row["target"] = int(found[1], 16)
            if offset + 3 > limit:
                raise ValueError("Truncated jump")
            cursor = offset + 3
            agrees = bool(found) and row["target"] == cursor + int.from_bytes(body[offset + 1:offset + 3], "little",
                                                                                 signed=True)
        else:
            return None
        if cursor != limit:
            raise ValueError(f"consumed {cursor - offset} bytes, descumm placed the next instruction "
                             f"{limit - offset} bytes on")
    except ValueError as exc:
        return dict(row, op=row.get("op", "unknown"), verified=False, reason=str(exc))
    return dict(row, verified=agrees, reason=None if agrees else "differs from descumm text")


def written_variable(body, offset, limit, text):
    """The variable an instruction outside ``decode`` writes, read from its result word.

    descumm prints a write as ``X = ...``; ScummVM's result-writing opcodes start with
    getResultPos. Returns (name, trusted): untrusted when the printed Local/Var/Bit name
    differs from the decoded word (the write is then treated as touching every variable).
    """
    found = _WRITE_TEXT.match(text)
    if not found:
        return None
    try:
        target, _ = _var_word(body, offset + 1, limit)
    except ValueError:
        return None, False
    if target.get("indexed") or not _name_agrees(found[1], target):
        return None, False
    return target["var"], True


def instructions(row, version):
    """offset -> decoded loop instruction for one verified script row."""
    body = row["raw"][row["body_start"]:]
    events = row["events"]
    out = {}
    for index, event in enumerate(events):
        limit = events[index + 1]["offset"] if index + 1 < len(events) else len(body)
        decoded = decode(body, event["offset"], limit, event["opcode"], event["text"], version)
        if decoded is None and event["kind"] == "other":
            written = written_variable(body, event["offset"], limit, event["text"])
            if written is not None:
                decoded = {"offset": event["offset"], "end": limit, "opcode": event["opcode"], "text": event["text"],
                           "op": "opaque_write", "variable": written[0], "trusted": written[1], "verified": True}
        if decoded is not None:
            out[event["offset"]] = decoded
    return out


# -- game-wide variable values --------------------------------------------------------------------

def global_constants(rows, decoded_rows):
    """Global variables (Var/Bit) whose every verified write in the game is a constant.

    Used only after a script yields (other scripts may have run) or when no caller value is
    known. A variable also written by any non-constant instruction is left unknown; engine
    variables (printed as VAR_*) are never included.
    """
    values, spoiled, system = defaultdict(set), set(), set()
    for row in rows:
        decoded = decoded_rows.get(row["label"], {})
        for item in decoded.values():
            name = item.get("target", {}).get("var") if isinstance(item.get("target"), dict) else item.get("variable")
            printed = item["text"].replace("Exprmode ", "").split(" ", 1)[0]
            if item["op"] == "compare" and item["var"].get("var") and item["text"].startswith("unless (VAR_"):
                system.add(item["var"]["var"])
            if item["op"] == "opaque_write" and not item.get("trusted"):
                continue  # counted as touching everything below
            if name is None or name.startswith("Local"):
                continue
            if printed.startswith("VAR_"):
                system.add(name)
            if item["op"] == "move" and item["verified"] and "const" in item["value"]:
                values[name].add(item["value"]["const"])
            elif item["op"] == "expression" and item["verified"] and all(
                    step != "random" and (step != "push" or "const" in operand) for step, operand in item["program"]):
                result = run_program(item["program"], lambda operand: operand.get("const", Unknown("variable")))
                if isinstance(result, int):
                    values[name].add(result)
                else:
                    spoiled.add(name)
            else:
                spoiled.add(name)
    # Variables start at 0 (ScummEngine allocates _scummVars and _bitVars zeroed), so 0 is always possible.
    return {name: frozenset(found | {0}) for name, found in values.items() if name not in spoiled and name not in system}


def run_program(program, value_of):
    """Evaluate an o5_expression stack program; ``value_of`` gives a pushed operand's value."""
    stack = []
    for step, operand in program:
        if step == "push":
            stack.append(value_of(operand))
        elif step == "random":
            stack.append(random_value(operand, value_of))
        elif step == "op":
            if len(stack) < 2:
                return Unknown("expression stack underflow")
            right, left = stack.pop(), stack.pop()
            stack.append(apply(operand, left, right))
    return stack[-1] if stack else Unknown("empty expression")


def random_value(operand, value_of):
    """o5_getRandomNr: 0..max inclusive."""
    top = value_of(operand)
    if isinstance(top, Unknown):
        return Unknown(f"random number with an unresolved maximum ({top.reason})")
    tops = top.values if isinstance(top, Choice) else {top}
    return choice(range(0, max(tops) + 1), f"getRandomNr({describe_values(tops)})")


# -- the walk -------------------------------------------------------------------------------------

def static_loops(events):
    """(target, back-edge offset) for every backward jump, innermost first."""
    loops = {(event["target"], event["offset"]) for event in events
             if event.get("operation") == "goto" and event["target"] <= event["offset"]}
    return sorted(loops, key=lambda loop: (loop[1] - loop[0], loop[0]))


class Walk:
    """One path through a script for one binding."""

    def __init__(self, pc, values, fresh, assumptions=()):
        self.pc = pc
        self.values = dict(values)
        self.fresh = set(fresh)       # globals whose value is this walk's own (no yield since)
        self.held, self.held_used = {}, set()  # globals known before a yield (used only as an assumption)
        self.assumptions = list(assumptions)
        self.elapsed = {"frames": 0, "jiffies": 0, "variable_delays": 0, "waits": []}
        self.draws = []
        self.random_draws = []  # drawObject of a random one of several objects (MI1 Room 28 fire)
        self.unresolved = []
        self.unverified = []
        self.calls = []
        self.back_edges = Counter()
        self.exits = Counter()
        self.seen = {}
        self.cycle = None
        self.stop = None
        self.executed = 0

    def fork(self, pc, assumption):
        other = Walk(pc, self.values, self.fresh, self.assumptions + [assumption])
        other.elapsed = {key: (list(value) if key == "waits" else value) for key, value in self.elapsed.items()}
        other.draws, other.unresolved, other.calls = list(self.draws), list(self.unresolved), list(self.calls)
        other.random_draws = list(self.random_draws)
        other.unverified = list(self.unverified)
        other.back_edges, other.exits = Counter(self.back_edges), Counter(self.exits)
        other.seen, other.executed = dict(self.seen), self.executed
        other.held, other.held_used = dict(self.held), set(self.held_used)
        return other

    def at(self):
        return {key: (list(value) if key == "waits" else value) for key, value in self.elapsed.items()}


class Context:
    """What a walk may assume about variables it has not written."""

    def __init__(self, globals_, locals_unknown=None):
        self.globals = globals_
        self.locals_unknown = locals_unknown  # reason, or None when unbound locals are zero


def walk_script(row, decoded, version, bindings, inherited, context, start=None):
    """Every walk of one script for one binding, from ``start`` (default: the first instruction)."""
    events = row["events"]
    order = [event["offset"] for event in events]
    position = {offset: index for index, offset in enumerate(order)}
    by_offset = {event["offset"]: event for event in events}
    values = dict(bindings)
    values.update(inherited)
    pending = [Walk(start if start is not None else (order[0] if order else 0), values, set(inherited))]
    done = []
    while pending:
        walk = pending.pop()
        _run(walk, row, decoded, by_offset, order, position, context, pending, len(done) + len(pending))
        done.append(walk)
    return done


def _read(walk, context, name):
    if name in walk.values and (name.startswith("Local") or name in walk.fresh):
        return walk.values[name]
    if name in walk.held:
        if name not in walk.held_used:
            walk.held_used.add(name)
            walk.assumptions.append({"variable": name, "value": as_json(walk.held[name]),
                                     "assumption": "no other script changes it while this script waits"})
        return walk.held[name]
    if name.startswith("Local"):
        return Unknown(context.locals_unknown) if context.locals_unknown else 0
    if name in context.globals:
        return choice(context.globals[name], f"{name}: 0 at game start or a constant every write in the game sets")
    return Unknown(f"{name} is set outside this script")


def _write(walk, name, value):
    walk.values[name] = value
    if not name.startswith("Local"):
        walk.fresh.add(name)
        walk.held.pop(name, None)


def _operand_value(walk, context, operand):
    """Value of an object/call operand as script_relationships decodes it."""
    if operand is None:
        return Unknown("no operand")
    mode = operand.get("mode")
    if mode in ("constant", "implied", "resolved_variable"):
        return operand["value"]
    if operand.get("indexed") or not operand.get("variable"):
        return Unknown("indexed variable")
    return _read(walk, context, operand["variable"])


def _ref_name(walk, context, ref):
    """Variable name of a decoded reference, resolving a run-time index when its value is known."""
    if "var" in ref:
        return ref["var"]
    index = _read(walk, context, ref["index"])
    if isinstance(index, int):
        return variable_name((ref["base"] + index) & ~0x2000 & 0xFFFF)
    return Unknown(f"variable indexed by {ref['index']}" + (f" ({index.reason})" if isinstance(index, Unknown) else
                                                           f" (one of {describe_values(index.values)})"))


def _ref(walk, context, ref):
    """Value of a decoded operand: a constant or a (possibly indexed) variable."""
    if "const" in ref:
        return ref["const"]
    name = _ref_name(walk, context, ref)
    return name if isinstance(name, Unknown) else _read(walk, context, name)


def _yield(walk):
    """Other scripts may run now: globals this walk knew are only held under a recorded assumption."""
    walk.held.update({name: walk.values[name] for name in walk.fresh if name in walk.values})
    walk.fresh = set()


def _evaluate(item, walk, context):
    op = item["op"]
    value_of = lambda ref: _ref(walk, context, ref)  # noqa: E731
    if op == "move":
        return value_of(item["value"])
    if op in ("add", "subtract", "multiply", "divide"):
        return apply(item["symbol"], value_of(item["target"]), value_of(item["value"]))
    if op == "increment":
        return apply("+", value_of(item["target"]), 1)
    if op == "decrement":
        return apply("-", value_of(item["target"]), 1)
    if op == "expression":
        return run_program(item["program"], value_of)
    if op == "random":
        return random_value(item["value"], value_of)
    raise ValueError(op)


def _condition(item, walk, context):
    """True/False when the jump is (not) taken, or an Unknown with the reason."""
    a = _ref(walk, context, item["var"])
    if item["compare"] in ("equalZero", "notEqualZero"):
        test = (lambda b, x: x == 0) if item["compare"] == "equalZero" else (lambda b, x: x != 0)
        b = 0
    else:
        test = COMPARES[item["opcode"] & 0x7F][0]
        b = _ref(walk, context, item["value"])
    for side in (a, b):
        if isinstance(side, Unknown):
            return side
    if isinstance(a, Choice) and isinstance(b, Choice):
        return Unknown(f"compares two value sets ({a.source}; {b.source})")
    pairs = product(a.values if isinstance(a, Choice) else (a,), b.values if isinstance(b, Choice) else (b,))
    outcomes = {not test(int16(y), int16(x)) for x, y in pairs}
    if len(outcomes) == 1:
        return outcomes.pop()
    source = a.source if isinstance(a, Choice) else b.source
    return Unknown(f"depends on a value set ({source})")


WRITES = ("move", "add", "subtract", "multiply", "divide", "increment", "decrement", "expression", "random")


def _forget_all(walk, reason):
    walk.values = {key: Unknown(reason) for key in walk.values}
    walk.fresh = {key for key in walk.values if not key.startswith("Local")}
    walk.held = {}


def _run(walk, row, decoded, by_offset, order, position, context, pending, walks_so_far):
    while walk.stop is None:
        if walk.pc not in position:
            walk.stop = {"reason": "end of script" if walk.pc >= (order[-1] if order else 0) else
                         f"jump to {walk.pc:#x}, not an instruction start"}
            break
        if walk.executed >= MAX_INSTRUCTIONS:
            walk.stop = {"reason": f"unrolling bound: {MAX_INSTRUCTIONS} instructions", "bound": True}
            break
        if len(walk.draws) >= MAX_DRAWS:
            walk.stop = {"reason": f"unrolling bound: {MAX_DRAWS} object operations", "bound": True}
            break
        walk.executed += 1
        offset = walk.pc
        event = by_offset[offset]
        index = position[offset]
        following = order[index + 1] if index + 1 < len(order) else offset + 1
        item = decoded.get(offset)
        kind = event["kind"]
        if item is not None and not item["verified"] and item["op"] in WRITES:
            # Bytes or text disagree: the value is never used, the variable it writes becomes unknown.
            reason = f"instruction at {offset:#x} not verified ({item['reason']})"
            walk.unverified.append({"offset": offset, "text": item["text"], "reason": item["reason"]})
            target = item.get("target")
            name = _ref_name(walk, context, target) if target else Unknown("no target")
            if isinstance(name, Unknown):
                _forget_all(walk, reason)
            else:
                _write(walk, name, Unknown(reason))
            walk.pc = following
            continue
        if item is not None and item["op"] in WRITES:
            name = _ref_name(walk, context, item["target"])
            if isinstance(name, Unknown):
                _forget_all(walk, f"write to an unresolved indexed variable at {offset:#x}")
            else:
                _write(walk, name, _evaluate(item, walk, context))
            walk.pc = following
            continue
        if item is not None and item["op"] == "opaque_write":
            if item["trusted"]:
                _write(walk, item["variable"], Unknown(f"{event['text'].rstrip(';')}"))
            else:
                _forget_all(walk, f"write at {offset:#x} with an undecoded target")
            walk.pc = following
            continue
        unverified_jump = item is not None and item["op"] in ("compare", "goto") and not item["verified"] \
            and item.get("target") is not None
        undecoded_test = item is None and kind == "control" and event.get("operation") == "goto" \
            and event["text"].startswith("unless")
        if undecoded_test or unverified_jump or (item is not None and item["op"] in ("compare", "goto")
                                                 and item["verified"]):
            if undecoded_test:
                target = event["target"]
                jump = Unknown(f"condition not evaluated ({event['text'].split(' goto')[0]})")
            elif unverified_jump:
                target = item["target"]
                walk.unverified.append({"offset": offset, "text": item["text"], "reason": item["reason"]})
                jump = Unknown(f"jump at {offset:#x} not verified ({item['reason']})")
            else:
                target = item["target"]
                jump = True if item["op"] == "goto" else _condition(item, walk, context)
            backward = target <= offset
            if isinstance(jump, Unknown):
                if backward and _waiting_loop(by_offset, decoded, target, offset):
                    # A polling loop (yield, read engine state, test): its length is not known statically.
                    walk.assumptions.append({"offset": offset, "condition": event["text"], "reason": jump.reason,
                                             "jump": "not_taken", "wait_loop": [target, offset]})
                    walk.elapsed["waits"].append("loop")
                    walk.pc = following
                    continue
                if backward:
                    walk.stop = {"reason": f"loop exit test at {offset:#x} is not resolved: {jump.reason}",
                                 "offset": offset, "loop": [target, offset]}
                    break
                assumption = {"offset": offset, "condition": event["text"], "reason": jump.reason}
                if walks_so_far + len(pending) + 1 >= MAX_PATHS:
                    # Walk bound reached: only the fall-through is followed from here, and that is recorded.
                    walk.assumptions.append(dict(assumption, jump="not_taken",
                                                 bound=f"more than {MAX_PATHS} walks; the jump was not followed"))
                    walk.pc = following
                    continue
                pending.append(walk.fork(target, dict(assumption, jump="taken")))
                walk.assumptions.append(dict(assumption, jump="not_taken"))
                walk.pc = following
                continue
            if jump:
                if backward:
                    walk.back_edges[(target, offset)] += 1
                    key = (target, _snapshot(walk))
                    if key in walk.seen:
                        start = walk.seen[key]
                        walk.cycle = {"loop": [target, offset], "from_draw": start["draws"], "from_at": start["at"],
                                      "to_at": walk.at()}
                        walk.stop = {"reason": "repeats (the same state returns at the loop start)", "cycle": True}
                        break
                    walk.seen[key] = {"draws": len(walk.draws), "at": walk.at()}
                walk.pc = target
            else:
                if backward:
                    walk.exits[(target, offset)] += 1
                walk.pc = following
            continue
        if item is None and kind == "control" and event.get("operation") == "goto":
            walk.stop = {"reason": f"jump at {offset:#x} is not decoded ({event['text']})", "offset": offset}
            break
        if kind == "control":  # stopObjectCode
            walk.stop = {"reason": "stopObjectCode"}
            break
        if kind == "timing":
            if event["operation"] == "breakHere":
                walk.elapsed["frames"] += 1
            elif event["operation"] == "delay":
                walk.elapsed["jiffies"] += event["jiffies"]
            elif event["operation"] == "delayVariable":
                value = _read(walk, context, event["variable"]) if event.get("variable") else Unknown("indexed variable")
                if isinstance(value, int):
                    walk.elapsed["jiffies"] += value
                else:
                    walk.elapsed["variable_delays"] += 1
            else:
                walk.elapsed["waits"].append(event["wait"])
            _yield(walk)
            walk.pc = following
            continue
        if kind == "object":
            _object(walk, row, event, context)
            walk.pc = following
            continue
        if kind == "call":
            _call(walk, event, context)
            if event["operation"] == "chainScript":
                walk.stop = {"reason": "chainScript ends this script"}
                break
            walk.pc = following
            continue
        if kind == "script" and event.get("operation") == "stopScript":
            operand = event.get("operands", {}).get("script")
            if operand and operand.get("mode") == "constant" and operand["value"] == 0:
                walk.stop = {"reason": "stopScript(0) ends this script"}
                break
        walk.pc = following


def _waiting_loop(by_offset, decoded, target, back):
    """A backward jump whose body only yields and reads state it cannot know (``breakHere;
    VAR_RESULT = isScriptRunning(n); unless (!VAR_RESULT) goto ...``): no object operation, no
    call and no decoded variable arithmetic."""
    body = [event for offset, event in by_offset.items() if target <= offset <= back]
    if not any(event["kind"] == "timing" for event in body):
        return False
    for event in body:
        if event["kind"] in ("object", "call"):
            return False
        item = decoded.get(event["offset"])
        if item is not None and item["op"] in WRITES:
            return False
    return True


def _snapshot(walk):
    return tuple(sorted((name, value if isinstance(value, int) else repr(value)) for name, value in walk.values.items()))


def _object(walk, row, event, context):
    if event["operation"] not in ("drawObject", "setState"):
        return
    if not event.get("text_agrees"):
        walk.unresolved.append({"offset": event["offset"], "operation": event["operation"],
                                "reason": "operands differ from descumm text"})
        return
    operands = event["operands"]
    obj = _operand_value(walk, context, operands["object"])
    state = _operand_value(walk, context, operands.get("state"))
    position = {}
    for axis in ("x", "y"):
        if axis in operands:
            position[axis] = _operand_value(walk, context, operands[axis])
    for name, value in (("object", obj), ("state", state), *position.items()):
        if isinstance(value, Unknown):
            walk.unresolved.append({"offset": event["offset"], "operation": event["operation"],
                                    "reason": f"{name} unresolved: {value.reason}"})
            return
        if isinstance(value, Choice):
            walk.unresolved.append({"offset": event["offset"], "operation": event["operation"],
                                    "reason": f"{name} is one of {describe_values(value.values)} ({value.source})"})
            if name == "object" and event["operation"] == "drawObject" and value.source.startswith("getRandomNr") and all(
                    value == 255 for value in position.values()):  # 255, 255: draw where it is stored
                walk.random_draws.append({"offset": event["offset"], "objects": sorted(value.values),
                                          "source": value.source, "at": walk.at()})
            return
    variable = any(operands[key].get("mode") == "variable" for key in ("object", "state") if key in operands)
    walk.draws.append({"offset": event["offset"], "operation": event["operation"], "object": obj, "state": state,
                       "position": [position["x"], position["y"]] if position else None,
                       "variable_operand": variable, "at": walk.at()})


def _call(walk, event, context):
    record = {"offset": event["offset"], "operation": event["operation"], "opcode": event["opcode"]}
    if not event.get("text_agrees") or event.get("decode_error"):
        record["unresolved"] = event.get("decode_error") or "operands differ from descumm text"
        walk.calls.append(record)
        return
    if event["operation"] == "startObject":
        record.update(object=event.get("object"), verb=event.get("verb"))
        walk.calls.append(record)
        return
    script = event.get("script")
    if script is None:
        operand = event.get("operands", {}).get("script_operand")
        value = _operand_value(walk, context, operand) if operand else Unknown("no script operand")
        script = value if isinstance(value, int) else None
        if script is None:
            record["unresolved"] = f"script number: {value!r}"
    record["script"] = script
    record["args"] = [_operand_value(walk, context, arg) for arg in event.get("args", ())]
    # Which caller variables are passed, and the unevaluated branches the call sits under, so a
    # reader can decide a branch later (MI1 Room 28 local 210: classOfIs picks 209 or 208).
    record["argument_names"] = [arg.get("variable") if isinstance(arg, dict) and arg.get("mode") == "variable"
                                else None for arg in event.get("args", ())]
    latest = {}
    for item in walk.assumptions:  # a loop can pass the same test again: the latest pass is the one in force
        if not item.get("wait_loop") and "condition" in item:
            latest[item["offset"]] = {"offset": item["offset"], "condition": item["condition"], "jump": item["jump"]}
    record["under"] = [latest[offset] for offset in sorted(latest)]
    record["freeze_resistant"] = bool(event["opcode"] & 0x20) if event["operation"] == "startScript" else None
    record["recursive"] = bool(event["opcode"] & 0x40) if event["operation"] == "startScript" else None
    record["globals"] = {name: walk.values[name] for name in walk.fresh if name in walk.values}
    walk.calls.append(record)


def call_bindings(args):
    """Local[n] bindings for one call: random arguments are enumerated (bounded)."""
    options = []
    for value in args:
        options.append(sorted(value.values) if isinstance(value, Choice) else [value])
    total = 1
    for option in options:
        total *= len(option)
    if total > MAX_BINDINGS:
        return None, f"{total} argument combinations (more than {MAX_BINDINGS})"
    out = []
    for combination in product(*options) if options else [()]:
        binding = {f"Local[{index}]": value for index, value in enumerate(combination)}
        sources = {f"Local[{index}]": args[index].source for index in range(len(args)) if isinstance(args[index], Choice)}
        out.append((binding, sources))
    return out, None


# -- results --------------------------------------------------------------------------------------

def object_loops(events, decoded):
    """Static loops whose body contains an object operation (setState/drawObject)."""
    found = []
    for target, back in static_loops(events):
        body = [event for event in events if target <= event["offset"] <= back]
        objects = [event for event in body if event["kind"] == "object" and event["operation"] in ("drawObject", "setState")]
        if not objects:
            continue
        variable = any(any(operand.get("mode") == "variable" for key, operand in event["operands"].items()
                           if key in ("object", "state")) for event in objects)
        timed = any(event["kind"] == "timing" for event in body)
        found.append({"loop": [target, back], "object_offsets": [event["offset"] for event in objects],
                      "variable_operand": variable, "timed": timed,
                      "instructions": [{"offset": item["offset"], "end": item["end"], "op": item["op"], "text": item["text"],
                                        "verified": item["verified"]}
                                       for offset, item in sorted(decoded.items()) if target <= offset <= back]})
    return found


def classify_loops(loops, walks):
    """Per loop: resolved (unrolled in every walk that reached it) or UNKNOWN with reasons."""
    out = []
    for loop in loops:
        span = tuple(loop["loop"])
        reasons, iterations, reached = Counter(), [], 0
        target, back = span
        for walk in walks:
            inside = [draw for draw in walk.draws if target <= draw["offset"] <= back]
            touched = walk.back_edges[span] or walk.exits[span] or inside
            stop_offset = walk.stop.get("offset") if walk.stop else None
            stopped_inside = stop_offset is not None and target <= stop_offset <= back
            for item in walk.unresolved:
                if target <= item["offset"] <= back:
                    reasons[f"{item['operation']} at {item['offset']:#x}: {item['reason']}"] += 1
                    touched = True
            if stopped_inside:
                reasons[walk.stop["reason"]] += 1
                touched = True
            elif touched and walk.stop and walk.stop.get("bound"):
                reasons[walk.stop["reason"]] += 1
            if touched:
                reached += 1
                iterations.append(walk.back_edges[span] + (1 if walk.exits[span] or walk.cycle else 0))
        if not reached:
            stops = Counter(walk.stop["reason"] for walk in walks if walk.stop)
            reasons.update({f"not reached: {reason}": count for reason, count in stops.items()})
        status = "resolved" if reached and not reasons else "UNKNOWN"
        out.append(dict({key: value for key, value in loop.items() if key != "instructions"},
                        status=status, walks_reaching=reached,
                        iterations=sorted(set(iterations)), reasons=[{"reason": reason, "walks": count}
                                                                     for reason, count in reasons.most_common()]))
    return out


def walk_sequences(walk, loops, rects, room, script, call_path, binding, sources):
    """Per-object sequences (existing step shape) from one walk's resolved draws inside resolved loops."""
    from .object_states import assignments, object_room, ENTRY_LABEL

    resolved = [tuple(loop["loop"]) for loop in loops if loop["status"] == "resolved"]
    if not walk.draws or not any(walk.back_edges[span] for span in resolved):
        return []
    draws = walk.draws
    repeats, lead_in = False, 0
    end = walk.at()
    if walk.cycle and walk.cycle["from_draw"] < len(draws):
        # The walk returned to an earlier state: the draws since then repeat for ever. A lead-in
        # before that state (a first pass in another phase, or a one-time start) is counted, not kept.
        start = walk.cycle["from_draw"]
        lead_in = 0 if _same_pattern(draws[:start], draws[start:]) else start
        base = walk.cycle["from_at"]
        draws = [dict(draw, at=_minus(draw["at"], base)) for draw in draws[start:]]
        end, repeats = _minus(walk.cycle["to_at"], base), True
    timeline = defaultdict(list)
    for draw in draws:
        operands = {"object": {"mode": "resolved_variable", "value": draw["object"]},
                    "state": {"mode": "resolved_variable", "value": draw["state"]}}
        if draw["position"] is not None:
            operands["x"] = {"mode": "resolved_variable", "value": draw["position"][0]}
            operands["y"] = {"mode": "resolved_variable", "value": draw["position"][1]}
        event = {"operation": draw["operation"], "operands": operands}
        for obj, state, how in assignments(event, rects, room):
            timeline[obj].append({"state": state, "how": "counted_loop" if how != "peer_reset" else how,
                                  "offset": draw["offset"], "at": draw["at"]})
    found = []
    for obj, steps in timeline.items():
        states = [step["state"] for step in steps]
        first, last = steps[0]["at"], steps[-1]["at"]
        timed = (last["frames"] > first["frames"] or last["jiffies"] > first["jiffies"]
                 or last["variable_delays"] > first["variable_delays"] or len(last["waits"]) > len(first["waits"]))
        if len(steps) < 2 or len(set(states)) < 2 or not timed:
            continue
        found.append({"object": obj, "room": object_room(rects, obj, room), "script": script,
                      "block": [min(span[0] for span in resolved), max(span[1] for span in resolved)],
                      "repeats": repeats, "steps": steps, "block_end": end, "evidence": ENTRY_LABEL,
                      "origin": LOOP_ORIGIN, "call_path": call_path,
                      "binding": {name: as_json(value) for name, value in binding.items()},
                      "binding_sources": sources, "assumptions": _capped(walk.assumptions),
                      **({"lead_in_operations": lead_in} if lead_in else {})})
    return found


def _minus(at, base):
    return {"frames": at["frames"] - base["frames"], "jiffies": at["jiffies"] - base["jiffies"],
            "variable_delays": at["variable_delays"] - base["variable_delays"],
            "waits": list(at["waits"][len(base["waits"]):])}


def _same_pattern(prefix, cycle):
    def shape(draws):
        if not draws:
            return []
        base = draws[0]["at"]
        return [(draw["object"], draw["state"], draw["offset"], tuple(sorted(_minus(draw["at"], base).items(),
                                                                              key=lambda item: item[0])).__repr__())
                for draw in draws]
    return shape(prefix) == shape(cycle)


def block_start(events, offset):
    """Start of the straight-line block holding ``offset``: the latest jump target, instruction after a
    jump or stop, or script start at or before it."""
    starts = {events[0]["offset"]} if events else set()
    for index, event in enumerate(events):
        if event.get("operation") == "goto":
            starts.add(event["target"])
        if event["kind"] == "control" and index + 1 < len(events):
            starts.add(events[index + 1]["offset"])
    return max(start for start in starts if start <= offset)


def analyse(rows, rects, version):
    """Counted-loop evidence for a disassembled game.

    Walks start at every room entry script and every object verb handler, and follow the room
    scripts and global scripts they start (per call site, with the arguments bound). A loop no
    walk reaches is then walked from the start of its own block with unknown locals.

    Returns (sequences in the existing step shape, per-script loop records, summary).
    """
    from .object_states import step_times

    verified = [row for row in rows if row.get("status") == "verified" and row["events"]]
    decoded = {row["label"]: instructions(row, version) for row in verified}
    context_globals = global_constants(verified, decoded)
    locals_by = {(row["room"], row.get("id")): row for row in verified if row["kind"] == "local"}
    globals_by = {row.get("id"): row for row in verified if row["kind"] == "global"}
    loops_by = {row["label"]: object_loops(row["events"], decoded[row["label"]]) for row in verified}
    records, sequences, memo = {}, [], {}

    def visit(row, room, call_path, binding, sources, inherited, locals_unknown, depth, start=None):
        key = (row["label"], start, tuple(sorted((k, repr(v)) for k, v in binding.items())),
               tuple(sorted((k, repr(v)) for k, v in inherited.items())), room, locals_unknown)
        if key in memo:
            if memo[key] is not None:  # same script, binding and inherited values reached another way
                memo[key].setdefault("also_reached", []).append({"call_path": call_path, "binding_sources": sources})
            return
        memo[key] = None
        context = Context(context_globals, locals_unknown)
        walks = walk_script(row, decoded[row["label"]], version, binding, inherited, context, start)
        loops = classify_loops(loops_by[row["label"]], walks)
        if loops:
            record = records.setdefault(row["label"], {"script": row["label"], "kind": row["kind"],
                                                       "room": row.get("room"), "loops": loops_by[row["label"]],
                                                       "visits": []})
            memo[key] = {
                "room": room, "call_path": call_path,
                "binding": {name: as_json(value) for name, value in binding.items()}, "binding_sources": sources,
                "inherited": {name: as_json(value) for name, value in inherited.items()},
                "walks": len(walks), "loops": loops,
                "stops": dict(Counter(walk.stop["reason"] for walk in walks if walk.stop)),
                "unverified": _unique(item for walk in walks for item in walk.unverified),
                "flipbooks": [_flipbook(walk) for walk in walks if walk.draws and any(walk.back_edges.values())][:4],
                "random_draws": _random_draws(walks)}
            record["visits"].append(memo[key])
            for walk in walks:
                sequences.extend(walk_sequences(walk, loops, rects, room, row["label"], call_path, binding, sources))
        if depth >= MAX_DEPTH:
            return
        spans = static_loops(row["events"])
        for walk in walks:
            for call in walk.calls:
                script = call.get("script")
                if call["operation"] == "startObject" or script is None or "unresolved" in call:
                    continue
                if row["kind"] == "global":
                    continue  # calls inside global scripts are not followed
                child = locals_by.get((row.get("room"), script)) or globals_by.get(script)
                if child is None:
                    continue
                options, problem = call_bindings(call["args"])
                path = call_path + [{"script": child["label"], "called_from": row["label"], "offset": call["offset"],
                                     "operation": call["operation"], "recursive": call["recursive"],
                                     "call_in_loop": any(target <= call["offset"] <= back for target, back in spans),
                                     "argument_names": call.get("argument_names", []),
                                     "under": call.get("under", [])}]
                if options is None:
                    path[-1]["binding_problem"] = problem
                    options = [({f"Local[{index}]": Unknown(f"argument {index}: {problem}")
                                 for index in range(len(call["args"]))}, {})]
                for child_binding, child_sources in options:
                    visit(child, room, path, child_binding, child_sources, call["globals"], None, depth + 1)

    # Room entry scripts (ScummEngine::runEntryScript zeroes the locals).
    for row in verified:
        if row["kind"] == "entry":
            visit(row, row["room"], [{"script": row["label"]}], {}, {}, {}, None, 0)
    # Object verb handlers: callers of room scripts with constant arguments. Their own locals are unknown.
    for row in verified:
        if row["kind"] != "verb":
            continue
        for entry in sorted({entry["chunk_offset"] for entry in row.get("verb_entries") or ()}):
            verbs = [item["verb"] for item in row["verb_entries"] if item["chunk_offset"] == entry]
            visit(row, row["room"], [{"script": row["label"], "verbs": verbs, "entry": entry}], {}, {}, {},
                  "object verb handler: locals depend on how the sentence started it", 0, entry)
    # Loops no walk reached: walk the script from its start with unknown arguments, then each loop
    # still unreached from the block just before it.
    def reached(row):
        return {tuple(loop["loop"]) for record in records.get(row["label"], {}).get("visits", ())
                for loop in record["loops"] if loop["walks_reaching"]}

    for row in verified:
        if row["kind"] == "verb" or not loops_by[row["label"]]:
            continue
        if {tuple(loop["loop"]) for loop in loops_by[row["label"]]} <= reached(row):
            continue
        unknown = None if row["kind"] in ("entry", "exit") else "caller and arguments unknown (walked on its own)"
        visit(row, row.get("room"), [{"script": row["label"], "standalone": True}], {}, {}, {}, unknown, MAX_DEPTH)
        for loop in loops_by[row["label"]]:
            if tuple(loop["loop"]) in reached(row):
                continue
            starts = [block_start(row["events"], loop["loop"][0])]
            before = [event["offset"] for event in row["events"] if event["offset"] < starts[0]]
            if before:
                starts.insert(0, block_start(row["events"], before[-1]))
            for start in starts:
                visit(row, row.get("room"), [{"script": row["label"], "standalone": True, "started_at": start}],
                      {}, {}, {}, "not followed from the script start: earlier locals unknown", MAX_DEPTH, start)
                if tuple(loop["loop"]) in reached(row):
                    break

    sequences = _dedupe(sequences)
    for run in sequences:
        times, run["timing_evidence"] = step_times(run["steps"] + [{"at": run["block_end"]}])
        run["times_ms"], run["block_ms"] = times[:-1], times[-1]
    summary = _summary(records, sequences)
    return sequences, [records[label] for label in sorted(records)], summary


def _random_draws(walks):
    """Random-object draws inside a loop that repeats: a flipbook whose next piece the game picks at
    random each pass (MI1 Room 28 local 200: drawObject(325 + getRandomNr(2)); breakHere). The pass
    length comes from the loop's own timing; the order is the game's random choice (not modelled)."""
    from .object_states import step_times

    found = {}
    for walk in walks:
        if not walk.cycle:
            continue
        target, back = walk.cycle["loop"]
        for draw in walk.random_draws:
            if not target <= draw["offset"] <= back or draw["offset"] in found:
                continue
            times, evidence = step_times([{"at": walk.cycle["from_at"]}, {"at": walk.cycle["to_at"]}])
            found[draw["offset"]] = {"offset": draw["offset"], "objects": draw["objects"], "source": draw["source"],
                                     "loop": [target, back], "period_ms": times[-1], "timing_evidence": evidence}
    return [found[offset] for offset in sorted(found)]


def _unique(items):
    seen, out = set(), []
    for item in items:
        key = (item["offset"], item["reason"])
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _compact_at(at):
    """[frames, jiffies, variable delays, waits] since the walk started."""
    return [at["frames"], at["jiffies"], at["variable_delays"], len(at["waits"])]


def _capped(items, limit=12):
    return list(items[:limit]) + ([{"more": len(items) - limit}] if len(items) > limit else [])


def _flipbook(walk):
    """One walk's object operations in order (at most 48), for reading; ``at`` is _compact_at."""
    cycle = None
    if walk.cycle:
        cycle = {"loop": walk.cycle["loop"], "from_draw": walk.cycle["from_draw"],
                 "from_at": _compact_at(walk.cycle["from_at"]), "to_at": _compact_at(walk.cycle["to_at"])}
    return {"draws": [[draw["object"], draw["state"], draw["offset"], _compact_at(draw["at"])] for draw in walk.draws[:48]],
            "draws_total": len(walk.draws), "repeats": walk.cycle is not None, "cycle": cycle,
            "assumptions": _capped(walk.assumptions), "stop": walk.stop}


def _dedupe(sequences):
    out, index = [], {}
    for run in sequences:
        key = (run["object"], run["room"], run["script"], run["repeats"],
               tuple((step["state"], step["offset"], repr(step["at"])) for step in run["steps"]), repr(run["block_end"]))
        if key in index:
            index[key]["also_via"] = index[key].get("also_via", 0) + 1
            continue
        index[key] = run
        out.append(run)
    return out


def _summary(records, sequences):
    loops = [loop for record in records.values() for visit in record["visits"] for loop in visit["loops"]]
    per_loop = {}
    for record in records.values():
        for visit in record["visits"]:
            for loop in visit["loops"]:
                key = (record["script"], tuple(loop["loop"]))
                entry = per_loop.setdefault(key, {"status": set(), "timed": loop["timed"],
                                                  "variable": loop["variable_operand"], "reasons": Counter()})
                entry["status"].add(loop["status"])
                for reason in loop["reasons"]:
                    entry["reasons"][_reason_class(reason["reason"])] += 1
    flip = {key: value for key, value in per_loop.items() if value["timed"] and value["variable"]}
    unknown = Counter()
    for value in flip.values():
        if "resolved" not in value["status"]:
            unknown[value["reasons"].most_common(1)[0][0] if value["reasons"] else "no reason recorded"] += 1
    return {
        "scripts_with_object_loops": len(records),
        "object_loops": len(per_loop),
        "timed_variable_object_loops": len(flip),
        "timed_variable_object_loops_resolved": sum("resolved" in value["status"] for value in flip.values()),
        "timed_variable_object_loops_unknown": sum("resolved" not in value["status"] for value in flip.values()),
        "unknown_by_reason": dict(unknown.most_common()),
        "loop_visits": len(loops),
        "sequences": len(sequences),
        "rooms_with_sequences": sorted({run["room"] for run in sequences if run["room"] is not None}),
    }


def _reason_class(reason):
    """A short class for a loop's UNKNOWN reason (summary only; the full text stays on the loop)."""
    if reason.startswith("not reached"):
        return "not reached"
    for needle, name in (("unrolling bound", "unrolling bound"), ("more than", "walk or binding bound"),
                         ("getRandomNr", "random value"),
                         ("0 at game start", "game-state variable (several possible values)"),
                         ("condition not evaluated", "object state or class test"),
                         ("caller and arguments unknown", "argument from an unknown caller"),
                         ("earlier locals unknown", "argument from an unknown caller"),
                         ("is set outside this script", "variable set elsewhere"),
                         ("not verified", "unverified instruction"), ("indexed", "indexed variable")):
        if needle in reason:
            return name
    return "other: " + reason.split(":")[0]
