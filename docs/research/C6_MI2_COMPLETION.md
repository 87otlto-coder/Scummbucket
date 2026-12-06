# C6 — MI2 environmental asset intelligence

## Checkpoint

Continued from `55e864c786234efc2308fa7c0c9e0ddefd320344` on `feature/c1-asset-intelligence`.
The implementation, regression tests and Woodtick recipe are in `c0dcba811e591da5d208457c01c72115789f7b33`.
This report and the architecture update accompany that commit on draft PR #33.

## Whole-archive validation

| Coverage | MI2 Windows native result |
|---|---:|
| Physical rooms | 110 |
| OBIM and OBCD | 1,145 each |
| Paired room/object IDs | 1,145 |
| Empty, single-state and multi-state objects | 550 / 437 / 158 |
| Stored image states decoded | 1,047 |
| Backgrounds decoded | 110 |
| Object and room depth planes decoded | 1,037 |
| Object states with transparent pixels | 556 |
| CYCL chunks and rooms with records | 110 / 21 |
| Cycle records | 127 |
| Backgrounds with visible cycle-index overlap | 18 |
| Object states with visible cycle-index overlap | 29 across 9 objects |
| Room/object declaration mismatches, unresolved chunks and decode failures | 0 |

The Windows native run used the same MI2 ZIP SHA-256 as the independent census. Compared all common structural totals and the full per-object state-count histogram against the [independent census summary](MI2_C6_STRUCTURAL_CENSUS_SUMMARY.json). All matched. The full independent per-resource report was unavailable in the Windows fixture tree, so this comparison covers census totals and distributions. Existing private Room 34 regression tests verify representative RGBA hashes and source identities. Room 64 cycle 2 at decoded resource offset 5426226 has raw rate 65494 and engine delay zero. The audit preserves its index range 97–98 and diagnostic.

The report references decoded container offsets and sizes, decoded-chunk SHA-256, and archive member SHA-256. Indexed bitmap hashes include indices under transparent pixels. Palette dependencies count visible pixels. Depth planes have independent hashes and coverage. A decoded object can have unresolved, unsupported, or failed child resources on other inputs. Preserve the inspector diagnostics when consuming the report. The edition label describes the supported DOS VGA format and the inspector exposes its structural identification confidence.

## Environmental mechanisms and evidence

| C1 axis | Source and scope |
|---|---|
| `static` | Base room bitmap is an independent layer, including in rooms with palette effects. Room 9 has no archive cycles. |
| `palette_cycle` | Room 7 water and Room 36 backgrounds use visible cycled indices. The MI2 audit independently locates visible indexed overlap in object states. Overlap gives a candidate dependency and active runtime cycling requires separate evidence. Engine delays are counter thresholds. Preview milliseconds are authored. |
| Alternate stored states | Room 9 object 87 exposes all six independently readable images. The C6 preview's sequence is authored. |
| `script_controlled`, `object_state_change` | Room 34 object 358 uses dialogue-gated and randomized state selection. Existing aligned disassembly and the private regression cover scripts 201/202 and all 16 stored images. Runtime branch reachability remains open. |
| `costume_animation`, `environmental_animation_component` | Woodtick carries independently selectable scenery costumes and village actors inherited from the accepted composition. Room 9 actor 10, costume 76, uses the independently verified piano selection. |
| `occlusion_or_mask_component` | Room 7 ZP01 and Room 23 ZP02 change visible actor clipping. Stored Z planes remain separate from alpha. |
| `scrolling_or_camera_dependent`, repositioned scenery | Room 7 runtime replay verifies camera-relative changes and retained redraw. Stored CDHD positions and unaligned draw operands are available for investigation. Independent runtime movement of scenic objects remains unverified in this review. |
| `interactive_scenery`, `interaction_triggered` | Room 36 object 366 is the pump and object 367 the path. Neither has stored image states. Pump scripts drive a player animation and change palette delays. The palette preview and the scripted interaction have separate timings. |
| Room configuration, `conditional_visibility` | Room 36 entry selects different palette delay profiles from bit 92. This is script evidence for alternate environmental behavior. The preview does not replay both saved states. Existing MI1 layouts remain the assembled-configuration regression examples. |

## Representative scenes and exports

- **Room 7, Woodtick.** Reused the accepted Woodtick composition. Replayed 103 fixed and 271 scrolling indexed viewports against captured engine and backend buffers with zero mismatched pixels. The scrolling capture included 58 camera changes and four frames omitting a previous draw. The C6 recipe adds separately editable source layers for objects 41, 42, 45 and 57 at stored coordinates as an authored composition. Workbench filtering excluded Largo and retained the scenery and village actors. Frame-zero actor alpha changed by 96 and 29 pixels for costumes 94 and 95 with ZP01 applied. Freezing the palette changed the preview, confirming visible palette motion.
- **Room 9, Bloody Lip.** Compiled the M3 scene with both depth planes and six selectable images from object 87. Jojo uses persistent playback. The existing forced-entry ScummVM trace matched 76 samples, all 22 poses and a wrap, with zero limb differences. The two added guests are authored cast. The stored object sequence has no established relationship to the original piano performance. No new native composite pixel comparison was made for Room 9.
- **Room 36, pump.** Compiled an authored 4.8-second palette preview. Frame zero matched the existing 320 × 144 static catalogue RGBA exactly, including 24 alpha holes. The 20 FPS sample contains 48 distinct visible frames. Pump and path have no separately drawable stored states. The scene exposes the decoded background and ZP01 independently. Replaying the pump interaction would require additional runtime state.
- **Room 23, additional occlusion case.** Re-ran the existing native walk verifier with 87 frames per mode. All 8,017,920 compared RGBA samples matched for the normal and control runs. Disabling ZP02 produced 2,036 unequal pixels on the masked subset.

Private outputs live under `FIXTURE/OUTPUT/C6`. The **woodtick** folder contains a 784 × 144 PNG and an eight-second, 784 × 144 GIF sampled at 20 FPS. The GIF stores 136 frames after encoder consolidation. There were 134 distinct sampled RGBA frames before encoding. The directory includes the recipe, indexed background, palette timeline, ZP01 and separate scenery layers, plus `workbench.zip`. Reopening that ZIP with the Workbench scene loader reproduced all 160 source composite samples byte for byte. The sibling `validation.json` records scene metrics and file SHA-256 values. GIF color quantization and the loop boundary are properties of the authored export. The `bloody-lip` and `pump` folders contain the native scene packages, PNG previews and recipes.

## Windows integration

Python 3.14.7 and Pillow 13.0.0. The checkout suite ran 347 tests with 346 passing and one skipped because the Windows sandbox did not provide symlink creation. Both original fixtures, the private palette trace and real descumm were enabled. The MI2 music command inventoried 254 sound slots and produced native container/rendition and applicable MIDI/event exports for sounds 7, 35 and 108. Output is in `FIXTURE/OUTPUT/C6-audio`. Hardware audio timing and capture fidelity remain covered by prior work. This run did not re-render all hardware variants.

| Native audit | Result | Private report SHA-256 |
|---|---|---|
| MI1 costume | Exit 2. 4,667 selections and 51,970 pose hashes. Unresolved IDs 0, 10, 16, 85, 86, 106. | `ce2208283e65e09807c780460ab3bdf60f3eb3eeb26b1c8625703e742963b7ad` |
| MI2 costume | Exit 2. 7,193 selections and 49,598 pose hashes. 12 truncated selections in costume 129 and seven bounded selections in 77/96/134. Two unlinked physical COST chunks. | `b749c865e6bf589ff0f965a98fb1426e97c3721dee44787aeff8a9634d75729b` |
| MI1 object relationships | Exit 2. 83 rooms, 939 pairs, 606 decoded bitmaps and 333 empty chunks. Five object mask failures in rooms 28/80 and two zero-height backgrounds in rooms 88/94 match the independent baseline. | `6b4398e14e9f0f32e077ce2c7ae55e5c6713c3de3c6134341975111951fe0e6c` |
| MI2 object relationships | Exit 0. All rooms, states and planes covered above. | `6849605a6901390c815725233ea12767ef5676e44750098c1a70459b1371c863` |

The pose counts, status totals and exceptions match the committed independent summaries. A fresh per-pose hash equality comparison requires the full independent private reports. This run used the original MI1 DOS VGA game directory because the local file named `mi1.zip` did not match the C4 ZIP SHA-256 or open as the C4 edition. The checked-out CLI emitted all four reports under `FIXTURE/REPORTS`. The Workbench ZIP and component checks exercised the loader and filtering APIs on Windows. A manual desktop UI review remains outside this run.

## Reproduce and continue

Use fresh output paths under FIXTURE. These commands assume PowerShell, the checkout as the working directory, and the existing private fixture layout.

```powershell
$game = 'F:\Dev\SCUMMBUCKET\FIXTURE\mi2.zip'
$fixture = Split-Path $game
python -B -m scummbucket.object_relationship_audit $game --output "$fixture\REPORTS\mi2-relationships-next.json"
python -B -m scummbucket scene compile $game --recipe recipes/c6-woodtick.json --output-dir "$fixture\OUTPUT\woodtick-next"
python -B -m unittest discover -s tests
```

C6 acceptance is bounded to structural coverage, decoded resources and the representative runtime and creative checks above. Universal runtime placement, interaction, layering and alternate configuration coverage remain open. Keep original media and generated packages under FIXTURE.

**C7 — Audio and Font Studio.** Start with the existing original DOS resource inventory, native renderers and source-verified audio media links for Roland MT-32, AdLib, PC Speaker and Sound Blaster. Keep cue identity, rendition and runtime triggers separate. Reuse the [M4 glyph PNG and atlas pipeline](../M4_ASSET_COVERAGE.md) to inspect native glyph geometry, baseline and spacing, and character mapping. Test TTF/OTF viability with a small fixture-backed sample. Preserve source bitmaps and label any generated outlines or embedded bitmap strikes.

**C8 — Creative Workbench integration.** Connect the existing catalogue, authored scenes and per-state audit evidence. Carry game/edition and source identifiers across asset selection, palette changes and export. Surface evidence status for role, behavior and timing independently.
