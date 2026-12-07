# Research-to-Workbench integration checkpoint

Branch: `integration/research-into-workbench`. Base: upstream Workbench
`7eb358e`. The separate local C9 line was outside the requested upstream
base. The ordered upstream merges retain their original parents.

| Order | Upstream branch | Research parent | Local merge |
| --- | --- | --- | --- |
| 1 | feature/bigr-m2-animation-export | `2118163` | `d9b4266` |
| 2 | research/p4-observed-event-replay | `6d8b6f5` | `263da63` |
| 3 | research/mi2-spelunk-20261116 | `3f0c4bf` | `e0e96ce` |
| 4 | research/p0-scumm-v5-inventory | `ea744eb` | `a59fd01` |

All 32 specifically requested modules are present. CLI help registers
`panorama`, `export-room23-capture` and the existing Workbench CLI commands.
The standalone Workbench entry point was exercised by private smokes.

## Conflicts and resolutions

| Merge | File | Resolution |
| --- | --- | --- |
| 1 | `scummbucket/classic_costume.py` | Kept Workbench v4/v5 pointer bases and truncation diagnostics. The acceptance follow-up restored the research placement record for zero-area cels while Workbench bounds ignore those placements. Both paths preserve limb movement and draw zero pixels for an empty cel. |
| 1 | `scummbucket/classic_scale.py` | Kept Workbench's extra empty-cel guard and retained the shared scaling algorithm. The research navigation and Room 7 mask checks passed. |
| 1 | `scummbucket/cli.py` | Kept both sets of command registrations and dispatch. The research panorama and native capture commands remain available alongside scene, batch and Font Studio. |
| 1 | `scummbucket/object_images.py` | Kept research handling of sparse depth-plane offsets and both indexed APIs. The Workbench API supplies raw plane chunks and retains archive fingerprint guards. The research API supplies independently decoded masks with duplicate-plane validation. |
| 1 | `scummbucket/palette_probe.py` | Kept both options. Research can decode independent background planes and Workbench keeps its opt-in transparent background decoding. |
| 1 | `tests/test_classic_costume.py` | Kept both sets of tests, including the original private 87-frame assertions. The empty-cel test now checks the zero-area placement, subsequent limb position and full output buffer. |
| 2 | `scummbucket/classic_costume.py` | Kept the research comment explaining why zero-area cels still move later limbs. |
| 3–4 | None | Git merged both branches without conflicts. |

Git reported inherited Markdown hard-break whitespace and blank EOF lines
in upstream files. The conflict resolutions and follow-up edits passed
whitespace checks. The first Windows suite caught the zero-area placement
conflict. The follow-up restored the research contract and preserved the
Workbench bounding-box behavior. The first Room 7 navigation invocation
passed the game directory where the tool expects the fixture root. The
corrected invocation regenerated the export successfully. One unrelated
fixture export directory was inaccessible during the broader filesystem
search.

## Phase 1 validation

| Check | Current Windows result |
| --- | --- |
| Full unittest suite | **714 run, 703 passed, 11 skipped, 0 failed**. First run: 714 run, 12 skipped, one failed. Retest enabled the existing private Room 23 costume comparison alongside the two original archives, real descumm and the existing palette trace. Prior upstream Workbench baseline: 358 run, one skipped, zero failed. Hosted research reference supplied by the owner: 515 run, 15 skipped, zero failed. Fixture sets differ. |
| Independent Z-planes, Room 7 | **87 frames**, 1,002,240 mask bytes, zero mask byte/bit and zero indexed back/front mismatches. Disabling ZP01 reproduced the 778 mismatches in the negative control. |
| Independent Z-planes, Room 24 | **Passed on fresh recapture:** 64 frames, zero mask and indexed mismatches (see [fresh recaptures](#fresh-native-recaptures-for-owner-review)). Original pinned capture `CAPTURES/Room24-hook6b-ed69bee5d8f745ab98a84a5f13693ad2` is missing. |
| Independent Z-planes, Room 35 Bit92 clear | **Passed on fresh recapture:** 32 frames, zero mismatches. Original pinned capture `CAPTURES/Room35-c-clear-e3b0ac785cc4400bb79dcf4b0aa9852b` is missing. |
| Independent Z-planes, Room 35 Bit92 set | **Passed on fresh recapture:** 32 frames, zero mismatches. Original pinned capture `CAPTURES/Room35-c-set-8ab85a61cca349e4b9a5d5769df09052` is missing. Both cases used a regenerated source-derived waterfall export. |
| Room 7 complete-state replay | Original 968-frame capture `CAPTURES/Room7/actor-state-b46a3b4f5f6b4db89a60fd6454eebed8` is missing. **Fresh 1,526-frame recapture:** 1,525 frames matched in diagnostic spans; frame 1273 is excluded by an instrumentation phase difference (actor scale recomputed between observations), so the strict full-recording gate is not met. |
| Room 7 complete-state holdout | Original 566-frame capture `CAPTURES/Room7/actor-state-ef14fd21090e45468c79d9aab416e637` is missing. **Fresh 434-frame recapture:** all 868 COST calls matched; 431 frames matched in diagnostic spans; frames 128, 129 and 332 excluded by the same scale phase difference. Strict gate not met. |
| Room 7 navigation export | **1,149 frames**, zero masked indexed differences against saved engine observations. The separate export verifier reopened and checked 1,149 PNGs for exact native index, palette and manifest integrity. |
| Room 24 RNG replay, 64 frames | **Passed on fresh recapture** (entry local 2), with object states and positions matched. The pinned private unit test still expects the missing original capture (entry local 3) and remains skipped. |
| Woodtick | **Passed.** Mixed-game colour isolation and PNG, GIF, compiled ZIP and editable project round trips. |
| Scumm Bar | **Passed.** Mixed-game costume identities, motion, scale and depth. |
| MI1 Room 48 | **Passed.** Archive palette preview, moving foreign actor and matching export. |
| MI2 Room 23 | **Passed.** Archive palette preview, moving foreign actor and matching export. |

All results and reproduced artifacts remain private under
`FIXTURE/REPORTS/integration-research-20261206-230558` or the corresponding
private output directory. The full log records each skipped test and its
reason. These include optional BigR and Room 23 fixtures, the missing
Room 24 capture, and Windows symlink availability.

## Gate and next step

Phase 1 is on GitHub as `integration/research-into-workbench`. The five
original pinned capture folders are missing; fresh recaptures from the same
save, archives and ScummVM build reproduce the Z-plane and Room 24 results
(below). The four Room 7 scale-phase frames remain unverified. Phase 2
(audio) has since been merged with owner approval; see below. Phase 3
(Workbench wiring) remains at its gate.
The existing Workbench still uses its current mask, actor playback and
authored palette paths; the research modules are available independently.

## Fresh native recaptures for owner review

The original pinned folders remain blocked. With owner approval, the
integration branch's existing instrumentation rebuilt four local ScummVM
recorders by relinking the pinned private build with the upstream
overlays. The original archive and saves were read through isolated
capture directories. No new engine or Workbench behavior was added.

| Fresh check | Result | Private capture |
| --- | --- | --- |
| Room 24 RNG, entry palette and independent Z-planes | 64/64 matched. Zero mask byte/bit, back/front, palette, counter, object-state and position mismatches. | `Room24-recapture-20261206-231822` |
| Room 35 independent Z-planes, Bit92 clear | 32/32 matched. Zero mask byte/bit, back/front, palette and counter mismatches. | `Room35-recapture-20261206-231802-clear` |
| Room 35 independent Z-planes, Bit92 set | 32/32 matched with the same zero counts. | `Room35-recapture-20261206-231802-set` |
| Room 7 complete actor-state replay | 1,526 frames indexed. Strict full-recording replay rejected a preparation change at frame 1273. In separate diagnostic spans, 1,525 frames matched with zero indexed or palette differences. | `Room7/actor-state-752ed1bce3454c40b85a43d145d4bb5b` |
| Room 7 animation-step holdout | 434 frames indexed. All 868 paired COST calls and 13,888 limb-cursor comparisons matched. Strict full-recording scene replay rejected preparation changes at frames 128, 129 and 332. The 431 phase-consistent frames matched with zero indexed or palette differences in separate diagnostic spans. | `Room7/actor-state-08430b04aac04559bd11704c61bea27a` |

The fresh Room 24 run observed entry local 2. The unmodified capture
contains 64 frame pairs and its log contains 65 accepted RNG selections
before shutdown. The strict verifier initially rejected the surplus
selection. The diagnostic input window preserved the original packets
and took the contiguous log prefix through accepted selection 64. The
raw log and a SHA-256 record of the input window are retained. The
fresh Room 24 and Room 35 checks plus the earlier verified Room 7
Z-plane sweep cover 215 frames with zero mask and indexed mismatches.

Both Room 7 recordings used ordinary point-and-click movement from the
same verified Room 7 save. The pre-redraw and draw observations were
complete. All four frames excluded from diagnostic comparison showed
Guybrush scale changes between the two observations. The pinned engine
calls `setupActorScale()` after the pre-redraw instrumentation and before
the draw record. The existing replay correctly rejects this phase
difference. Diagnostic spans preserve the remaining original samples
in order and do not satisfy the strict full-recording gate.

Reports, raw captures, build provenance and diagnostic scripts are
private. The reports are under
`FIXTURE/REPORTS/integration-research-20261206-230558`. The fresh evidence
is ready for owner review. The audio and UI phases remain gated.

## Independent review (7 December 2026)

A separate review re-created all four merges and found that every module,
function, class and test from both research tips is present, and that the
merge commits change only the conflicted files. On Linux the suite ran 707
tests with no failures apart from four Tkinter-unavailable imports. The
Room 24 check was reproduced independently from the raw recapture with a
self-built 64-selection window: 64 frames, zero mismatches. Starting state 3
is rejected by the continuity check, and a deliberately altered pixel and
mask bit were each detected exactly once. Room 35 and Room 7 were not
independently rerun.

## Phase 2: audio branches (7 December 2026)

Merged with owner approval, in this order, keeping the original parents:

| Order | Branch | Result |
| --- | --- | --- |
| 1 | `feature/mi2-dos-woodtick-renderer` (includes `feature/p1-mi2-dos-music`) | Conflicts in `scummbucket/cli.py` and `scummbucket/music.py`, resolved below |
| 2 | `feature/p1-mi2-dos-woodtick-tour-analysis-20261129` | Clean |
| 3 | `research/mi2-dos-imuse` (includes `feature/m2-mi2se-music-export-20261127`) | Clean |
| 4 | `main` | Clean; its 5 December add-and-revert pair changes no files here |

Every remote branch is now an ancestor of this branch.

| File | Resolution |
| --- | --- |
| `scummbucket/cli.py` | Kept both sides. `render-music` (Woodtick AdLib renderer) is registered and dispatched alongside Font Studio, batch, scene, panorama and capture commands. |
| `scummbucket/music.py` | Kept this branch's `sound_rendition_chunks` helper. It implements the same zero-length `SOU` recovery as the renderer branch's inline version. |

### Phase 2 validation (Linux, original MI2 DOS VGA archives)

| Check | Result |
| --- | --- |
| `tests/` suite | 712 run, 0 failed; 4 errors are Tkinter-unavailable imports only; 23 skipped (private fixtures). |
| `tools/test_mi2_dos_music.py` | 3 run, 0 failed. |
| `scummbucket music` and `tools/mi2_dos_music.py` on the original archives | Both report 254 DSOU slots (55 empty), 199 SOUN, 195 sounds with MIDI, 336 MIDI renditions (194 ADL, 142 ROL), 65 SPK, 8 SBL and 2 recovered zero-length SOU wrappers, matching `MI2_DOS_IMUSE_INVENTORY.md`. |
| iMUSE control map | 3,523 jump hooks, 858 markers, 476 part-on, 26 global transpose, 20 volume, 15 program, 10 loop and 6 part-transpose hooks, plus one unrecognised event, matching the inventory document exactly. The CLI inventory reports higher totals because it also counts the 65 SPK renditions; restricted to ADL and ROL it gives the same 3,523 / 858 / 10. That scope difference already exists on `feature/p1-mi2-dos-music` and is unchanged by the merge. |

Not run here: Windows Tkinter tests, the Woodtick AdLib render (needs the
instrumented ScummVM build and save), and the MI2SE PowerShell exports
(need vgmstream and the Special Edition files). These remain owner-side
checks on Windows.

### Phase 2 Windows validation (7 December 2026)

Validation used the clean integration revision `824de01`, Windows Python
with Tkinter 9.0, and original private fixtures. Logs and media are under
`FIXTURE` in new folders named for this revision.

| Check | Result |
| --- | --- |
| `python -B -m unittest discover -s tests` | 719 run, 694 passed, 25 skipped, 0 failures or errors. The independent Linux run reported 712 run, 23 skipped and four Tkinter import errors. |
| `python -B -m unittest discover -s tools -p "test_*.py"` | 3 run, 3 passed, 0 skipped, 0 failures or errors. |
| Workbench launch, playback and exports | Standalone window launched. Private Windows Tk smoke checks observed advancing playheads in Woodtick and MI1 Room 48. Reopened the 20-frame Room 48 PNG sequence and the 40-frame Woodtick GIF (784 × 144). The harness used predetermined private paths for file dialogs. MI1 Scumm Bar and MI2 Room 23 controls also passed. |
| `render-music` Woodtick preset | Passed using the instrumented ScummVM build, original DOS archive and verified Room 7 save. The master WAV has 24,897,184 stereo 16-bit PCM frames at 48 kHz (518.691333 s). SHA-256 `8cfbcfe93a6e13f3e4d4bf42dc34efda3ceebeb8648778a72fc40604973000c1`. |
| `tools/mi2se_music_export.ps1` | **FAILED.** vgmstream, both banks and the cue inventory were available. The tracked script failed PowerShell parsing before decode. The first malformed block is the numeric token check around line 74. A separate historical-script diagnostic at `a66401d` exported three remaster cues. All three original-bank cues failed stream-name validation, including with the XSB companions present. |
| Local `c9-product-audit` | Four commits absent from the integration branch, `5972ec4`, `31aca10`, `b002ef9`, `8635844`. Its side of the divergence changes 23 files (1,906 insertions, 116 deletions) covering classification and unknown roles, DOS audio, costume initialization and action playback, palettes, loop exports, docs and tests. The full path list is in the private Windows report folder. |

The [Phase 3 proposal](../PHASE3_WORKBENCH_WIRING_PLAN.md) is for owner
review. The MI2SE exporter failure and four Room 7 scale-phase frames
(128, 129, 332 and 1273) remain open.

## C9 product audit branch (7 December 2026)

The owner's local `c9-product-audit` branch (four commits on `7eb358e`) was
never pushed, so the integration branch had the last *published* Workbench
rather than the version in use. Symptoms on the integration branch: no music
in Explore, many assets unclassified, and some previously animated actors
static. Its commits were re-authored to the noreply email (content unchanged),
published as `c9-product-audit`, and merged here without conflicts.

| Check | Before C9 merge | After C9 merge |
| --- | --- | --- |
| Curated semantic entries (`curated_semantics.json`) | 17 (8 MI1, 9 MI2) | 260 (94 MI1, 166 MI2): 183 character, 26 creature, 18 environmental effect, 11 prop/component, 10 music, 4 animated prop, 3 interactive scenery, 3 unclassified |
| Explore audio categories | Music, Sound effects | Adds synthesized (ADL/ROL/SPK) and sampled (SBL) audio candidates, and unknown audio roles |
| `tests/` suite (Linux) | 712 run, 0 failures | 717 run, 0 failures; 4 Tkinter-unavailable imports only |

The research animation work (object states, scene events, multi-plane depth,
costume state) is merged but not yet wired into Workbench screens. That is
Phase 3; until then, objects whose animation depends on it remain static.
