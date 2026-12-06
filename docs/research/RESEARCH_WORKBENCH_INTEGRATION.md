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
| Independent Z-planes, Room 24 | **BLOCKED.** Missing pinned capture `CAPTURES/Room24-hook6b-ed69bee5d8f745ab98a84a5f13693ad2`. |
| Independent Z-planes, Room 35 Bit92 clear | **BLOCKED.** Missing pinned capture `CAPTURES/Room35-c-clear-e3b0ac785cc4400bb79dcf4b0aa9852b`. |
| Independent Z-planes, Room 35 Bit92 set | **BLOCKED.** Missing pinned capture `CAPTURES/Room35-c-set-8ab85a61cca349e4b9a5d5769df09052`. Both Room 35 cases also require the source-derived waterfall export. |
| Room 7 complete-state replay, 968 frames | **BLOCKED.** Missing `CAPTURES/Room7/actor-state-b46a3b4f5f6b4db89a60fd6454eebed8`. |
| Room 7 complete-state holdout, 566 frames | **BLOCKED.** Missing `CAPTURES/Room7/actor-state-ef14fd21090e45468c79d9aab416e637`. |
| Room 7 navigation export | **1,149 frames**, zero masked indexed differences against saved engine observations. The separate export verifier reopened and checked 1,149 PNGs for exact native index, palette and manifest integrity. |
| Room 24 RNG replay, 64 frames | **BLOCKED.** Requires the same pinned Room 24 capture. |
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

Phase 1 has landed as local history on the integration branch. Private
acceptance remains blocked on the pinned captures. Phases 2 and 3 have
therefore stayed at their gates. The existing Workbench still uses its
current mask, actor playback and authored palette paths. The research
modules are available independently. Restore the five exact capture folders
and the Room 35 source export, then rerun the missing checks before merging
the audio line. No branch was pushed.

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
