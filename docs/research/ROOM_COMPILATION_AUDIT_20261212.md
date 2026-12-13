# Faithful room compilation: audit, part 1 (MI1 Room 28 and the transparency question)

12 December 2026. Branch `claude/project-thread-cuq3wd`, built on `feat/create-layer-groups`
(which already contains `integration/research-into-workbench`, `main` and commit 7b4e90e).
Everything below was checked against the owner's original game files in a private workspace; this
document holds ids, counts and script text references only, no game data.

Evidence labels: ARCHIVE DECODED, ENGINE-SOURCE BACKED, SCRIPT-STATIC ALIGNED, RUNTIME OBSERVED,
AUTHORED, UNKNOWN. Anything not proven is marked *suggested*.

## 1. Transparency hypothesis: refuted for MI1, nothing wrong found in MI2

Hypothesis (owner): object images show holes because palette colours are treated as transparent.

New tool: `python -m scummbucket transparency-audit <game> --output audit.json --markdown audit.md
--room 28`. For every object state of every room it counts the pixels that use the room's
transparent index, the pixels that become see-through, and which strip codecs signal transparency.

| Game | Object states | Decoded | Empty | With a transparent-codec strip | With any see-through pixel | Opaque pixels that carry the transparent index |
| --- | --- | --- | --- | --- | --- | --- |
| MI1 DOS VGA floppy (v4) | 939 | 606 | 333 | 0 | 0 | 0 |
| MI2 DOS VGA (v5) | 1597 | 1047 | 550 | 556 | 556 | 0 |

* **MI1**: no object image in the whole game uses a transparent strip codec (its 3,175 strips use codecs
  1, 14-18 and 26-28: raw and the opaque "basic" codecs), so no pixel is ever see-through. Every Room 28 object
  (chandelier 335-340, fire 325-327, pirates 341-369, chain 370-372) decodes as a fully opaque
  rectangle (ARCHIVE DECODED). The transparent index is irrelevant in MI1: v4 rooms have no TRNS
  block and the engine's default (255) is only applied by the transparent codecs, which MI1
  objects never use (ENGINE-SOURCE BACKED: ScummVM `room.cpp` falls back to 255 without TRNS;
  `gfx.cpp` applies it only for codecs 34-38, 44-48, 84-88, 124-128, 149).
* **MI2**: 556 states have transparent strips, as expected for v5 sprites. In no state is the TRNS
  index present inside an opaque strip, so even a colour-keyed renderer would not punch holes; the
  decoder honours each strip's own flag (`opaque_pixels_with_transparent_index` is 0 everywhere).
  364 states are mostly see-through and 59 mix transparent and opaque strips; these are listed in
  the full audit (part 2) for a visual check, not as defects.

So the missing candle bodies and patron pieces in MI1 Room 28 do **not** come from transparency.
What the decoded frames do show: chandelier frames 338-340 (the far swing) are drawn mostly in
palette index 0 (black) with yellow flames and a blue hat outline, while frames 335-337 show the blue
candles and the pirate in colour. If the original shows colour in those three frames, the decoder
is wrong for them; if it shows the dark silhouette, the art is as stored. This needs the original's
look (owner screenshot of the far swing), recorded as UNKNOWN until then.

## 2. Held pose after a non-repeating pass: the drinker (objects 362-364)

What the scripts do (SCRIPT-STATIC ALIGNED, descumm of Room 28):

* entry starts local 204, which sets the first piece of every pirate group (341, 344, ... 365) to
  state 1 and starts local 210 (when `VAR_MACHINE_SPEED > 0`).
* local 210 loops for ever: picks a group `341 + 3 * getRandomNr(Var[163])`, then
  `if classOfIs(group, [134])` (class 6 set) starts local 209, else local 208; waits 24-42 jiffies.
* local 208 draws first, second, third, third, second, first (one frame each).
* local 209 plays forward (first to third) when the first piece is in state 1, else backward.
* `drawObject` sets the drawn piece to state 1 and every object with the same position and size to
  state 0 (ENGINE-SOURCE BACKED, ScummVM `o5_drawObject`), so the last piece drawn stays on screen.

Index classes (ARCHIVE DECODED): class 6 is set on 344, 350, 356 and 365 only. The drinker's group
(362) has no class 6, so the game plays local 208 and he **rests on 362** (seated, bottle down)
between passes; 363 and 364 (bottle raised) appear only during the 600 ms pass.

What was wrong: the kit took the first evidence run per object, which was local 209's forward
branch, for every group. The drinker therefore played 362, 363, 364 and held 364 (bottle raised)
until his next turn, so he "drinks most of the time". The owner's guess that the rest pose is the
bare background is ruled out: the Room 28 background has no pirate at that table, so hiding all
three pieces would remove him.

The rule, now in `suggested_keyframes()` (shared by Explore and Create):

1. One script per caller and argument binding. When the evidence records the branch a pass was
   started under, a `classOfIs` test on a passed argument is evaluated with the index classes
   (ARCHIVE DECODED; a script could change classes at runtime, which is not modelled). Evidence files
   built before this change have no branch record: the pass that needs no unevaluated condition is
   used and the description says "class test not in this evidence file (rebuild object-states)".
2. Passes take turns across the caller (all nine groups, whether 208 or 209), in argument order with
   a 550 ms gap (AUTHORED; the game picks at random).
3. A script with several branches for one binding (209: forward, backward) plays them in
   successive rounds, so class-6 groups alternate between their third and first piece.
4. Between passes the last piece drawn stays: the rest pose is what the pass ends on.

Tests: `tests/test_room_kit_held_pose.py` (sanitised shapes of the real evidence) and
`tests/test_script_loops.py::BranchRecordTests` (the call path now records `argument_names` and the
unevaluated conditions it sits `under`). **The owner must rebuild `object-states.json` once** for
rule 1 to use the class evidence.

## 3. Fireplace (objects 325-327): why it looks static

local 200 (started by the entry script, unconditionally) loops `drawObject(325 + getRandomNr(2))`
then `breakHere`: a random one of the three fire pieces every frame (SCRIPT-STATIC ALIGNED). The
counted-loop recogniser marks this loop UNKNOWN ("object is one of 325..327 (getRandomNr(2))"), so no
sequence reached the kit and the fire kept its first piece. Cause: missing keyframes, not wrong
roles.

Fixed: the evidence now records `random_draws` for a repeating loop that draws a random one of
several objects (pieces, random source, pass length from the loop's own timing), and the kit turns
each into a flipbook with one piece per pass. The order is one fixed draw (AUTHORED, seeded by script
and offset, so it is the same every time); the 100 ms pass is SCRIPT-STATIC ALIGNED with the
RUNTIME OBSERVED frame length. A piece repeating in consecutive passes gives the 200-300 ms holds the
owner saw. Other random flipbooks found the same way: MI1 Room 35 local 209 (10 pieces, 1 s),
Room 51 local 201 (3 pieces, 1 s), Room 78 local 200 (17 pieces, 100 ms). MI2 Room 44 local 201
draws one of a variable's possible values, not a random number, so it is not treated as random.

## 4. Chandelier (335-340) and other Room 28 scenery

* local 206 cycles 335 → 340 (one frame each) and the chain 370-372 alongside, for ever
  (SCRIPT-STATIC ALIGNED). It runs only when `Var[195] < 3` (before the story moves on) and
  `VAR_MACHINE_SPEED > 0`; the right-hand chandelier is part of the room background and never moves.
* local 207 (368/369, a pirate who flips once a second for 100 cycles) runs only when
  `VAR_MACHINE_SPEED == 2`. Global 1 (the boot script) sets `VAR_MACHINE_SPEED = 2` unconditionally
  (only a debug key changes it), so in a normal game it does run and the kit is right to show it
  (SCRIPT-STATIC ALIGNED). No option is needed.
* When `Var[195] >= 3`, local 204 sets 335-369 to state 0 and removes actor 3: the pirates leave.

## 5. Room-object hiding (commit 7b4e90e)

Kept. `tests/test_room_object_layers.py` covers it: objects skipped for lacking a packaged image
keep the room's own copy (the test fails on the code before 7b4e90e and passes now).

## 6. Same-spot pieces at the start of the preview (fixed)

The kit showed an animated piece from time 0 even when the arrangement had chosen a sibling for
that spot, so two opaque pieces were stacked until the piece's first keyframe (in Room 28 every
pirate group's second and third pieces). Now a piece the arrangement hides stays hidden until its
sequence first changes it (`room_kit_assembly.hidden_until_first_change`, test in
`tests/test_room_kit_held_pose.py`).

## 7. Rooms most likely affected (first pass, new evidence and kit, default phase)

* Same script-choice or branch problem: MI1 12 (box 145-147 mixes locals 202 and 203; box 150-152
  mixes global 91 and local 201).
* Two pieces of one spot visible at once (symptom d): MI1 12 (150 + 152), 37 (484 + 485 at start),
  89 (283 + 287 at start); MI2 9 (77 + 84 at start), 105 (1139 + 1142), 107 (1147 + 1150,
  1148 + 1152 at start).
* Range movers whose passes should chain (from one position to the next): MI1 86 (873-877,
  878-882, local 201 moves between any two of five positions).
* Remaining rooms of the owner's heuristic list (MI1 11, 23, 50, 76, 79, 81, 82, 89; MI2 14, 28, 44,
  69, 79, 104, 105, 106) are covered by the full audit in part 2.

## 8. Full audit (part 2)

`python -m scummbucket room-kit-audit <game> --evidence object-states.json --transparency audit.json
--output report.md` runs the same assembly as Explore and Create on every room and lists (a)
resting pieces of passes that do not repeat, (b) transparency outliers, (c) objects shown all the
time that only a later or conditional script turns on, objects animated by more than one script,
and sequences from different scripts visible together on overlapping areas, (d) pieces of one spot
visible together. Reports: [MI1](ROOM_KIT_AUDIT_MI1_20261212.md), [MI2](ROOM_KIT_AUDIT_MI2_20261212.md);
transparency: [MI1](TRANSPARENCY_AUDIT_MI1_20261212.md), [MI2](TRANSPARENCY_AUDIT_MI2_20261212.md).

What it shows, and what is decided:

* **(a)** Room 28's groups and fire now return to their start piece. Passes that end on another piece
  (MI1 11, 12, 86, 89) or on nothing (MI1 11 133-137, 76, 78, 89; MI2 9, 107) are what the scripts'
  last drawObject/setState leaves: kept, *suggested*, each needs one look at the original.
  MI2 105 (1137, 1139, 1142) rests with three pieces visible: listed for a look.
* **(c) conditional objects** are mostly a judgement call: the default "Typical view" shows every
  object's first image unless a script or cover rule hides it, while "As the game starts" shows only
  what the index and entry scripts show. Both already exist as a labelled, user-switchable
  arrangement (Room layers), so the default is unchanged; the list says which objects differ.
  MI1 Room 39 and 58 stand out: whole sets of pieces turned on by alternative locals (200 or 201)
  are all shown because the default phase lets both branches pass.
* **(c) multi-script and overlaps** and **(d) stacked pieces**: MI1 12, 37, 39, 58, 89; MI2 9, 88,
  105, 107. Not changed blindly: which piece the engine draws on top for opaque same-size objects
  depends on object order, not modelled. Each needs a reference screenshot.

Limitations: runtime class changes are not modelled; the turn order of random callers and random
flipbook order are AUTHORED; nothing here is RUNTIME OBSERVED except the frame length (Room 7).

## 9. Objects the scripts hand away or pick up (MI1 Room 28 mugs; supersedes the draw-order rule)

**Finding (owner, Create):** deleting the mug layers (objects 373-377) fixed the patron's chest. The mugs are 16x16 solid pieces whose boxes lie inside the patrons' boxes.

**Evidence (ARCHIVE DECODED + SCRIPT-STATIC ALIGNED):**
- The index gives every object owner 15 (in the room) and state 0, in MI1 (all 939 objects; MI2 not checked). So ownership is entirely script-driven.
- Room 28's entry script loops over 373-377 and sets state 1 (and class 24/18/140) only where `getObjectOwner(Local[0]) == 15`.
- Global 119 (started by the boot script, global 1) calls `setOwnerOf(object, 0)` on 402, 410, 630, 586, 331 and the mugs 373-377 (offsets 320-336) after the intro: the mugs are nobody's, so the entry loop never turns them on.
- Global 1's `pickupObject(373)` (offset 2952) is in the boot script's table of start-at-room cases (`Local[0] == 456` loads room 28, sets Var[195] = 3, picks the mug up): a warp setup, not the normal start. It is not used as evidence.
- The mugs have no entries in sequences, entry_states or room_phases for room 28.

**Rule (`room_kit_ownership`, shared by Explore's Assembled view and Create's "add room objects", SCRIPT-STATIC ALIGNED):** an object starts hidden (not drawn at room entry) when
1. a constant `setOwnerOf(object, owner != 15)` is in a global script that the boot script starts or chains (the game-start setup), or
2. the room's own entry script runs a constant `pickupObject(object)` / `setOwnerOf(object, owner != 15)` whose guards all hold in the chosen room phase (owner tests count as holding; a condition on a variable the phase does not fix does not, so an uncertain operation hides nothing).

Not used (listed as UNKNOWN in the audits): `pickupObject` in global 1 itself (warp table), globals that run later in the story (MI1 104, 130, 93, 56, 164...), verb scripts (the player picking things up), other rooms' locals, variable operands.

Hidden objects stay in the layer list, so a layer can be shown again, and the Room kit panel has a checkbox "Show objects the scripts give away or pick up" (suggested/AUTHORED, default off). Arrangement "Everything" still shows them. An object the user chose a state for, or that a sequence animates, is never hidden by the rule.

**Rooms the rule changes:** MI1 28 (mugs 373-377), 30 (sword 402, shovel 410), 41 (hunk of meat 331), 42 (fabulous idol 586), 53 (vase 630); all had images and showed as permanent scenery before. MI1 room 20 (277, 292) and MI2: none with an image. MI2 has no start-setup global with ownership writes outside the boot script's own warp table, so MI2 rooms are unchanged and their ownership operations are listed as UNKNOWN in section (f) of the MI2 audit.

**Room 28 patron chest:** unchanged by the fix except that the mug rectangles are gone (render compared before/after; patron pieces and order identical, tested with room 28 shapes).

**Draw-order rule (section 8 addendum, now opt-in):** the earlier "script-drawn above static pieces inside their box" rule is not needed for Room 28 once the mugs are not drawn. It stays in the code as an AUTHORED option, **off by default** (checkbox in the panel, `draw_order="scripts"`); section (e) of the kit audits lists where it would change anything. No other case is known that needs it.

## 10. Reference screenshots of the original room 28 (owner, ScummVM captures; not committed)

Two captures of the original game's room 28 (left half with the chandelier pirate, and the camera-scrolled right half with the fireplace and the three seated pirates; the second one is **also Room 28**, not another room). Evidence level RUNTIME OBSERVED (owner's capture); the numbers below are PIXEL comparisons of one capture against decoded images.

- **Chandelier frames 335-340:** frame 336 against the capture (resampled to native size): mean absolute colour difference 3.4 of 765, every pixel within 60, so the decode is pixel-faithful, black chandelier arms included. 335, 337 and 338-340 are other swing positions than the capture (differences 63-87, as expected); they use the same decoder and codec, and frames 339-340 show the chandelier tilted and mostly in shadow. The far-swing frames themselves are still **unobserved** in a capture, but nothing suggests a decode fault: the transparency hypothesis stays refuted (MI1 objects have no see-through pixels).
- **Black pirates:** the capture shows the same black coats, hats and boots (centre-table pirate, the black shapes beside the striped-shirt man). They are the original art, **not a defect**. Closes the "black silhouettes" open question above.
- **Mugs:** the capture shows no standing mugs on the long table where mugs 376/377 sit ([384,104], [472,104]) or at any of the five mug positions (the pirates hold their own tankards in their sprites). That is observed confirmation that all five mugs 373-377 are not part of the picture at the start. The draw-order opt-in is therefore not needed for room 28.
- **Fireplace and candle chandelier** in the second capture match the kit's pieces (325-327, 368/369) by eye; not pixel-compared (the fire flickers at random).
