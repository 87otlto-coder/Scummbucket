# Actors, verbs, object handlers and room context from scripts (7 December 2026)

Branch `feature/script-evidence-actors-verbs`, based on `integration/research-into-workbench` at
`4b016cf`. Phases advanced: P3 (actor setup: costumes, frames, talk colours), P4
(script-controlled scenery and room context), P5 (where sounds play), P6 (data for the
Workbench). Schema: [SCRIPT_EVIDENCE_SCHEMA](SCRIPT_EVIDENCE_SCHEMA.md). Same inputs, descumm
build and verification rule as [OBJECT_STATE_EVIDENCE_20261207](OBJECT_STATE_EVIDENCE_20261207.md);
opcode sources are listed in the schema document.

Evidence files rebuilt with `python -m scummbucket object-states <game> --descumm <exe>` into
`%LOCALAPPDATA%\ScummBucket\object-states` (schema 1 files kept beside them as
`object-states.schema1-backup-20261207.json`). Nothing generated is committed.

## Decoder check over both games

Every actor, verb, call, cutscene, room and stopScript instruction in every disassembled script
decodes to exactly the descumm span and its constants equal descumm's text:

| | MI2 (v5) | MI1 (v4) |
| --- | ---: | ---: |
| Scripts disassembled and boundary-verified (failed) | 1,692 (0) | 1,183 (0) |
| actorOps / putActor / putActorInRoom / animateActor | 910 / 385 / 486 / 3,046 | 726 / 406 / 498 / 1,694 |
| walkActorTo / walkActorToObject / walkActorToActor / putActorAtObject / faceActor | 423 / 96 / 27 / 45 / 76 | 349 / 95 / 46 / 37 / 62 |
| verbOps | 1,018 | 755 |
| startScript / chainScript / startObject / stopScript | 2,384 / 71 / 118 / 538 | 1,646 / 51 / 86 / 318 |
| cutscene / endCutscene / beginOverride / endOverride | 308 / 308 / 362 / 226 | 320 / 320 / 226 / 130 |
| loadRoom / loadRoomWithEgo | 100 / 202 | 139 / 157 |
| Decode errors or text disagreements | **0** | **0** |
| actorOps/verbOps with a Name/Text string: agrees with descumm / differs / not comparable (escapes) | 832 / 0 / 151 | 629 / 0 / 32 |

Note on strings: in a first run, 25 MI2 and 16 MI1 dialogue strings compared as "differ" because
descumm prints 0xFE control codes as calls (`newline()`, `unknown8(…)`). ScummVM's
`convertMessageToString` treats 0xFE as an escape in v4–v6, so those strings are now marked
"not comparable" instead. No string with only plain bytes differs.

The v4 decoder applies `o5_actorOps`'s `convertTable` (v4 is always `GF_SMALL_HEADER`), and a
v4 `Scale` has one operand. All 726 MI1 actorOps agree with descumm under that table; the same
bytes read with the v5 table would not (synthetic test).

## Task 1: actors and costume names

| | MI2 | MI1 |
| --- | ---: | ---: |
| Costumes in the archive | 162 | 120 |
| Costumes given by scripts (constant `Costume(n)`) | 154 (+ costume 0) | 120 (+ costume 0) |
| Scripts with actor records / records | 534 / 5,494 | 443 / 3,913 |
| Actor names set (plain strings) / linked to a costume | 92 / 91 | 31 / 29 |
| **Costumes with at least one name** | **10** | **14** (12 with letters) |

MI2 named costumes: 1 Guybrush, 3 guard, 6 shopkeeper, 11 map piece, 16 Largo, 39 Parrot,
77 LeChuck, 86 Spitmaster, 137 Largo, 162 Guybrush.
MI1: 1 Guybrush, 3 Bloodthirsty/Dirty Rotten/Stinking/Ugly Pirate, 4 `" "`, 5 `"@@@@@@@"`,
6 monkey, 9 native, 13 Otis and prisoner, 14 Citizen of M`\x88`l`\x82`e (bytes 0x88/0x82;
the MI1 font's é/ê are not mapped here), 17 vulture, 20 troll, 24 important-looking pirates,
27 Fettucini Brothers, 33 lookout, 75 Herman Toothrot.

Names are few because the games name actors rarely (92 and 31 names in total); almost every name
is set in the same actorOps as a costume (`same_instruction`). Most costumes therefore need other
evidence (rooms they appear in, object names, the existing curated semantics) to be named.
Per-costume rooms, positions, talk colours and frames are in `actors.costumes`.

## Task 2: verb names

| Verb | MI2 | MI1 |
| --- | --- | --- |
| Interface (created and placed) | 2 Open, 3 Close, 4 Give, 5 Push, 6 Pull, 7 Use, 8 Look at, 9 Pick up, 10 Talk to; 1, 208, 209 image verbs (`SetToObject`, no text); 100 (computed sentence text); 120–128 unnamed, keys 1–9 | 1 Open, 2 Close, 3 Give, 4 Turn on, 5 Turn off, 6 Push, 7 Pull, 8 Use, 9 Look at, 10 Walk to, 11 Pick up, 13 Talk to; 18–29 Taunt, Tickle, Prod, Finger, Fondle, Tap, Stroke, Handle, Feel, Annoy, Bother, Poke; 62 `<ADVERTISEMENT>`; 100 (computed sentence text); 107–110 (glyph-code text, keys q/a); 120–128 unnamed, keys 1–9 |
| Created, never placed | 11 Walk to; 129 in, 130 with, 131 on, 132 to | 60 Hypnotize; 129 in, 130 with, 131 on, 132 to |
| Alternative names | 2–10 Gob, Emit, Spit, Hawk, Spurt, Looch, Squirt, Loogie, Gleek; 11 Row to, Swim to, Spit | 1 Float, 2 Bloat, 6 Decompose, 10 Bob, 11 Stare, 13 Order hint book, 60 Throw |

Keyboard keys are recorded per verb (MI2 8 → `l`, MI1 9 → `l` …). 874 MI2 and 622 MI1 verbOps
use a variable id (dialogue choices) and are not tabulated.

## Task 3: object verb handlers

| | MI2 | MI2 detail | MI1 | MI1 detail |
| --- | ---: | --- | ---: | --- |
| Objects with verb code / with entries | 1,145 / 693 | | 939 / 473 | |
| Handlers (VERB entries) | 2,285 | 1,629 named | 1,329 | 927 named |
| Ordered events in handlers | 6,369 | | 3,783 | |
| Instructions excluded as unverified | 0 | | 0 | |
| Handlers jumping outside their span | 0 | | 1 | |

Verb ids used in VERB tables that no verbOps names (UNKNOWN): MI2 18–32, 34, 35, 37–39, 80, 90,
91, 101, 102, 250, 255; MI1 61, 80, 90, 250, 255. 255 is the default handler (marked
`default_handler`); the meaning of the others is not established here.

## Task 4: room context on entry

| | MI2 | MI1 |
| --- | ---: | ---: |
| Rooms with an entry script | 110 | 82 |
| Rooms whose entry or started locals start a sound | 20 | 23 |
| ┗ unconditionally, before the first yield | 3 (5, 57, 58) | 4 (41, 45, 51, 77) |
| Rooms whose entry or started locals touch actors | 66 | 53 |
| ┗ unconditional placement before the first yield | 20 | 15 |

MI2 rooms with a sound start: 2, 4, 5, 6, 7, 9, 11, 13, 14, 35, 36, 43, 55–58, 69, 79, 81, 87.
MI1: 2–6, 8, 12, 19, 28, 29, 34, 41, 45, 51, 58, 65, 71, 75, 77, 78, 83, 85, 96.
Many rooms start music through global scripts (e.g. MI2 global 49 from Room 13), which are listed
in `globals_started` but not followed, so these counts are lower bounds.

## Task 5: sound evidence for MI2

`sound_evidence` already ran for both games; it now also writes `played_in`. MI2: startSound
335 constant, 1 resolved, 11 variable; stopSound 107 constant, 1 variable; no startMusic or
stopMusic (MI2 starts music with startSound); 154 sound numbers referenced; 152 have where-played
rooms (direct or through one global call). MI1: 88 referenced, 84 with rooms. Descumm text agrees
with every constant.

## Changes outside the stated tasks

* `startObject` call events previously stored the **object** number as `script` (the regex took
  the first number). They now decode `object`, `verb` and `args` from the bytes and no longer set
  `script`. Only the `scripts[].events` listing of the evidence file showed this; no analysis used
  it.
* Call events (`startScript`, `chainScript`, `startObject`) now carry decoded `operands`, `args`
  and `text_agrees`.
* `ObjectStateLibrary` accepts schema 1 and 2 and gains four readers. No Workbench file changed.

## Not verified

* Static reading only; nothing is RUNTIME OBSERVED.
* `same_script_order` links assume no branch replaces the costume in between.
* Global scripts started on entry are not followed; counted loops and computed operands stay
  unresolved (UNKNOWN).
* MI1 string bytes ≥ 0x80 are kept as raw bytes; their glyphs are not mapped.
