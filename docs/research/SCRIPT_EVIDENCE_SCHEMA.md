# Script evidence file: `scummbucket-object-states/2`

Written by `python -m scummbucket object-states <game> --descumm <descumm.exe>` to
`%LOCALAPPDATA%\ScummBucket\object-states\<game>-<edition>\object-states.json` (or
`--output-dir`). Built by `object_states.build_evidence`; the new sections come from
`script_scene_evidence`. The file holds derived facts (numbers, offsets, short names) and is
never committed. `ObjectStateLibrary` reads schema 1 and schema 2 files.

Schema 2 adds `actors`, `verbs`, `object_handlers`, `room_context`, `sounds.played_in` and
`summary.scene`. **Every schema 1 field is unchanged**: for both games the rebuilt
`entry_states`, `sequences`, `references` and `sounds` (apart from the new `played_in`) are
identical to the schema 1 files they replace.

## Verification rule (all sections)

An event is used only when (1) it starts at a descumm instruction start whose opcode byte equals
the original byte, (2) decoding its operands from the original bytes consumes exactly the span to
the next descumm start, and (3) its constants equal the numbers descumm printed (variable
references excluded; signed words compared signed) and, for actorOps/verbOps, its subopcode names
equal descumm's. Plain strings must equal descumm's quoted text (`string_agrees`); strings with
0xFF/0xFE escapes are kept but not compared (`string_agrees: null`, `escapes: true`).
Events failing (2) carry `decode_error`, events failing (3) `text_agrees: false`; both are
counted in `summary.scene.scene_events_excluded_unverified` and never used.

Opcodes and operand encodings: ScummVM `engines/scumm/script_v5.cpp` (`setupOpcodes`,
`o5_actorOps` with the `GF_SMALL_HEADER` `convertTable` for v4, `o5_verbOps`, `o5_putActor`,
`o5_putActorAtObject`, `o5_putActorInRoom`, `o5_walkActorTo`, `o5_walkActorToObject`,
`o5_walkActorToActor`, `o5_animateActor`, `o5_faceActor`, `o5_loadRoom`, `o5_loadRoomWithEgo`,
`o5_startScript`, `o5_chainScript`, `o5_startObject`, `o5_stopScript`, `o5_cutscene`,
`o5_endCutscene`, `o5_beginOverride`, `getWordVararg`), `script_v4.cpp` (v4 inherits all of
these), `scumm.cpp` (v4 always `GF_SMALL_HEADER`; in v4 `Scale` has one operand), `script.cpp`
(`resStrLen`), `string.cpp` (0xFE escapes), `actor.cpp` (`Actor::animateActor`). Tree:
`TOOLS\ScummVM-MI2-iMUSE-Trace-20261128` (ScummVM 2026.4.0).

Operand values below are either a number, or `{"variable": "Local[0]", "indexed": false}`, or
`{"value": 3, "variable": "Var[100]", "how": "resolved_variable"}` when the same straight-line
block assigned the variable a constant (see `object_states.resolve`).

## `actors`

### `actors.setups[]` — ordered actor records per script

| Field | Meaning |
| --- | --- |
| `script`, `kind`, `room` | Script label, kind (`global`/`entry`/`exit`/`local`/`verb`), room (null for globals) |
| `evidence` | `SCRIPT-STATIC ALIGNED` |
| `records[]` | Actor instructions in byte order |
| `records[].offset`, `operation` | Body offset; `actorOps`, `putActor`, `putActorInRoom`, `putActorAtObject`, `walkActorTo`, `walkActorToObject`, `walkActorToActor`, `animateActor`, `faceActor` |
| `records[].actor` | Actor number or variable (`VAR_EGO`, `Local[0]` …) |
| `records[].conditional` | False only when no earlier jump in the script can skip the instruction and no earlier stop ends it |
| actorOps fields | `costume`, `name`, `talk_color`, `init_frame`, `walk_frame`, `stand_frame`, `talk_frames` [start, stop], `width`, `scale` ([x, y] in v5, [s] in v4), `elevation`, `palette` [[slot, colour] …], `walk_speed` [x, y], `sound`, `animation_speed`, `always_zclip`, `shadow`, `animation`; `flags` for `init`, `animation_default`, `never_zclip`, `ignore_boxes`, `follow_boxes`; `subops` (descumm names in order); `name_text_agrees` |
| placement fields | `x`, `y` (signed words), `room`, `object`, `target_actor`, `distance`, `animation` |
| `records[].animation_command` | `Actor::animateActor` meaning: `stop_walking`, `set_direction`/`turn_to_direction` with `direction` (270, 90, 180, 0), or `start_animation` with `frame` |
| `records[].costume_in_script` | `{costume, offset, link: "same_script_order"}`: the last constant costume this script gave the same actor operand earlier |

MI2 Room 13 (records abridged; the animateActor at offset 64 is left out):

```json
{"script": "room 13 local 201", "kind": "local", "room": 13, "evidence": "SCRIPT-STATIC ALIGNED",
 "records": [
  {"offset": 46, "operation": "actorOps", "actor": 6, "costume": 16, "talk_color": 10, "name": "Largo",
   "flags": ["init"], "subops": ["Init", "Costume", "TalkColor", "Name"], "name_text_agrees": true,
   "conditional": false},
  {"offset": 67, "operation": "putActorInRoom", "actor": 6, "room": 13, "conditional": false,
   "costume_in_script": {"costume": 16, "offset": 46, "link": "same_script_order"}},
  {"offset": 70, "operation": "putActor", "actor": 6, "x": 135, "y": 109, "conditional": false,
   "costume_in_script": {"costume": 16, "offset": 46, "link": "same_script_order"}}]}
```

### `actors.costumes["<costume>"]`

| Field | Meaning |
| --- | --- |
| `set_by[]` | Every actorOps that sets this costume (`link: "set"`) |
| `names[]`, `talk_colors[]`, `frames[]` | Names, talk colours, init/walk/stand/talk frames linked to the costume |
| `rooms[]` | `putActorInRoom` linked to it: `room_id`, `room_name` |
| `positions[]` | `putActor` linked to it: `x`, `y`, `room_id` (from a `putActorInRoom` earlier in the same script, else null), `script_room` |
| `actors` | Actor numbers/variables it was given to |
| `distinct_names`, `distinct_rooms` | Sorted unique values |
| every reference | `script`, `room`, `offset`, `actor`, `conditional`, `link`: `same_instruction` (same actorOps as the costume) or `same_script_order` (later instruction, same script, same actor operand; static order only) |

### `actors.actors["<actor number>"]`

`names`, `costumes`, `talk_colors` as value → count over all scripts, and `scripts` (how many).
Only constant actor numbers. An actor number is a runtime slot: different scripts give it
different costumes and names.

## `verbs["<verb id>"]`

From verbOps with a constant (or resolved) verb id. Dialogue choices use variable ids
(`Var[100]`) and are only counted (`summary.scene.verbops_with_variable_ids`).

| Field | Meaning |
| --- | --- |
| `name` | First plain `Text` of a definition that creates the verb (`New`) with a constant position or object image; else of any creating definition |
| `names` | Every plain name given in any script, in first-seen order (MI2's spitting contest renames 2–7) |
| `role` | `interface` (created and placed), `sentence_word` (created with text, never placed: "in", "with"…), `other` |
| `interface` | `role == "interface"` |
| `keys[]` | `{code, char}` keyboard shortcut (`Key`) |
| `positions[]`, `object_images[]` | `SetXY` of placed definitions; `SetToObject` [object, room] |
| `definitions[]` | Every verbOps: `script`, `kind`, `room`, `offset`, `conditional`, `subops`, `new`, `name`, `name_raw`, `name_text_agrees`, `key`, `key_char`, `position`, `color`, `hicolor`, `dimcolor`, `on`, `off`, `dim`, `center`, `delete`, `object_image` … |

```json
"8": {"name": "Look at", "names": ["Look at"], "role": "interface", "interface": true,
      "keys": [{"code": 108, "char": "l"}], "positions": [[72, 171]], "object_images": [],
      "definitions": [{"script": "global 21", "offset": 127, "subops": ["New", "Text", "Center", "Key", "SetXY", "On"], "...": "..."},
                      {"script": "global 22", "offset": 383, "subops": ["Color"], "...": "..."}]}
```

## `object_handlers["<room>:<object>"]`

| Field | Meaning |
| --- | --- |
| `room`, `object`, `status`, `reason` | Status of the object's verb script (`verified`, `no_verb_entries`, `failed`) |
| `handlers[]` | One per VERB table entry, in table order |
| `handlers[].verb`, `verb_name` | Verb id and its `verbs` name (null when no verbOps names it) |
| `handlers[].default_handler` | Verb 255 (any verb) |
| `handlers[].offset`, `end` | Entry offset and the next distinct entry offset (or end of code): the handler's own span |
| `handlers[].jumps_outside` | Jump targets outside that span (shared code) |
| `handlers[].excluded_unverified` | Instructions in the span that failed verification |
| `handlers[].events[]` | Ordered events: `offset`, `kind`, `operation`, operands, `unconditional` |

Event kinds and fields: `object` (`object`, `state`, `classes`, `owner`, `room`, `x`, `y`),
`sound` (`sound`), `actor` (as actor records), `timing` (`frames`, `jiffies`, `variable`,
`wait`), `call` (`startScript`/`chainScript`: `script`, `args`; `startObject`: `object`,
`verb`, `args`), `cutscene` (`cutscene` with `args`, `endCutscene`, `beginOverride`,
`endOverride`), `room` (`loadRoom`: `room`; `loadRoomWithEgo`: `object`, `room`, `x`, `y`),
`script` (`stopScript`: `script`), `control` (`goto` with `target`, `conditional_jump`;
`stopObjectCode`). Other instructions (prints, expressions, tests) are not listed; jumps are,
so the order can be read.

MI2 Room 6 object 31, Push (events abridged):

```json
{"verb": 5, "verb_name": "Push", "default_handler": false, "offset": 96, "end": 123,
 "jumps_outside": [], "excluded_unverified": 0,
 "events": [
  {"offset": 96, "kind": "control", "operation": "goto", "target": 119, "conditional_jump": true, "unconditional": true},
  {"offset": 106, "kind": "script", "operation": "stopScript", "script": 60, "unconditional": false},
  {"offset": 108, "kind": "sound", "operation": "stopSound", "sound": 23, "unconditional": false},
  {"offset": 112, "kind": "object", "operation": "setState", "object": 35, "state": 0, "unconditional": false},
  {"offset": 122, "kind": "control", "operation": "stopObjectCode", "unconditional": true}]}
```

## `room_context["<room>"]`

The entry script (ENCD) plus every room-local script it starts with a constant number
(followed completely). Global scripts it starts are listed, not followed.

| Field | Meaning |
| --- | --- |
| `room_name`, `entry_script`, `evidence` | |
| `sound_starts[]`, `sound_stops[]` | `operation`, `sound`, `mode` (`constant`, `resolved_variable`, `soundcard_variable` with `soundcard`, or unresolved with `sound: null`) |
| `actors[]` | Actor records (above) from those scripts |
| `object_operations[]` | Object events (setState, drawObject, setClass, setOwnerOf, pickupObject) |
| `camera[]` | `operation` (`roomScroll` with `operands.min_x`/`max_x`, `setCameraAt` with `operands.x`, `actorFollowCamera` with `operands.actor`), `text_agrees`. Added 8 December 2026 (additive). `script_scene_evidence.camera_view(camera, room_width)` turns constant roomScroll values into the clamped camera-centre range and `visible_x` |
| `locals_started[]`, `globals_started[]` | `script`, `offset`, `conditional`, `operation` |
| every event | `script`, `offset`, `conditional` (not unconditional in its script, or started by a conditional call); for started locals `via_entry_offset` and `after_first_yield` (after the script's first breakHere/delay/wait) |

`entry_states` (schema 1) remains the settled-state summary used by the kit arrangement; this
section keeps the conditional events as well.

## `sounds.played_in["<sound>"]`

`rooms[]` (`room`, `name`): rooms whose own scripts (entry, exit, local, object verbs) start the
sound; `via_global`: global script → rooms whose room scripts start that global with a constant
number (one level). Starts only (`startSound`, `startMusic`).

## `summary.scene`

`costumes_in_archive`, `costumes_set_by_scripts`, `costumes_with_names` (any linked name),
`costumes_with_letter_names`, `costumes_set_not_in_archive`, `actor_names_set`,
`actor_names_linked_to_costume`, `actor_setup_scripts`, `actor_records`,
`verbs_with_constant_ids`, `interface_verbs`, `verbops_with_variable_ids`, `handlers`
(`handlers`, `events`, `excluded_unverified`, `named_verb`, `unnamed_verb`),
`rooms_with_entry_context`, `rooms_with_sound_on_entry`, `rooms_with_actors_on_entry`,
`scene_events_excluded_unverified`, `sounds_with_played_in`.

## Counted loops (added 8 December 2026, schema string unchanged)

`script_loops.analyse` adds `counted_loops` and appends loop runs to `sequences`. Both are
additive: every earlier field, and every earlier `sequences` entry (in the same order, first), is
byte-for-byte what the previous build wrote; `summary.sequences` still counts only the
straight-line runs. Files without these sections are still read.

### Walks

A walk executes one script statically for one binding of its locals. It starts at every room entry
script (locals 0, `runEntryScript`) and every object verb handler entry (locals unknown), and
follows `startScript`/`chainScript` with a constant (or resolved) script number into the room's
local scripts and into global scripts, up to 4 call levels; calls inside global scripts are not
followed. A loop no walk reaches is then walked from the script start with unknown arguments and,
if still unreached, from the start of the block before it. Values are numbers, value sets
(`getRandomNr(max)` gives 0..max, ScummVM `o5_getRandomNr`; a global whose every write in the
game is a constant gives 0 or one of those constants) or unknown with a reason.

* Forward jumps on unknown or mixed conditions fork (both outcomes kept as `assumptions`, at most
  16 walks per script and binding; past that only the fall-through is followed and recorded).
* A loop's own exit test that cannot be decided stops the walk: the loop is UNKNOWN with the reason.
  A polling loop (body only yields and reads engine state, e.g. `isScriptRunning`) is passed as an
  unknown wait (`wait_loop` assumption; AUTHORED duration).
* A global the walk knew before a yield is still used after it, recorded as an assumption
  ("no other script changes it while this script waits").
* Bounds: 20000 instructions and 512 object operations per walk, 32 bindings per call site,
  64 values per set. Reaching one makes the loop UNKNOWN ("unrolling bound").
* A walk that returns to an earlier state at a loop start ends as a repeating cycle.

### `counted_loops`

| Field | Meaning |
| --- | --- |
| `evidence`, `engine_source`, `limits` | Label, ScummVM functions relied on, the bounds above |
| `scripts[]` | One record per script with an object loop (setState/drawObject inside a backward jump) |
| `scripts[].loops[]` | Static loops: `loop` [target, back-edge offset], `object_offsets`, `variable_operand`, `timed`, `instructions[]` (`offset`, `end`, `op`, `text`, `verified`: the decoded instructions with their descumm spans) |
| `scripts[].visits[]` | One per distinct (start, binding, inherited globals): `room`, `call_path`, `binding`, `binding_sources`, `inherited`, `walks`, `stops`, `unverified`, `also_reached` (other call paths with the same binding) |
| `visits[].loops[]` | `loop`, `status` (`resolved` or `UNKNOWN`), `walks_reaching`, `iterations` (back-edges taken + 1), `reasons[]` (`reason`, `walks`) |
| `visits[].flipbooks[]` | At most 4 walks: `draws` [[object, state, offset, [frames, jiffies, variable delays, waits]] …] (at most 48), `draws_total`, `repeats`, `cycle`, `assumptions` (at most 12, then `{"more": n}`), `stop` |
| `call_path[]` | `script`; for calls `called_from`, `offset`, `operation`, `recursive` (startScript's 0x40 flag), `call_in_loop`, `binding_problem`; for roots `verbs`/`entry`, `standalone`, `started_at` |

### Loop runs in `sequences`

Same step shape as the straight-line runs (`object`, `room`, `script`, `block`, `repeats`,
`steps[]` with `state`, `how`, `offset`, `at`, `block_end`, `times_ms`, `block_ms`,
`timing_evidence`, `evidence`), plus `origin: "counted-loop"`, `call_path`, `binding`,
`binding_sources`, `assumptions`, `also_via` (identical runs from other walks) and
`lead_in_operations` (operations before a repeating cycle that are not part of it). `how` is
`counted_loop` or `peer_reset`. A run is written only for walks in which a resolved loop took a
back-edge; `repeats` runs hold one period.

MI1 Room 28 local 208, called from local 210 with `Local[0] = 341 + 3 * getRandomNr(Var[163])`
(abridged):

```json
{"object": 341, "room": 28, "script": "room 28 local 208", "repeats": false, "origin": "counted-loop",
 "steps": [{"state": 1, "how": "counted_loop", "offset": 16}, {"state": 0, "how": "peer_reset", "offset": 16},
           "...", {"state": 1, "how": "counted_loop", "offset": 39}],
 "times_ms": [0, 100, 200, 300, 400, 500], "block_ms": 600,
 "binding": {"Local[0]": 341}, "binding_sources": {"Local[0]": "getRandomNr(3)"},
 "call_path": [{"script": "room 28 entry"},
               {"script": "room 28 local 204", "called_from": "room 28 entry", "offset": 41},
               {"script": "room 28 local 210", "called_from": "room 28 local 204", "offset": 74},
               {"script": "room 28 local 208", "called_from": "room 28 local 210", "offset": 40, "recursive": true}]}
```

## Room phases (added 8 December 2026, schema string unchanged)

`guard` on room_context records and conditional entry states, top-level `variable_writers`, and
per room `phase_variables`, `external`, `walk_destinations`, `script_composed` and `composition`.
Fields, examples, counts and limits: [ROOM_PHASES_20261208](ROOM_PHASES_20261208.md).

## Library (Workbench side)

`ObjectStateLibrary(folder)`: `verb_names(game, edition)`, `costume(game, edition, id)`,
`room_context(game, edition, room)`, `object_handlers(game, edition, room, object)`, plus the
schema 1 `entered` and `room_sequences`. All return None or empty for a schema 1 file.
`counted_loops(game, edition, room)` returns the `counted_loops.scripts` records walked for a room
(empty for files built before 8 December 2026). `room_sequences` now also returns the loop runs;
the straight-line runs come first.

## What none of this says

Static order is not execution order. `conditional: false` means no jump inside that script can
skip the instruction; it does not mean the script runs. `same_script_order` links can be wrong
when a branch changes the costume. Nothing here is RUNTIME OBSERVED.
