# MI1 room leftovers: rooms 15, 51, 60 and 36 (8 December 2026)

Branch `research/room-leftovers`, from `integration/research-into-workbench` at `925ec13`
(room fixes round 2 included). Game: The Secret of Monkey Island, DOS VGA floppy (`monkey`,
SCUMM v4), `FIXTURE\GAMES\MonkeyIsland_DOS_VGA`. Disassembly: ScummVM Tools 2.9.0 `descumm`
with the project's v4 flags. Engine semantics: ScummVM tree `TOOLS\ScummVM-P4-Trace`, read,
not copied. No game data, disassembly or capture is committed.

Code change: camera instructions are now decoded and kept in the evidence (see the end).

**Runtime check: BLOCKED.** I loaded the owner's MI1 save in ScummVM 2026.4.0 and opened the
debugger (Ctrl+Alt+D) to run `room 15`, `room 51` and `room 36`, but typed keystrokes did not
reach the debugger console from the desktop-control tool, so no capture was taken. The save file
was not modified (timestamp unchanged, 21 November 2026). Every answer below is therefore
SCRIPT-STATIC ALIGNED, ENGINE-SOURCE BACKED or ARCHIVE DECODED, never RUNTIME OBSERVED. A manual
`room N` in the ScummVM debugger is the quickest way to confirm them.

Engine references used throughout:

| Meaning | ScummVM file and function |
| --- | --- |
| drawObject sets state 1 and clears same-rectangle peers | `script_v5.cpp` `ScummEngine_v5::o5_drawObject` |
| RoomScroll sets and clamps VAR_CAMERA_MIN_X/MAX_X | `script_v5.cpp` `ScummEngine_v5::o5_roomOps` (SO_ROOM_SCROLL; v4 reads the subopcode first, only v3 reads the parameters before it) |
| Default camera limits before the entry script | `room.cpp` `ScummEngine::startScene` |
| Camera centre clamped to the limits | `camera.cpp` `ScummEngine::setCameraAt`, `moveCamera` |
| animateCostume values ≥ 244: chore = 0x3F − (anim >> 2) + 2, direction = oldDirToNewDir(anim & 3) | `actor.cpp` `Actor::animateActor`; `util.cpp` `oldDirToNewDir` (0→270, 1→90, 2→180, 3→0) |
| Costume animation selector = frame × 4 + old direction of the current facing | `costume.cpp` `ClassicCostumeLoader::costumeDecodeData` |
| ActorOps Init() is `initActor(0)`, which keeps the facing | `script_v5.cpp` `o5_actorOps`; `actor.cpp` `Actor::initActor` |
| stopScript stops every running instance of that script | `script.cpp` `ScummEngine::stopScript` |
| delayVariable counts in jiffies (1/60 s) | `script_v5.cpp` `o5_delayVariable`; `scumm.cpp` `decreaseScriptDelay(delta)` |

## 1. Room 15 (fork): the river

**Answer.** In a normal visit (dam not yet blown) objects **187 and 188 stay at state 0 and are
not drawn**. Their images are the blown-dam flood art: drawn over the intact background they open
the dam and show holes that only the post-blast water tiles fill. The water is two three-frame
loops, both running from the entry script:

| Script | What it draws each frame (one breakHere per frame, loops forever) |
| --- | --- |
| local 201 | frame 0: 195, 198, 201; frame 1: 196, 199, 202; frame 2: 197, 200, 203 |
| local 202, `getState(187) == 0` (normal visit) | offsets 0–5 of each group of 14: frame 0: 204–209; frame 1: 218–223; frame 2: 232–237 |
| local 202, `getState(187) == 1` (after the dam) | offsets 2–13: frame 0: 206–217; frame 1: 220–231; frame 2: 234–245 |

Every drawn object goes to state 1 and its same-rectangle peers to state 0 (195/196/197 share
(0,104) 24×40; 198–200 share (32,96) 80×16; 201–203 share (48,112) 48×16; 204+k, 218+k and 232+k
share a rectangle for each k). So local 202 **does** run in a normal visit, but only the six tiles
near the dam (x 152–232, y 80–104); the gushing tiles at offsets 6–13 (x 224–312, y 112–144) belong
to the post-blast room only.

Who sets the branch: global 44 (the dynamite cutscene) is the only script that writes 187/188;
at its end it does `setState(187,1)` and `setState(188,1)` (also 68, 69, 567–574, 584 in other
rooms). The entry script reads the same state: with 187 at 1 it sets box flags 128 on boxes 0–3,
otherwise 0.

Evidence: SCRIPT-STATIC ALIGNED (room 15 entry, locals 201 and 202, global 44); object rectangles
and initial states ARCHIVE DECODED (all 0); peer clearing ENGINE-SOURCE BACKED; the composite
renders described here were made from archive images. Frame length for MI1 is not measured: the
Room 7 figure of 6 jiffies per frame is MI2 and stays RUNTIME OBSERVED for MI2 only; using it here
is AUTHORED.

Workbench values: pre-blast phase = 187, 188 hidden; three-frame cycle as in the table (one frame
per breakHere); post-blast phase = 187, 188 at state 1 plus the offsets 2–13 cycle.

## 2. Room 51 (circus tent): the left strip

**Answer. The strip x 0–63 is never on screen.** The entry script runs
`RoomScroll(224,272)` and `setCameraAt(224)` unconditionally, before its first breakHere. The room
is 432 wide, so the camera centre is held to 224–272 and the view to **x 64–432** (the default
limits from `startScene` would have been 160–272). No other room-51 script and no global script
writes VAR_CAMERA_MIN_X (Var[17]) or VAR_CAMERA_MAX_X, or runs another RoomScroll; local 207's
`actorFollowCamera(VAR_EGO)` stays within the same limits. The eight single-colour strips are art
the camera never shows.

Evidence: SCRIPT-STATIC ALIGNED values (entry script; grep of every MI1 global and every room-51
script); clamping ENGINE-SOURCE BACKED. Across all MI1 entry and local scripts there are 10
RoomScroll, 8 setCameraAt and 13 actorFollowCamera instructions, all with descumm text agreeing.

Workbench values: camera centre min 224, max 272, initial 224; visible x 64–432 (first view 64–383).
The new `camera_view` helper returns exactly this.

## 3. Room 60 (gym): Captain Smirk's head and the training fight

**Head.** Smirk's head is **limb 9** of costume 107 (a 12×10 cel; rendering the init pose with and
without limb 9 removes exactly the head). It is set only in the selectors for **facing 90**
(old direction 1): init animation 1 puts limb 9 at command position 2; stand animation 3 only
resumes limb 9 (0x7A) and keeps that position; talk animation 4 runs a 10-cel loop on limb 9 and
talk-stop 5 puts it back at position 2. In the facing-270 selectors, animation 1 sets limb 1 only
and the fight animations are empty, so **a facing-270 Smirk has no head**. That is the Workbench's
current result.

Global 110 is what turns him the right way. Global 57 calls `startScript(110,[8,3,194,123,60])`
right after Smirk walks back on with the machine. Global 110, case 8: `Costume(0)`, put actor 3 in
room 60 at (194,123), `animateCostume(3,249)` (chore 3, change direction immediately, to 90),
`ActorOps(3,[Init(),Costume(107),TalkColor(10)])`, `animateCostume(3,3)` (stand). Init keeps the
facing, so he ends at facing 90 with init then stand, which includes the head.

**Chain, global 57 from `loadRoom(60)` at 0x1039** (costume 22 is plain Smirk, set at 0x008A in
room 43; 107 is Smirk with the machine):

1. Actor 3 (costume 22) put at (140,123), `248` (face 270 at once); Guybrush (actor 1) at (67,123),
   `249` (face 90). Guybrush walks to (134,123), Smirk to (200,123); wait for Smirk; `244` (turn
   to 270); 2 frames; "OK, ya maggot…".
2. `startScript(110,[0,1,134,123,60])`: Guybrush becomes costume 44 at (134,123), `248`, then stand 3.
   `animateCostume(1,12)`, 5 frames.
3. Two solo exchanges: `startScript(98,[1,0,Var[105]])` with Var[105] = getRandomNr(5)+1 (1–6;
   getRandomNr is inclusive), waiting for 98 to end each time; then `98[1,0,3]`.
4. Smirk's lines, `98[1,0,3]` twice, more lines; Smirk walks to (210,123), turns 270, 2 frames;
   lines; sound 50 with "THE MACHINE"; delay 30 jiffies; Guybrush speaks while Smirk walks to
   (400,123) (off the 320-wide room); delay 60 jiffies; `ActorOps(3,[Costume(107),Sound(23)])`;
   Smirk walks to (194,123); "Yikes!".
5. `startScript(110,[8,3,194,123,60])` (above: facing 90, init, stand). "Come at me…".
6. `startScript(139,[])`: Smirk's coaching loop, a random line of five each time the previous
   message ends (talk animations 4/5 on actor 3 throughout).
7. 20 exchanges `98[Var[268]=1, Var[269]=3, Var[105]=1–6]`, each waited for; `stopScript(139)`.
8. "Hours later" (room 0), back to room 60, exchanges `98[1,3,1–6]` until no message is showing,
   "More hours later", `98[1,3,3]`, then the insult lesson dialogue.

**Global 98(attacker, defender, move[, extra])**: sets four animation numbers from the move, then in
one frame `animateCostume(attacker, A1)`, `animateCostume(attacker, A2)`,
`animateCostume(defender, D1)`, `animateCostume(defender, D2)` (the second of each pair overrides
the limbs it defines; limbs it leaves alone keep the first), then six frames, each starting a
random sound 38–41 and a breakHere. So one exchange is 6 frames plus the caller's wait frame.

| Move | Attacker A1, A2 | Defender D1, D2 |
| --- | --- | --- |
| 1 | 6, 14 | 7, one of 15/14/16 (getRandomNr(2)) |
| 2 | 6, 16 | 10, one of 15/14/16/15/16 (getRandomNr(4)) |
| 3 | 11, 16 | 11, 15 |
| 4 | 11, 14 | 8, 15 or 16 |
| 5 | 6, 17 | 7 or 8, 17 |
| 6 | 11, 17 | 7 or 8, 17 |
| 7 | 6, 16 or 14 | 7, 15 |
| 8 | 6, 16 | 7, 13 |

With a nonzero fourth argument A1 and D1 become 2 and global 85 is started; the gym calls never
pass one. In the machine fight Smirk (costume 107, facing 90) is the defender and gets D1 from
{7, 8, 10, 11} and D2 from {13, 14, 15, 16, 17}. All of these define limb 9 at facing 90 (some cels
are 0x7B, the head hidden for that frame).

Evidence: SCRIPT-STATIC ALIGNED (globals 57, 98, 110, 139); limb contents ARCHIVE DECODED
(costume 107 selectors); facing and animation semantics ENGINE-SOURCE BACKED. Frame length
AUTHORED for MI1 (see question 1). Which random branches play is runtime-only.

Workbench values: actor 3, costume 107, (194,123), facing 90, animation 1 then 3; talk 4/5; fight
pairs as in the table.

## 4. Room 36 (mansion exterior): the poodles

**Animation local 202 starts.** Local 202 is started five times on entry (recursive starts, only
while Bit[15] is 0), each with (animation, frames): **(4, 7), (5, 15), (6, 11), (7, 14), (8, 12)**.
Each instance loops: wait getRandomNr(20)+20 = 20–40 jiffies, `animateCostume(3, animation)`, hold
for `frames` breakHeres, repeat. The hold equals the animation's longest limb run, and each is a
one-shot on its own limbs only (the rest are 0x7A resumes): 4 → limb 4, 5 → limb 5, 6 → limb 6,
7 → limb 7, 8 → limbs 9, 10 and 11. Five independent dogs-and-parts gestures, each ending on its
last cel, which is a standing (awake) pose.

**Asleep pose.** **Animation 1 (the init frame) at facing 180** is the asleep pose: the final cels
of animation 13 (the falling-asleep one-shot local 201 plays after the drugged meat) render
pixel-identical to animation 1. On a later visit with Bit[15] set, local 200 does
`ActorOps(3,[Init(),Costume(19),Width(64),Scale(255)])`, `animateCostume(3,250)` (facing 180),
puts actor 3 at (68,142) and starts no 202, so the dogs stay in that pose. The object name changes
to "sleeping piranha poodles".

Local 201 (meat, object 331): Guybrush costume 46 throws (6 frames, then 12); `stopScript(202)`
(all five instances); animation 9, delay 60 jiffies; 10, delay 60; 11 (looping, eating), delay 120;
if the meat has class 134 (drugged): Var[116] = 10, Bit[15] = 1, animation 13 and 15 frames
(its longest limb), boxes 0–5 unlocked, object 476 drawn and the notice printed; otherwise the
five 202 instances start again.

So the Workbench's "both poses" is the init frame (asleep) layered with the awake gestures. In a
normal visit the init frame shows for the first 20–40 jiffies, then each limb group switches to
its gesture and keeps the standing last cel.

Evidence: SCRIPT-STATIC ALIGNED (room 36 entry, locals 200–202); costume 19 selectors and the
pixel comparison ARCHIVE DECODED; timing units ENGINE-SOURCE BACKED. Whether the lying pose is
visible for those first frames is not observed.

Workbench values: normal visit = animation 1 at facing 180, then the five (animation, frames)
loops with a 20–40 jiffy random wait before each; asleep = animation 1 at facing 180, static.

## Code: camera instructions in the evidence

`script_relationships.scene_event` now decodes `roomOps` SO_ROOM_SCROLL (`roomScroll`, min/max
operands), `setCameraAt` (x) and `actorFollowCamera` (actor) as `kind: "camera"` events at
descumm-verified starts. `script_scene_evidence.room_context` lists them under `camera`, and
`camera_view(camera, room_width)` returns the clamped camera-centre range, the default range and
`visible_x`. On MI1 it finds constant limits for rooms 19, 33, 34, 51 and 61 (only 51's is
unconditional). Other roomOps subopcodes are unchanged (`other`). The evidence schema string is
unchanged; the field is additive. Not yet wired into the Workbench (Workbench thread).
