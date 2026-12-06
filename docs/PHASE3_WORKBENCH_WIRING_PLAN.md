# Phase 3 Workbench wiring proposal

**Status:** Proposed for owner approval. Base: integrated branch at
`824de01`. Phase 3 changes should be reviewed and accepted individually.

## 0. Establish the feature register and evidence contract

**Files:** Add `docs/FEATURE_REGISTER.md` using the research corpus,
the integration ledger, and the [spelunk handoff](research/P4_SPELUNK_TO_IMPLEMENTATION_HANDOFF_20261118.md).
Add label definitions to the Workbench guide when UI wiring begins.

**Tests and private check:** Verify each entry has a source link, room or
edition scope, implementation location, verification command or fixture,
limitations, and owner acceptance status. Check Room 7 scale-transition
frames 128, 129, 332, and 1273 remain explicitly open. Cross-check existing
room and audio reports against the recorded counts.

**Risk:** UI availability and evidence strength can be confused. Record
archive decoded, engine-source backed, runtime observed, pixel verified,
and authored evidence separately from availability. Use **ACCEPTED (OWNER)**
only after explicit owner approval of the stated scope.

**User sees:** A documented inventory of what is reproducible, what is
available in the Workbench, and what is awaiting verification.

## 1. Introduce independent depth planes in Room 7

**Files:** `scummbucket/zplanes.py`, `workbench.py`,
`workbench_editor.py`, `workbench_composition.py`, `compiled_scene.py`,
and relevant project/persistence and composition tests.

**Tests and private check:** Preserve plane identity, object order,
replace/OR semantics, sparse strips, viewport clipping, actor depth, and
legacy project loading. Compare the 87-frame Room 7 sweep and negative
control. Rerun the 215-frame combined Z-plane validation and the Woodtick
Create/Export smoke. Compare live preview and exported buffers at the same
ticks. Confirm MI1 and older single-plane projects reopen correctly.

**Risk:** An incorrect default could change existing projects or clip
sprites incorrectly. Retain the legacy path for unsupported packages.
Give native compositions an explicit input contract and route missing or
unsupported mask data to a visible diagnostic.

**User sees:** Supported scenes in Explore and Create offer per-plane
occlusion and show its evidence. Older projects retain their saved behavior.

## 2. Wire the original costume state model

**Files:** `classic_animation.py`, `classic_animation_step.py`,
`costume_playback.py`, `workbench_costume_state.py`,
`workbench_playback.py`, and playback, project and composition tests.

**Tests and private check:** Test selector initialization, stop/resume,
terminal holds, direction changes, and write/reopen/export equivalence.
Compare all 868 observed Room 7 COST calls and their cursor observations.
Keep the four scale-preparation frames separate from COST-call parity.
Run existing Guybrush and Largo initialization and cold-start controls.

**Risk:** State phase can alter limb cursors or mislabel authored timing.
Document snapshot phase at the adapter boundary, retain independent
visual and cursor periods, and report unsupported commands.

**User sees:** Clearer initialization and transport behavior for verified
sequences. Single actions visibly hold or end according to their evidence.

## 3. Publish verified scenes in handoff order

**Files:** `workbench_room_config.py`, `workbench_room_evidence.py`,
`workbench_scene_package.py`, `workbench.py`, the corresponding research
scene adapters, and targeted Workbench tests. Deliver one room or group
per reviewed change.

| Sequence | Tests and private checks | Risk and user-visible result |
| --- | --- | --- |
| Room 7 | Replay the pinned sweep and compare navigation frames. Keep the four scale-phase frames unresolved until stage-aware replay proves them. | Recorded state and preview variants may be mistaken for general simulation. Show the verified capture/configuration scope and separate authored previews. |
| Room 35 | Rerun both 32-frame Bit92 variants, including mask, palette and counter comparisons. Test switching and export. | Branch selection changes objects and masks. Show clear/set as named, evidence-labelled variants. |
| Room 24 | Replay 64 frames with the observed entry seed, accepted RNG decisions, counters and independent masks. Test that unsupported seeds and contexts report errors. | Randomized playback can imply a fabricated sequence. Offer the recorded replay as a named variant and label any authored preview. |
| Room 22 | Verify the source object inventory and require a reproducible scene-specific trace before a pixel-verified label. | Storage does not establish runtime placement. Show provenance and the supported scope. |
| Rooms 9, 13, 93 | Validate globals 49 and 54, controlled actor-lighting inputs, and indexed-plus-RGB comparisons per room when captures exist. | Lighting can overwrite intended source palettes. Show evidence and applicability per scene. |
| Room 55 | Test the source-supported dialogue/party branches, object ordering, and captured state where available. | Broad script coverage does not establish all runtime paths. Show supported branches and their labels. |
| Room 72 | Test the source-backed palette paths, named variants and captured results where available. | Fixed assumptions about scripted intensity can corrupt colours. Label source-backed preview separately from verified playback. |

## 4. Use verified palette timing

**Files:** `palette_probe.py`, `scummvm_color_cycles.py`,
`saved_counter_forecast.py`, `workbench_palette.py`, `compiled_scene.py`,
and palette/preview/export tests.

**Tests and private check:** Reconcile all 127 MI2 CYCL records. Test the
60 Hz counter basis, divisor boundaries, phase at save/entry, script
updates and export sampling. Compare available private Room 7, 23, 24
and 35 traces and keep the MI1 Room 48 authored-preview regression.

**Risk:** A model cadence can look plausible while being wrong in real time.
Gate native timing on verified counter inputs. Keep authored intervals
explicit and maintain the existing palette context for unsupported scenes.

**User sees:** The preview and its export state whether timing is
source-backed, observed, or authored.

## 5. Expose integrated audio through Workbench

**Files:** `workbench_studio.py`, `workbench_assets.py`, `music.py`,
`woodtick_render.py`, `woodtick_export.py`, relevant audio tests and
the Workbench guide. Wrap existing tools at their supported boundaries.

**Tests and private check:** First surface the existing iMUSE inventory,
with explicit ADL/ROL and SPK denominators. Then wire `render-music` for
the verified Woodtick preset. Check missing renderer/save diagnostics,
background progress, fresh output directories, PCM and transition metadata.
Finally review a separate MI2SE export entry point using the vgmstream
inventory and Windows PowerShell tool, with six cue/version outputs
and decoder/manifest verification using authorized local files. Gate that entry
point on an approved repair of the tracked PowerShell parse failure. Add a
PowerShell parser check and validate original-bank stream names with the
matching XWB and XSB files before enabling export in Workbench.

**Risk:** Treating hardware renditions, one-shot cue auditions, the Woodtick
arrangement and Special Edition masters as interchangeable would mislead
users. Keep source edition, synthesis versus archive extraction, and
listen-tested status explicit. A complete DOS or SE music library needs
its own evidence.

**User sees:** Source-aware audio results and supported export actions
with meaningful renderer, input, and missing-dependency diagnostics.

## Owner decisions before implementation

1. Approve the feature-register format and first Room 7 depth-plane scope.
2. Decide whether the Room 7 scale-preparation issue should be its own
   diagnostic change before wider actor-state wiring.
3. Decide whether to review the local C9 branch separately before adopting
   overlapping audio, classification, palette or export UI changes.
4. Confirm which later scene candidates need a fresh captured gate before
   they can be shown as selectable Workbench scenes.
