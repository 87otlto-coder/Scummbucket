# C1 MI1 pilot — archive-backed classification evidence

**Date:** 2026-12-05  
**Game:** The Secret of Monkey Island  
**Edition:** Original English DOS VGA floppy  
**Branch:** `feature/c1-asset-intelligence`  
**Evidence register:** [`MI1_C1_PILOT_EVIDENCE.json`](MI1_C1_PILOT_EVIDENCE.json)

This pilot applies the C1 v2 model to real archive resources. It is a bounded classification experiment, not a whole-game classification pass. The evidence register contains metadata, source offsets and hashes only. It contains no extracted game media or original archive bytes.

## 1. Source identity and archive inventory

The supplied `monkey.zip` was read without modification.

| Check | Result |
|---|---|
| ZIP SHA-256 | `8eccc094ed123c0015185bde6e2ba8b3e2d5f76ce711f1b18313c0fb0ab319b7` |
| ZIP entries | 12 |
| ZIP CRC check | Passed |
| `000.LFL` size | 8,357 bytes |
| `000.LFL` MD5 | `15e03ffbfeddb9c2aebc13dcb2a4a8f4` |
| Edition fingerprint | Matches the supported English DOS VGA floppy index in `archive_v4.py` |

The archive SHA-256 matches the fingerprint recorded in `docs/M5_IDENTIFICATION.md`. The four disk-member SHA-256 values are recorded in the evidence register where relevant.

I independently rechecked the ZIP, the `000.LFL` fingerprint, all four encrypted disk-member SHA-256 values, and the eight selected resource-chunk hashes in this session. The resource slices match after applying the documented v4 XOR decryption (`0x69`); hashing the encrypted ZIP member slices directly does not produce the same values. The eight verified slices are Costume 1, Costume 57, Costume 89, Sound 110, Sound 160, Room 39, Object 539's OI chunk and Object 539's OC chunk.

A read-only reproduction of the v4 index and disk-offset parsing produced:

| Directory | Slots | Located | Unused | Unresolved |
|---|---:|---:|---:|---:|
| Rooms (`0R`) | 99 | 83 | 16 | 0 |
| Global scripts (`0S`) | 199 | 170 | 3 | 26 |
| Sounds (`0N`) | 199 | 109 | 75 | 15 |
| Costumes (`0C`) | 199 | 120 | 73 | 6 |

The 47 unresolved directory offsets remain unresolved. This pilot does not alter or repair them.

**Execution qualification:** The current chat runtime did not contain the ScummBucket Windows worktree or the external `descumm` executable, so neither was executed here. The user supplied descumm outputs for Object 539's OC chunk and Room 39 local scripts 200, 201, 210 and 213. All five corresponding binary chunks were independently matched byte-for-byte against their exact slices in the decrypted, fingerprinted archive. The descumm executable SHA-256 was not supplied, so its build provenance remains incomplete.

## 2. Costume 1 — verified Guybrush reference

**Source:** `DISK01.LEC`, offset 639,219, length 11,052  
**Resource SHA-256:** `845ee38d9d396673dcbd5dc95343ced8046d3e7d12e63c85a99c6586eca9dd69`

The COST header identifies the 16-colour format and a maximum animation slot of 51. The bounded selection-table pass found:

- 45 populated animation/direction entries;
- 7 empty entries;
- 0 selection decode failures.

The existing M5 annotation remains **verified** as `character` / Guybrush. Its evidence states that boot script 1 at offset `0x07E3` initializes actor 1 with costume 1 and the name Guybrush. The prior native Room 39 comparison for animation 1 facing 180 matched all 524 changed pixels.

Those private runtime/disassembly findings were preserved from M5; they were not rerun in this pilot. The new COST inventory gives us the full set of selection slots to review rather than relying on a single reference pose.

## 3. Costume 57 — cannon hypothesis

**Source:** `DISK04.LEC`, offset 888,898, length 2,993  
**Resource SHA-256:** `006aa4d75067acd2ec4e158effa62b2e6aa2ba8a3ead8c2a454f5066ea7aa6cd`

The COST header identifies the 16-colour format and a maximum animation slot of 30. The bounded selection-table pass found:

- 9 populated animation/direction entries;
- 22 empty entries;
- 0 selection decode failures.

Animation 3 facing 180 contains two limb ranges:

| Limb | Start | Encoded length | Hold-last |
|---|---:|---:|---|
| 0 | 1 | 2 | Yes |
| 1 | 4 | 14 | Yes |

The longer limb range has 15 cursor positions and begins with three blank-cel commands before its drawable sequence. A native-pixel preview shows a cannon-shaped body with small projectile/smoke-like elements.

**Classification decision:** retain `semantic_class=animated_prop` and the cannon display label as **suggested**. Add a separate selection-level `behavior=frame_sequence` claim as **verified** because the encoded limb ranges and cursor sequence are directly present in the COST resource.

Do not claim original room usage, script control, a gameplay trigger, or original frame timing. The hold-last flags describe the encoded cursor ranges; they do not, by themselves, prove how often the game selects the animation.

## 4. Costume 89 versus Font 4

### Costume 89

**Source:** `DISK02.LEC`, offset 579,385, length 4,079  
**Resource SHA-256:** `2b878414545ff3989e119bf944aba58bc3f8ff6b17c15319efa323eca4d9ede8`

The COST header identifies the 16-colour format and a maximum animation slot of 58:

- 13 populated animation/direction entries;
- 46 empty entries;
- 0 selection decode failures.

Animation 6 facing 180 contains three limb ranges, each with six cursor positions and the hold-last bit set. The preview contains a red text-like graphic. The exact text and original purpose remain unresolved.

**Classification decision:** preserve `special_purpose_sprite` as **suggested**. This resource is a CO costume chunk. It is not one of the separate 90x.LFL font resources.

### Font 4

**Source:** `904.LFL`, 4,368 bytes  
**Resource SHA-256:** `9c90c965b6f110a057cc7524e044984123b3940dcba81c6487abe7388b29a415`

The v4 font decoder reports:

- 2 bits per pixel;
- 15-pixel font height;
- 256 declared character slots;
- 100 populated and decoded glyph pointers.

For an independently inspectable glyph example, code 65 decodes to 15×13 pixels with a 15-pixel advance.

**Classification decision:** Font 4 is structurally verified as a font resource. Its specific usage role (dialogue, credits, UI, etc.) is not assigned by this pilot. Costume 89 and Font 4 remain separate identities with separate decoders and provenance.

## 5. Opening credits — Sounds 110 and 160

### Sound 110

**Source:** `DISK01.LEC`, offset 69,070, length 33,301  
**Resource SHA-256:** `dccb958dc3f573908ae9c5f2dd52f43d67ec23af06b353d8c359208a6158fdd2`

The SO wrapper contains direct leading hardware children:

- WA / PC Speaker: 11,565 bytes;
- AD / AdLib: 21,474 bytes.

A complete nested SO follows and contains an additional WA child (162 bytes) and AD child (35 bytes). The next child begins at offset 33,248, declares 256 bytes, but only 53 bytes remain inside the parent. Strict traversal therefore fails at the malformed tail.

The existing bounded-prefix recovery intentionally keeps only the complete direct leading WA and AD chunks and retains the malformed diagnostic. It does not search past the parent boundary or silently promote nested partial results.

### Sound 160

**Source:** `DISK04.LEC`, offset 927,421, length 23,354  
**Resource SHA-256:** `b573cd2cc54ffa95da34b80775bd2f10f008f8d18079eb17a0372032ea86abd1`

Sound 160 is a direct RO chunk, mapped by the v4 adapter to a Roland MT-32 rendition.

### Music identity evidence

The existing verified v1 annotations and M5 disassembly report identify both resources as opening-credits music:

- Boot script 1 assigns Var[87] = 110 in the non-card-4 branch.
- Boot script 1 assigns Var[87] = 160 in the card-4 branch.
- Global script 149 starts Var[87] at `0x001D` or `0x01A3` and waits for completion at `0x0A2E`.

These script findings are preserved as legacy evidence and were not re-disassembled during this pilot. The pilot validates archive structure and hardware tags; it does not rerender or claim new playback verification.

## 6. Room 39 — Object 539

**Room source:** `DISK03.LEC`, offset 308,937, length 148,926  
**Room-chunk SHA-256:** `7dfbf2093ac298f3f803556bd973f9fb53be0f1aafb9200b4411124983a32c81`

Room 39 has a 640×144 background, one parsed palette-cycle record (id 1, rate 4914, colors 192–207), and 55 OI / 55 OC chunks plus 14 LS chunks.

Object 539 has matching room-bundle resources:

| Resource | Offset | Length | SHA-256 |
|---|---:|---:|---|
| OI image | 413,886 | 760 | `980d47bd0ed502ad1de213dca02dbeda017a5cff6b2034e22cb7c1e43d0214f8` |
| OC code | 451,029 | 94 | `22d9403c763080a3e0a8ac26c26fd342f1c3e8fb97aa9d6607a11dc8d57131d0` |

The OI payload decodes to one 40×24 bitmap with one ZP01 mask plane. The OC chunk contains the strings `cluster of eyeballs` at decoded source offset 451,061 and `I'd rather not touch it.` at offset 451,097.

### Full object-code handler disassembly

The v4 small-header object record has a 19-byte header followed by its verb-entry table at chunk-relative offset 19. The full supplied descumm disassembly now establishes the complete handlers:

| Verb entry | Entry point | Decoded handler |
|---|---:|---|
| 9 | 58 | `startScript(210,[VAR_ME]); stopObjectCode()` |
| 10 | 65 | `stopObjectCode()` |
| 90 | 52 | `Var[181] = 9; stopObjectCode()` |
| `0xFF` fallback | 66 | Guybrush says `I'd rather not touch it.`, then stops |

The fallback is a default response, not the verb-9 response. Verb 9 explicitly dispatches to local script 210 and passes the invoking object ID. Verb 90 writes Var[181]; scripts 210 and 213 do not read it. The follow-up below establishes its shared preferred-verb/UI use.

### Follow-up — Var[181] and the object-preferred interaction verb (2026-12-05)

A read-only inspection of the original fingerprinted ZIP rechecked the five previously recorded OC/LS hashes and walked the v4 room and script directories. It inspected 939 located OC chunks, 376 LS chunks, 83 EN chunks, 83 EX chunks and 170 located global SC chunks. Twenty-six nonempty global-script directory references did not resolve to a valid SC chunk in this bounded scan; these are not claimed examined.

Using the v4 OC verb table beginning at offset 19, 184 object records in 38 rooms have a verb-90 entrypoint containing the same immediate assignment Var[181] = 9 followed by stopObjectCode. Fifteen are in Room 39: object IDs 526, 528, 529, 530, 531, 532, 534, 536, 537, 539, 541, 543, 544, 545 and 546. This is an entrypoint-anchored exact handler match, not a raw operand search or a count of all possible writes to Var[181].

The following additional static instruction sequences were checked against the pinned ScummVM v4/v5 opcode implementations:

| Global script | Disk offset | Size | SHA-256 |
|---|---:|---:|---|
| 22 | 64,043 | 824 | d9e5ef7ba87cf7ea8842a09c45c5b1f5ed976689a0d4d7d4c0b5e880d1274905 |
| 23 | 64,867 | 351 | 34f3fd6fbd940dff13be944ef81b634c6b02027af8ce4912de48d3f514aeb0dc |

Both are in DISK01.LEC. Offsets below are relative to the complete SC chunk including its six-byte header.

- Script 22, offset 0x00B4: verbOps defines verb 9 with the text name Look at.
- Script 23, offsets 0x012E–0x014C: clears Var[181], copies Local[0] into Var[7], invokes the selected object's handler 90 via startObject(Local[0],90,[]), tests whether Var[181] is nonzero, and conditionally sets the indicated verb's color to 14. The zero branch skips that color operation and both paths copy Var[181] to Var[186].
- The exact matched object handlers therefore return a preferred verb ID through Var[181]; for object 539 that ID is 9 (Look at). Script 23 consumes the value for UI verb coloring. The name "preferred verb" is a descriptive interpretation of the demonstrated use, not an original symbol or an exhaustive account of all uses.
- The source reference is ScummVM commit 30b11db12b7e68ee801e0a7f9ae54cd4196aae3f, engines/scumm/script_v4.cpp (inherited opcode table) and script_v5.cpp (o5_move, o5_startObject, o5_notEqualZero, o5_verbOps, jumpRelative). This is a bounded static decode, not a full descumm run or runtime observation.

The evidence establishes shared interaction-interface handling rather than a maze-specific eye-direction or animation controller. No further navigation-puzzle reverse engineering is necessary for the current asset classification. Object 539's existing classification and v2 register remain unchanged. Runtime layout selection, final state, and live verb invocation remain unobserved in this chat: ScummVM and descumm are unavailable in the chat execution environment. Do not claim a runtime pass or a complete Var[181] cross-reference analysis.

### Verified Room 39 local-script inputs

All four supplied local-script chunks were independently matched byte-for-byte against the decrypted, fingerprinted `DISK03.LEC`. The offsets below point to the start of each complete `LS` chunk, including its chunk header.

| Script | Archive offset | Length | SHA-256 |
|---|---:|---:|---|
| 200 | 452,480 | 1,566 | `62de695e4255c9c19899dc54e57e86fc19c002610c051bba144d12cb141dab8b` |
| 201 | 454,046 | 1,504 | `7c1d0b9bf70c219c64a2e8a19a38d8cb1eadabf6acec7c9b0bba7046353457eb` |
| 210 | 456,795 | 960 | `a4b6796e6659641abd9cdf39c003a76c930222868e18699fa1413f692b81c8b5` |
| 213 | 457,804 | 59 | `4ad299b4027b4114242ef0563aba3bac49017e6a5d4a924667785731f9aa2f17` |

The earlier three unaligned `1B 02` byte-pattern hits are now resolved as actual instruction operands:

- Script 200 offset `0x012B`: Object 539 argument to `startScript(213,[539,0])`.
- Script 200 offset `0x04EF`: object argument to `drawObject(539,11,13)`.
- Script 201 offset `0x0158`: Object 539 argument to `startScript(213,[539,1])`.

These are verified static references, not proof that a particular randomized branch ran.

### Script 210 — interaction response sequence

Object 539's verb-9 handler starts script 210 with `VAR_ME`. Script 210:

1. Updates Var[169] to Local[0] when the object ID differs.
2. Increments Var[290].
3. Selects a Guybrush response by the resulting Var[290] value.

The response sequence progresses from disgust (for example, “Gross.”, “Yuck.” and “Creepy.”) through eventual approval (“Actually, this one's not so bad.”, “Neat!”, “Cool!” and “Gnarly!”). Values 1–25 have explicit branches; values not matched by those branches fall through to “If I don't get out of here soon, I think I'm going to lose my mind.” The initial value of Var[290] is not established by these scripts.

**Disassembly defect:** the branch at code offset `0x020C` tests Var[290] == 18, prints “Gratuitous and morbid.” and jumps to the end. The next branch at `0x022F` tests Var[290] == 18 again. It is unreachable: if the value is 18, the earlier branch has already exited; if it is anything else, the second test fails. The embedded line “This really makes my skin crawl.” is therefore never selected by this control flow. Preserve this as an original-script quirk; do not silently repair it.

Both Room 39 layout scripts later test `getState(Var[169]) == 0` and clear Var[169] to zero. Together with script 210's object-ID assignment, this shows that Var[169] is used as an object reference which is cleared when that referenced object is inactive. Its wider use elsewhere in the game has not been traced.

### Script 213 — side-selective object cleanup, not animation

Script 213 receives Local[0] as an object ID and Local[1] as a side selector. It obtains the object's X coordinate and applies this logic:

| Local[1] | Condition | Action |
|---:|---|---|
| 0 | X < 320 | `drawObject(Local[0],100,0)`, then `setState(Local[0],0)` |
| 0 | X ≥ 320 | Stop without changing the object |
| 1 | X ≥ 320 | `drawObject(Local[0],100,0)`, then `setState(Local[0],0)` |
| 1 | X < 320 | Stop without changing the object |

Although descumm names the opcode `getActorX`, ScummVM's inherited `o5_getActorX` handler calls `getObjX`, which supports both actors and room objects. Here Local[0] is Object 539, so the script tests the room object's X coordinate; it is not treating object 539 as an actor.

For v4 small-header games, `drawObject` scales the supplied coordinates by eight and queues the object for drawing. Thus `(100,0)` places it at `(800,0)`, beyond Room 39's 640-pixel width; the following `setState(...,0)` hides it. This is a side-selective cleanup/filter. Script 213 contains no animation, frame sequence, timing or palette instructions.

The ordering is also established by the pinned ScummVM source: `runScript` enters `runScriptNested`, which executes the child and resumes the caller. Script 213 has no wait instruction, so each call completes before script 200/201 continues into its layout-selection code. This explains how a later layout-specific `drawObject` can reposition and re-enable an object after the cleanup helper has run.

### Room-layout role and composition

- Script 200 invokes script 213 for Object 539 with `[539,0]`, then selects among randomized layouts 1–10.
- Object 539 is drawn only in script 200's layout 8 branch, at `(11,13)`.
- Script 201 invokes script 213 with `[539,1]`, then selects among layouts 11–18. None of those branches draws Object 539.
- Both scripts clear Var[169] when the object referenced by it has state 0.

The explicit `drawObject(539,11,13)` instruction is direct composition evidence. Object 539 is therefore a verified room-variant component of Room 39, specifically included in one randomized layout branch. The `component_of` relationship to Room 39 is now supported by script evidence rather than inferred from archive co-storage.

### Classification decision

- Room 39 is a verified physical-room resource.
- Object 539's storage, single OI bitmap and OC code association are verified.
- `interactive_scenery` is verified at the static-code level: verb 9 dispatches to a response script. Runtime invocation is not captured.
- `interaction_triggered` is verified at the static-code level.
- `room_variant_component` is verified: script 200 draws Object 539 in layout 8 at (11,13).
- `randomized` is verified: script 200 selects among layouts 1–10 and Object 539 is present only in layout 8.
- `conditional_visibility` is verified as an encoded mechanism: script 213 conditionally moves the object off-room and sets its state to zero based on its X coordinate and side parameter. The branch taken in a live session is not observed.
- The global `0O` table records Object 539's initial state value as 0.
- No animation claim is made. The OI contains one bitmap, and scripts 210/213 do not animate it. This does not rule out an unexamined animation mechanism elsewhere.
- No runtime capture has yet established the selected layout, actual object X, script-213 branch or final visible state.

### MI1 v4 object-state and image semantics

A bounded scan across all 83 room bundles found no duplicate OI object IDs within a single room. The v4 archive layout therefore does not expose multiple same-ID OI chunks in a room in the way a v5 IMxx state set does.

The global `0O` table has 1,000 entries; two entries (global IDs 601 and 711) have a nonzero high-nibble state value. Global object 711 also has OI/OC chunks in Room 59. This is an archive fact, not proof that object 711 is an alternate image state of another object. Global object 601 has no matching room OI/OC chunk in the current scan.

A pinned ScummVM source review narrows the interpretation:

- `scumm_v4.h` states that `GF_SMALL_HEADER` is always set for version 4 games.
- `resource_v4.cpp` maps the high nibble of the global-object flags byte into `_objectStateTable`; `object.cpp`'s `getState` returns that value.
- `object.cpp`'s `getObjectImage` takes the `GF_SMALL_HEADER` path, skips the 8-byte OI header and returns the single bitmap payload. It does not select an `IMxx` image based on the object state.
- `object.cpp`'s `updateObjectStates` copies the global state to the room-local object, and `drawRoomObjects` draws only when the object's low-nibble state mask is nonzero.
- `script_v4.cpp` implements `ifState` / `ifNotState`; the v4 pickup handler sets an object's state to 1.

Therefore, the global state nibble is a logical object-state value, not an image-state count. MI1 v4's OI resource path is a single bitmap per object resource. For Object 539, the newly decoded script 213 provides an explicit state-zero cleanup path, while a later layout `drawObject` can restore the selected object. This is state/visibility behavior, not evidence of alternate image states.

Pinned references:
- [`scumm_v4.h`, line 32](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/scumm_v4.h#L32) — v4 inherits the v5 engine opcode implementation
- [`script_v5.cpp`, lines 40–74 and 311–313](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/script_v5.cpp#L40-L74) — opcode mappings for object handlers
- [`script_v5.cpp`, lines 1031–1127](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/script_v5.cpp#L1031-L1127) — `drawObject` coordinate scaling and draw queue
- [`script_v5.cpp`, lines 1347–1358](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/script_v5.cpp#L1347-L1358) — `getActorX` dispatches through `getObjX`
- [`script_v5.cpp`, lines 2731–2749](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/script_v5.cpp#L2731-L2749) — object-state assignment
- [`script.cpp`, lines 38–110 and 346–387](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/script.cpp#L38-L110) — nested script execution and caller resumption
- [`object.cpp`, lines 414–441 and 1706–1738](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/object.cpp#L414-L441) — object/actor coordinate resolution

**Do not infer multi-state images from the global state nibble alone.** No `alternative_to` or animation relationship is established for Object 539.
## 7. C1 model validation

The metadata-only v2 evidence register contains 18 scoped assets, 33 evidence records and four verified relationships:

- object 539 `stored_in` Room 39;
- object 539 `component_of` Room 39, supported by the explicit layout-8 draw instruction;
- object 539 bitmap `image_of` object 539;
- object 539 code `code_for` object 539.

The Object 539 `component_of` edge is supported by the explicit layout-8 draw instruction; no other `component_of` edge is inferred from archive co-storage alone. Costume 57 and Costume 89 have selection-level child identities, and Sound 110 / Sound 160 have hardware-rendition child identities. Font 4 has a glyph-level child identity.

The register preserves the existing v1 semantic status for Costume 1, Costume 57 and Costume 89. New archive-backed sequence claims are separate from the semantic identity claims. The font role is left unassigned.

## 8. Source implementation references

The bounded format logic was cross-checked against these current ScummBucket source files:

- [archive_v4.py](../../scummbucket/archive_v4.py) — blob `e88694c3984ec890862e72fa36361e431dfd5a6d`
- [classic_costume.py](../../scummbucket/classic_costume.py) — blob `6466d4549ca3bfeee9e19940de58898b81eab814`
- [costume_playback.py](../../scummbucket/costume_playback.py) — blob `80ce38109fc7a9a43ba5b32cbafcc05a0b798635`
- [font_decode.py](../../scummbucket/font_decode.py) — blob `3cd86c97c81ad6c77ce1fb8135bffcf7db9204cd`
- [room_delivery.py](../../scummbucket/room_delivery.py) — blob `84e0760538f23e2daeda8ebf77809d1ff0f34a1f`

These references explain the source algorithms; they are not claims that the full Windows CLI or native runtime was executed in this session.

## 9. Remaining work before full MI1 classification

1. Obtain a ScummVM runtime trace or native capture for Room 39. Record the selected layout, Object 539's X coordinate, which script-213 branch runs, whether the later layout-8 draw restores it, its final state/visibility, and a verb-9 interaction.
2. Var[181] preferred-verb/UI use is established by the bounded static follow-up above. Full runtime observation and exhaustive cross-references are not required for Object 539's current classification.
3. Trace Costume 57 references in global/local/object scripts and capture its in-game use before upgrading the cannon identity or adding `script_controlled`.
4. Investigate Costume 89's exact text and selection purpose. Keep it separate from Font 4 unless evidence shows a real relationship.
5. Preserve sound 110's malformed-wrapper diagnostics and rerun native audio capture only when the relevant renderer is available.
6. Build the exhaustive per-selection/per-direction review manifest before starting all 120 MI1 costumes. The current contact sheet's 12-package sampling is not a coverage report.

**C1 pilot conclusion:** the proposed facets and relationship model can represent the evidence without collapsing archive storage, visual identity, animation data and runtime behaviour into one classification. The model is ready for owner review and the next targeted disassembly/runtime checks; whole-game classification is not yet authorized by this evidence.
