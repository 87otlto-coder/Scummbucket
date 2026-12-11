# C9 — Workbench evidence and portability acceptance

Continued from `2d7b0b8bb5c39b1ccece968434952f971954ef7f` on draft PR #33.

## Workbench changes

- Coverage lists the selected game and edition, catalogue record denominators,
  records with packaged media, media reference counts, and reported statuses.
  Unreported catalogue statuses remain visible. The underlying catalogue
  coverage details remain available in the same window.
- MI2 environmental evidence links from a physical room to its catalogue
  objects and from an object back to its physical room. The object picker
  labels the number of stored states and retains the original scope of the
  evidence.
- A moved project can use a byte-identical background ZIP beside the project
  under its saved filename. The Workbench also accepts a registered,
  byte-identical relocated catalogue. Saving after a successful reopen
  records the recovered paths. No filename match bypasses checksum checks.
- An open failure names the expected game and edition, the catalogue
  fingerprint, or the missing or changed media role and path. The error
  directs the user to register the original catalogue copy or restore the
  exact file. A failed reopen leaves no partially loaded document.

## Portable catalogue coverage

Counts describe the registered private M5 MI1 and M4 MI2 portable catalogues.
The entries with packaged media and their denominators are shown below.

| Asset kind | MI1 DOS VGA floppy | MI2 DOS VGA |
|---|---:|---:|
| Room | 81 / 81 | 110 / 110 |
| Object | 606 / 939 | 595 / 1,145 |
| Costume | 120 / 120 | 161 / 162 |
| Font | 4 / 4 | 8 / 8 |
| Sound | 108 / 124 | 198 / 199 |
| Script | 0 / 0 | 0 / 167 |
| Media references | 4,143 | 7,157 |
| Unique files hash-verified | 3,604 | 6,335 |
| Missing or changed files | 0 | 0 |

The native audit records 83 physical MI1 rooms, with two zero-height
backgrounds excluded from this portable catalogue. MI1 objects include
333 empty image chunks and five separate mask failures. The MI2 room audit
accounts for 550 empty object image records and 1,047 decoded states.
The MI2 costume audit retains 12 truncated and seven bounded selections,
alongside two unlinked physical COST chunks. Portable sound records do not
represent all directory slots or prove every rendition can be played. MI2
scripts in this delivery carry structural evidence. Some older MI1 rows do
not expose a generic status. See [C6's native audit](C6_MI2_COMPLETION.md)
for complete native object and costume denominators and known failures.
The native catalogue validator checked all 11,300 references to 9,939
unique files. The per-kind results and catalogue fingerprints are in the
private `catalogue-validation.json` manifest.

## Scene review

| Environment | Observed result |
|---|---|
| MI1 Room 39, layouts 9 and 18 | The 640 × 144 panorama's two 320 × 144 halves matched the existing native capture RGBA and depth masks exactly. Twenty scene tracks and 17 distinct authored palette samples at 90 ms cadence. |
| MI1 physical Room 58, logical 201, 202, 220 | Three distinct configurations matched native entry RGBA and depth masks exactly. They contain 9, 9, and 11 tracks. Layout 202 saved and reopened with one track hidden and all 20 sampled frames identical. |
| MI2 Room 9, Bloody Lip | The earlier accepted six-track package loaded in Create, saved, and reopened with all 132 sampled RGBA frames identical. |
| MI2 Room 36, pump palette | Native 320 × 144 palette package preserved 24 frame-zero alpha holes and all 20 sampled RGBA frames across project reopen. This exercise retains the standalone authored palette treatment. |
| MI2 Room 7, Woodtick | The edited C8 project reopened from a relocated catalogue and a sibling ZIP. All 160 RGBA samples matched the C8 export. The Explore selector navigated to Object 41 and back to the room. |

Native capture identity was checked with the published SHA-256 values in the
room configuration records. The comparison covered five viewports of
320 × 144 pixels for RGBA and depth, with zero differing samples. Authored
playback and portable project reopen comparisons have separate denominators.

## Recovery checks and Windows regression

The Tk harness exercised the normal Workbench callbacks with private
fixture paths. Wrong edition, changed catalogue, missing ZIP, changed ZIP,
missing actor media and changed actor media were all rejected with distinct
diagnostics. Restoring the original ZIP and media reopened the edited scene
and reproduced all 160 samples. The relocation test used a byte-identical
catalogue copy with the media required by that project. A stale registration
for the old copy did not block the verified relocated copy.

Windows test discovery used both DOS fixtures, real descumm, the private
palette trace, Pillow and FontTools. **357 passed, one skipped** because the
Windows sandbox did not provide symlink creation.

Private validation and preview outputs are under `FIXTURE/OUTPUT/C9`.
Per-scene and recovery records are in `scene-validation.json`,
`scene-project-roundtrips.json` and `project-recovery.json`. The test log is
`FIXTURE/REPORTS/C9-windows-tests.log`. Game archives, captures, previews,
portable media and settings stay outside Git.

## Next

The C1–C9 checkpoint is ready for owner acceptance within the tested scope.
Open the C8 Woodtick project and the C9 alternate-layout projects in the
desktop Workbench, review interactive usability, and confirm the intended
release scope. Keep nonlinear game behavior and exhaustive semantic review
as separate evidence work.
