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

**Execution qualification:** The current chat runtime did not contain the ScummBucket Windows worktree or the external `descumm` executable. The archive and selected resource structures were parsed read-only in Python by reproducing the bounded format logic in the checked-in source. The implementation references below identify the source algorithms used. This is not a claim that the Windows CLI or descumm was executed in this session.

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

The OC small-header object record has a 19-byte header followed by a verb-entry table at chunk-relative offset 19:

| Verb entry | Code offset |
|---|---:|
| 9 | 58 |
| 10 | 65 |
| 90 | 52 |
| `0xFF` fallback | 66 |

A zero terminator follows at relative offset 31. The pinned ScummVM source maps the four-byte OBCD tag to the archive's two-byte OC tag, reads the v4 verb table at object-code offset 19, and resolves the selected entrypoint before running an object script. This confirms the table's structural purpose; it does not decode the handler instructions or prove that any handler ran in the observed Room 39 scene.

I also decoded the first opcode byte at each resolved entrypoint using ScummVM's opcode table inherited by v4:

| Verb entry | Entry point | First opcode | Engine handler |
|---|---:|---|---|
| 9 | 58 | `0x0A` | `o5_startScript` |
| 10 | 65 | `0x00` | `o5_stopObjectCode` |
| 90 | 52 | `0x1A` | `o5_move` (a variable assignment, not actor movement) |
| `0xFF` fallback | 66 | `0xD8` | `o5_printEgo` |

The fallback `printEgo` opcode is followed by the embedded response text beginning at source offset 451,097. The `o5_move` handler is a variable assignment, not a character movement command. This is a one-opcode static decode only. No operands, subsequent instructions, branch structure or runtime execution are claimed.

A raw scan for little-endian object ID `1B 02` found three unaligned candidates in Room 39 local scripts: script 200 at body offsets 302 and 1,264, and script 201 at body offset 347. These are investigation leads only. No instruction boundary, operand meaning, branch reachability or runtime execution is asserted.

**Classification decision:**

- Room 39 is a verified physical-room resource.
- Object 539's storage in the Room 39 bundle is verified.
- Its single OI bitmap and OC code associations are verified by matching object IDs.
- `interactive_scenery` is **inferred** from the object-specific verb table, its engine interpretation and the visual/text evidence.
- `interaction_triggered` is separately **inferred** from the verb-entry table and the v4 object-script dispatch path.
- The global `0O` table records object 539's initial state value as 0.
- A separate `conditional_visibility` behavior claim is **inferred** from that state value and the pinned ScummVM v4 room-object draw filter.
- No `component_of` relationship is asserted.

The object header and verb-entry table have been parsed, but the handler bytecode has not been disassembled in this session. The strings are raw embedded text; their exact instruction and branch context remains unverified. The engine's standard room-object draw pass filters out an object while its low-nibble state is zero, but a room script may change that state before drawing or explicitly draw the object. Whether Room 39 does so for object 539 remains unverified.

### MI1 v4 object-state and visibility semantics

A bounded scan across all 83 room bundles found no duplicate OI object IDs within a single room. The v4 archive layout therefore does not expose multiple same-ID OI chunks in a room in the way a v5 IMxx state set does.

The global `0O` table has 1,000 entries; two entries (global IDs 601 and 711) have a nonzero high-nibble state value. Global object 711 also has OI/OC chunks in Room 59. This is an archive fact, not proof that object 711 is an alternate image state of another object. Global object 601 has no matching room OI/OC chunk in the current scan.

A pinned ScummVM source review narrows the interpretation:

- `scumm_v4.h` states that `GF_SMALL_HEADER` is always set for version 4 games.
- `resource_v4.cpp` maps the high nibble of the global-object flags byte into `_objectStateTable`; `object.cpp`'s `getState` returns that value.
- `object.cpp`'s `getObjectImage` takes the `GF_SMALL_HEADER` path, skips the 8-byte OI header and returns the single bitmap payload. It does not select an `IMxx` image based on the object state.
- `object.cpp`'s `updateObjectStates` copies the global state to the room-local object, and `drawRoomObjects` draws only when the low-nibble state mask is nonzero.
- `script_v4.cpp` implements `ifState` / `ifNotState`; the v4 pickup handler sets an object's state to 1.

Therefore, the global state nibble is a logical object-state value, not an image-state count. MI1 v4's OI resource path is a single bitmap per object resource. A state change can affect whether a room object is drawn, but this source review does not establish which MI1 scripts change object 539's state or whether another resource is substituted.

Pinned references:
- [`scumm_v4.h`, line 32](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/scumm_v4.h#L32) — v4 inherits the v5 engine opcode implementation
- [`script_v5.cpp`, lines 40–74 and 311–313](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/script_v5.cpp#L40-L74) — opcode mappings for 0x00, 0x0A, 0x1A and 0xD8
- [`script_v5.cpp`, lines 2078–2083](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/script_v5.cpp#L2078-L2083) — `o5_printEgo` calls the string decoder
- [`script.cpp`, lines 129–155 and 169–260](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/script.cpp#L129-L260) — object-script dispatch and v4 small-header verb entrypoint lookup
- [`resource.cpp`, lines 1548–1576 and 1672–1688](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3/engines/scumm/resource.cpp#L1548-L1688) — small-header resource iteration and OBCD-to-OC tag mapping
- [`scumm_v4.h`, GF_SMALL_HEADER statement](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/scumm_v4.h)
- [`resource_v4.cpp`, lines 241–268](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/resource_v4.cpp#L241-L268)
- [`object.cpp`, lines 316–333](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/object.cpp#L316-L333)
- [`object.cpp`, lines 708–730](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/object.cpp#L708-L730)
- [`object.cpp`, lines 1249–1265](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/object.cpp#L1249-L1265)
- [`object.cpp`, lines 1490–1510](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/object.cpp#L1490-L1510)
- [`script_v4.cpp`, lines 85–113](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/script_v4.cpp#L85-L113)

**Do not infer multi-state images from the global state nibble alone.** C1 follow-up must compare v4 object-code references and runtime object-state changes before assigning `alternative_to`, `room_variant_component` or animation claims. If MI1 v4 represents alternate object appearances through another mechanism, document that mechanism with source/runtime evidence.

## 7. C1 model validation

The metadata-only v2 evidence register contains 18 scoped assets, 28 evidence records and three verified relationships:

- object 539 `stored_in` Room 39;
- object 539 bitmap `image_of` object 539;
- object 539 code `code_for` object 539.

It deliberately does **not** invent a `component_of` edge. Costume 57 and Costume 89 have selection-level child identities, and Sound 110 / Sound 160 have hardware-rendition child identities. Font 4 has a glyph-level child identity.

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

1. Run `descumm -4` against Room 39 object 539's four verb entrypoints and local scripts 200/201. The first opcode at each object entrypoint is mapped, but operands and handler bodies remain undecoded. Verify full instruction boundaries and the three raw object-ID candidates; do not treat the unaligned byte hits as script references.
2. Obtain a ScummVM runtime trace or native capture for Room 39 to establish whether object 539 is actually drawn, whether a verb handler runs, and under which state/position.
3. Trace Costume 57 references in global/local/object scripts and capture its in-game use before upgrading the cannon identity or adding `script_controlled`.
4. Investigate Costume 89's exact text and selection purpose. Keep it separate from Font 4 unless evidence shows a real relationship.
5. Preserve sound 110's malformed-wrapper diagnostics and rerun native audio capture only when the relevant renderer is available.
6. Build the exhaustive per-selection/per-direction review manifest before starting all 120 MI1 costumes. The current contact sheet's 12-package sampling is not a coverage report.

**C1 pilot conclusion:** the proposed facets and relationship model can represent the evidence without collapsing archive storage, visual identity, animation data and runtime behaviour into one classification. The model is ready for owner review and the next targeted disassembly/runtime checks; whole-game classification is not yet authorized by this evidence.
