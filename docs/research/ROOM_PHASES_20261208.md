# Room phases and every script that touches a room (8 December 2026)

Branch `feature/room-phases-evidence`, from `integration/research-into-workbench` at `3d41d58`.
Code: `scummbucket/room_phases.py` (new), `script_relationships.decode_condition` (new),
`object_states.build_evidence` (calls `room_phases.annotate`). Tests:
`tests/test_room_phases.py` (synthetic bytes, no game data).

The evidence file keeps its schema string `scummbucket-object-states/2`. Every existing field and
reader keeps its shape; the additions are new keys only.

## Evidence and engine source

Everything here is a static reading of descumm-verified instructions: **SCRIPT-STATIC ALIGNED**
where the bytes and descumm's text agree and the variable and value are known, **UNKNOWN** with a
reason otherwise. Nothing is RUNTIME OBSERVED; no capture covers these rooms' variables.

Opcode meanings (ENGINE-SOURCE BACKED; ScummVM tree `TOOLS/ScummVM-MI2-iMUSE-Trace-20261128`,
read, not copied):

| Meaning | ScummVM file and function |
| --- | --- |
| Comparisons; the jump is taken when the condition is false | `script_v5.cpp` `o5_isEqual`, `o5_isNotEqual`, `o5_isGreater`, `o5_isLess`, `o5_isLessEqual`, `o5_isGreaterEqual`, `o5_equalZero`, `o5_notEqualZero`, `jumpRelative` |
| Object state test (v4) | `script_v4.cpp` `o4_ifState`, `o4_ifNotState` |
| Class test (0x80 in a class value = must be set) | `script_v5.cpp` `o5_ifClassOfIs`, `object.cpp` `ScummEngine::getClass` |
| Owner / state probes written to a result variable, then compared | `script_v5.cpp` `o5_getObjectOwner`, `o5_getObjectState`; `object.cpp` `getOwner`, `getState` |
| A cutscene's skip jump | `script.cpp` `ScummEngine::beginOverride` (the following jump only runs when skipped) |
| Room attribution | `o5_putActorInRoom`, `o5_loadRoom`, `o5_loadRoomWithEgo`, `o5_startScript`, `o5_chainScript`, `o5_cutscene`, `o5_endCutscene` |
| Walks and positioned draws | `o5_walkActorTo`, `o5_walkActorToObject`, `o5_walkActorToActor`, `o5_drawObject` |

## Schema additions (one example each, MI1 DOS VGA floppy)

**`guard`** on every record in `room_context[R]` `actors`, `object_operations`, `sound_starts`,
`sound_stops`, `locals_started`, `globals_started`, `external`, and on `entry_states[R].conditional`.
Outermost first. A started local's records carry the call site's guard first, each of those
conditions marked with `"script"` (the caller). `conditional` is kept.

```json
{"script": "room 28 local 204", "offset": 90, "operation": "actorOps", "actor": 3, "costume": 24,
 "name": "important-looking pirates", "conditional": true,
 "guard": [{"jump_offset": 0, "text": "(Var[195] < 3)", "test": "<", "variable": "Var[195]", "value": 3,
            "evidence": "SCRIPT-STATIC ALIGNED", "branch": "then"}]}
```

Condition fields: `variable` (`Var[N]`, `Bit[N]`, `Local[N]` with `scope: script-local`,
`State[obj]`, `Owner[obj]`, `Class[obj]`, or the probe call for engine state), `test` (`==`,
`!=`, `<`, `<=`, `>`, `>=`, `truthy`, `falsy`, `state`, `owner`, `class`), `value` (int or null),
`operand` / `value_symbol` when the compared value is a variable (`VAR_EGO` is kept as a symbol and
is not UNKNOWN), `branch` (`then` / `else`), `else_kind` (`goto` or `after_stop`), `jump_offset`,
`text`, `evidence`, and for UNKNOWN a `reason`. `rewritten_at` lists writes to the tested variable
between the test and the operation (dialog menus that reuse a variable).

**Top-level `variable_writers`**: every verified write, in any script, to a variable that some guard
reads. Object state, owner and class writers are included (`State[N]`, `Owner[N]`, `Class[N]`).

```json
"Var[195]": [{"script": "global 68", "room": null, "offset": …, "operation": "add", "expression": "Var[195] += 1",
              "conditional": …, "guard": […]}, …]
```

Verb handler writes carry `"verb": {"object": 378, "verb": 9, "verb_name": "Pick up"}`.

**Per room `phase_variables`**: variables guarding at least two of the room's operations (own,
external and started scripts), most first. Script-local variables are left out.

```json
[{"variable": "Var[193]", "operations": 74, "values": [120, 122], "tests": ["=="]},
 {"variable": "Var[195]", "operations": 49, "values": [0, 3], "tests": ["<", ">", ">="]}]
```

**Per room `external`**: operations on the room from scripts other than its entry script and the
locals it starts: globals, other rooms' scripts, verb handlers, exit and unattached room-local
scripts. `startScript`/`chainScript` are followed up to three calls deep (`call_path`).

```json
{"operation": "putActor", "actor": 3, "x": 140, "y": 123, "source_script": "global 57", "offset": 4168,
 "kind": "actor", "room_basis": "actor last put in this room", "trigger": "global", "call_path": ["global 57"],
 "guard": [{"text": "(Bit[19])", "test": "truthy", "variable": "Bit[19]", "branch": "else", "else_kind": "goto", …}],
 "reached_from": [["room 43 object 592 verbs", "global 57"], ["global 57"]],
 "root_started_by": ["room 43 object 592 verbs @34"]}
```

`trigger` is `room_entry`, `cutscene`, `verb` or `global` as asked, plus `room_exit` and
`room_local` (room-local scripts started by no constant `startScript`, such as sentence scripts the
engine runs through `VAR_VERB_SCRIPT`). `room_basis` says how the room was attributed:
`putActorInRoom`, `actor last put in this room`, `loaded room`, `entry script room`,
`script room`, `only started from this room's scripts`, `object room` or
`object room (counted loop unrolled)`. A room with no entry script but external operations gets a
context with `"no_entry_script": true`.

**Per room `walk_destinations`**: walks per script (and per entry call site) in order, with the
actor's `starting_mark` (the script's earlier `putActor`) and `last_in_script`.

```json
{"script": "global 57", "offset": 5065, "actor": 3, "operation": "walkActorTo", "order": 4, "x": 194, "y": 123,
 "starting_mark": {"x": 140, "y": 123, "offset": 4168}, "last_in_script": true, "guard": […]}
```

**Per room `script_composed`** (bool) and, when set or when variable objects are operated on,
`composition` with `positioned_draws`, `variable_object_operations`, `variables` and examples. The
flag is set only by `drawObject` with a script-given position.

```json
{"positioned_draws": 223, "variable_object_operations": 0, "variables": ["Bit[546]", "Var[4]"],
 "flag_basis": "drawObject with a script-given position"}
```

Top level `room_phases` holds the evidence label, engine source, limits and interpretation;
`summary.room_phases` holds the counts below.

## Counts after rebuilding (8 December 2026)

| | MI1 DOS VGA floppy | MI2 DOS VGA |
| --- | --- | --- |
| Scripts disassembled (failed) | 1651 (0) | 2144 (0) |
| descumm text disagreements (scene events / handlers) | 0 / 0 | 0 / 0 |
| Decoded conditions, text disagreements | 396, 0 | 699, 0 |
| Comparison instructions disagreeing with descumm | 0 | 0 |
| Operations with no guard | 2483 | 3071 |
| Operations with a resolved guard | 2839 | 3922 |
| UNKNOWN guards by reason | engine state 652, variable object 145, set elsewhere 122, indexed 33, random 24 | engine state 720, set elsewhere 683, variable object 107, indexed 39, random 21 |
| External operations (rooms) | 4191 (80) | 6337 (105) |
| External operations not attributed to a room | actor without known room 5372, variable object 1972, object in no known room 890 | actor 2644, variable object 2620, object 22 |
| Guard variables, with writers, writes | 266, 193, 2241 | 349, 286, 5104 |
| Rooms with phase variables | 74 | 89 |
| `script_composed` rooms | 39, 58 | 29, 32, 47, 66, 72, 93, 96–102, 104–107 |

"engine state" is a probe the engine answers (isScriptRunning, getActorRoom, VAR_VIDEOMODE…);
"set elsewhere" is a comparison against a variable whose value is not a constant here.

## Validation rooms

All facts below are SCRIPT-STATIC ALIGNED unless marked; none are RUNTIME OBSERVED.

* **MI1 28 Scumm Bar.** Local 204 runs under `Var[195] < 3`: costume 24 "important-looking
  pirates" on actor 3 at 440,132 and the drinking-pirate object loops (341…, 368). Its else
  branch (`Var[195] >= 3`) sets objects 335–369 to state 0 and removes actor 3. Local 205, under
  `!Bit[453]`, gives actor 6 costume 37 at 428,125 when `Var[195] >= 3`, costume 26 otherwise.
  `Var[195]` is written by global 68 (`+= 1`), global 4 (`++` under a script-local test) and
  global 1 (the debug script). Which story event is which value: UNKNOWN (not observed).
* **MI1 36 mansion exterior.** Poodles are actor 3, costume 19, at 68,142. Local 202 (awake
  animation) starts under `!Bit[15]`; the entry renames object 475 "sleeping piranha poodles" under
  `Bit[15]`. `Bit[15]` is set in local 201 under `classOfIs(331,[134])` (the drugged meat), which
  also draws object 476.
* **MI1 31 jail.** Otis: actor 4, costume 13, at 21,122, guarded by `!Bit[76]`; his name ("Otis" /
  "prisoner") depends on `Bit[91]`. A second actor: actor 2, costume 42, at 126,112, under
  `!Bit[134]`. Cell objects 414/419/420/421 change in global 67 (dialog/verb dispatcher, under
  `Local[0] == 414`) and locals 200/202. Actor 9 (costume 23) appears in the dialog.
* **MI1 41 kitchen.** The red herring is object 378, guarded by `getObjectOwner(378) == 15` (still
  in the room) and `getState(324) == 1` (door). Owner writers: room 41 object 378 "Pick up"
  (pickupObject), locals 213/214, and room 57 local 204. The bird is actor 7, costume 31, at
  252,133 (local 204, else of `!Bit[424]`).
* **MI1 42 underwater.** Guybrush (actor 1) arrives from global 62 (external, trigger cutscene,
  put at 150,130). The idol is object 586 (pickupObject in local 203). The sword 950 depends on
  `getObjectOwner(402) != 14`. Fish are actors from local 207 (costume 62, random choice) and
  local 206 (costume 61), plus actor 8 costume 64 guarded by `VAR_MACHINE_SPEED`. Local 205
  animates ego repeatedly: the likely drowning timer, but that reading is UNKNOWN. Local 209 →
  208 → global 46 also runs.
* **MI1 45 and 78 church.** Room 78 local 201 runs under `getObjectOwner(783) == VAR_EGO` (the
  voodoo root): it sets objects 973/974, places actor 9 (costume 32) and actor 2 (costume 11) and
  moves ego to room 45. In room 45 the entry places actors 9 and 2; local 200 is a `Var[193]`
  dialog; global 130 is the cutscene (actor 9 costumes 95/32); object 967 is drawn under
  `Var[193] == 121`.
* **MI1 60 gym.** The entry only loads resources. Everything is external: global 57 (started by
  room 43 object 592's verb handler), under NOT `Bit[19]`, puts Captain Smirk (actor 3) at 140,123
  and ego at 67,123, walks Smirk 200 → 210 → 400 → 194,123 (settled position 194,123), and
  switches him to costume 107. Globals 98, 85 and 110 (the sword-fight scripts) place the fighters
  through `Var[268]`/`Var[269]` at script-local positions: UNKNOWN positions. The room's objects
  are door, box of swords, Norbert, Hubert, sandbag and punching bag (713–718); no object operation
  on them was found, and no separate "fighting machine" object or actor was identified.
* **MI1 69 giant monkey head / room 12.** Room 12 object 160's verbs put ego in room 69 under
  `getState(156) == 0`. Using object 277 (Q-tip) on the ear (object 744) starts global 91, which
  animates ego in costume 78 and draws objects 151–156 in room 12 (counted loop unrolled): the open
  mouth. That draw is in `room_context["12"].external` with `room_basis` "object room (counted loop
  unrolled)".
* **MI1 83 dock.** The entry branches on `Var[276]` (1, 6, 3, 2, 4) to start locals 200/203/201
  or global 62 (each guard also has `!isScriptRunning(1)`, `!isScriptRunning(120)`: UNKNOWN
  engine state). Under `Var[276] == 3`, local 200 sets costumes on actors 8 (2), 4 (13), 5 (25), 3
  (21), 9 (49) and 12 (98). Marks: actor 9 at 155,63; actor 3 at 168,121; actor 12 at 155,6;
  actor 4 at 345,121 then 169,121 (skip branch, `VAR_OVERRIDE`); actors 8 and 5 enter at -25.
  Settled: ego walks to 143,121; actor 3 ends walking off to -25,121; actors 4, 5 and 8 end
  walking to ego. Other actors: actor 2 (costume 33, local 203, walks off to -25,121), actor 10
  (costumes 77/97, local 201 and global 148, ends at 345,121), actor 7 (costume 105, local 204,
  walks to object 863), actor 9 again from global 62 (ends at 345,121). That is eight actors
  besides ego across the branches. Actor 3's later positions from `Var[140]`/`Var[141]` are
  UNKNOWN.
* **MI1 39 and 58.** `script_composed: true`. Room 39 (hellmaze): 185 positioned draws, chosen by
  a random script-local. Room 58 (forest): 223 positioned draws driven by `VAR_ROOM` (`Var[4]`,
  pseudo-rooms 201–220) and `Bit[546]`.
* **MI2 29 jail (before/after).** `Bit[53]` (Guybrush jailed) guards 17 operations. Set to 1 by
  global 48 (twice, unconditional); cleared by room 29 object 281 "small key" verb Use when the
  target is the cell door (276) and `getObjectState(276) == 0`, and by the debug script. Not
  jailed: the entry puts actor 7 in the room, ego at 272,94, and sets the cell door state by
  `Bit[373]`. Jailed: local 204 puts actor 7 (costume 5) at 266,122. `getActorRoom(7)` (engine
  state, UNKNOWN) guards 37 operations.

## Limitations

* Static only. A guard says which conditions an operation needs, not that they ever hold together;
  nothing is RUNTIME OBSERVED.
* Guards come from forward `unless … goto` jumps; `else` comes from a trailing `goto` or a stop.
  Other control flow (jump tables built from several gotos, loops) can give a wider or narrower
  guard than the engine's real path. Backward jumps are not guards.
* Calls are followed three deep; callers that start a script by a variable number are not
  followed. Only `startScript`/`chainScript` with a constant number are calls.
* Room attribution is in static instruction order. Actor operations with no earlier
  `putActorInRoom`/`loadRoom` in the walk are counted as unattributed, not guessed (MI1 5372,
  MI2 2644). Global scripts started from verb handlers or room-local scripts do not inherit that
  room, because many are shared dispatchers.
* Object operations on variable objects are attributed only where a counted loop unrolled them
  completely.
* `variable_writers` misses writes to variables whose index is itself a variable (MI1 643, MI2
  1018 writes) and does not follow writes made by the engine.
* Writes in global 1 (the debug script) are listed like any other.
* Engine-state probes (`isScriptRunning`, `getActorRoom`, `VAR_VIDEOMODE`…) appear in guards and
  `phase_variables` by their call text and are UNKNOWN.
