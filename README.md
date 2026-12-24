# ScummBucket

**Status:** Research and Workbench integration on Windows

ScummBucket provides native DOS asset inspection, extraction, reconstruction
and a Windows Workbench for exploring and composing scenes. The supported
inputs are **Monkey Island 2: LeChuck's Revenge (DOS VGA)** and **The Secret
of Monkey Island (DOS VGA floppy)**.

## Supported game versions

| Game | Release | How to open it | Status |
| --- | --- | --- | --- |
| The Secret of Monkey Island | DOS VGA floppy, SCUMM v4 (`000.LFL`, `DISK01-04.LEC`) | Game folder or ZIP | Verified (owner's files) |
| Monkey Island 2: LeChuck's Revenge | DOS VGA, SCUMM v5 (`MONKEY2.000`, `MONKEY2.001`) | Game folder, ZIP or either file | Verified (owner's files) |
| Monkey Island 2: LeChuck's Revenge | Steam Special Edition: the classic DOS VGA files inside `monkey2.pak` (`classic/en/`) | The `.pak` file, or the Steam game folder that holds it | Verified 13 December 2026: both files are byte-identical (SHA-256) to the owner's DOS VGA files |
| The Secret of Monkey Island | Steam Special Edition (`monkey1.pak`) | Not supported | A different release: its classic files are a SCUMM v5-layout pair (`monkey1.000/.001`), not the floppy v4 files; see [the MI1 pak report](docs/research/MI1_SE_PAK_REPORT_20261213.md) |

Every other release, language and platform is untested. The Special Edition's remastered art and
audio stay [parked](docs/SPECIAL_EDITION_PARKED.md): the pak reader only copies out the classic data
files, into ScummBucket's own local-data folder, and never writes to the Steam folder.

**Windows release:** download `ScummBucket-<version>-setup.exe` from the repository's Releases
page and run it; ScummBucket appears in the Start menu (no Python or administrator rights needed). How releases are versioned,
built and checked is in [docs/RELEASING.md](docs/RELEASING.md); changes are in
[CHANGELOG.md](CHANGELOG.md).

From this checkout, install the Workbench dependencies and launch the app:

```powershell
python -m pip install -e '.[workbench,fontstudio]'
python -m scummbucket.workbench
```

The [Workbench guide](docs/M6_WORKBENCH.md) covers local imports, asset
previews, editing and scene exports. Run `python -m scummbucket --help`
for the combined command-line tools, including `panorama` and
`export-room23-capture`.

This branch brings the upstream visual research history into the Workbench
base. Its research tools include independent depth-plane reconstruction,
observed event replay and native indexed export.
The existing Workbench uses its existing preview and composition paths
while those interfaces await the later integration phase. Read the
[integration checkpoint](docs/research/RESEARCH_WORKBENCH_INTEGRATION.md)
for verified results, fixture requirements and remaining gates.

## Project foundations

- [Standing Project Instructions](docs/PROJECT_INSTRUCTIONS.md) — non-negotiable research, development, verification, error-reporting and GitHub rules.
- [Project Charter & Roadmap (v0.3)](docs/PROJECT_CHARTER_ROADMAP.md) — objectives, initial game coverage, phases P0–P8 and acceptance criteria.

## Core priorities

- Faithful decoding with reproducible source provenance.
- **Background animation as a first-class objective**, including objects, layers, palette effects, costumes and scripted motion.
- Character animation, backgrounds, objects and audio extraction.
- Asset-level scaling: nearest-neighbor by default, established optional pixel-art filters later.
- Explicit diagnostics: **always report errors; never hide them**.
- Honest coverage reporting: distinguish originals, decoded assets, reconstructions, enhancements, partial successes and unsupported mechanisms.

## Technical references

- [ScummVM](https://github.com/scummvm/scummvm) — primary engine and format research reference.
- [ScummVM Tools](https://github.com/scummvm/scummvm-tools) — complementary tool reference.

Reference implementations require independent validation against relevant game editions. Third-party licensing must be respected.

## Archive and research commands

The read-only CLI includes archive inventory, selective extraction, scene
compilation, palette events and native capture verification. Research
comparators use private, fingerprinted ScummVM captures and separately
document their supported room, playback and timing conditions.

The standard Windows workspace is `F:\Dev\SCUMMBUCKET` with **exactly three top-level folders**: `SOURCE` (owned code, tests and docs), `TOOLS` (external utilities such as instrumented ScummVM), and `FIXTURE` (original games, engine captures, exports, references and reports). The Git checkout is `SOURCE\ScummBucket`. Original MI2 is under `FIXTURE\GAMES\MonkeyIsland2_DOS_VGA`, room palette logs under `FIXTURE\CAPTURES\Room23`, outputs under `FIXTURE\OUTPUT` and validation reports under `FIXTURE\REPORTS\Room23`. For non-destructive migration from the earlier local paths, use [the workspace migration guide](docs/WORKSPACE_MIGRATION.md). From PowerShell, run:

```powershell
cd "F:\Dev\SCUMMBUCKET\SOURCE\ScummBucket"
python -m scummbucket inspect "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --json
python -m scummbucket extract "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 4 --tag CYCL --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room-004-cycl"
python -m scummbucket extract-id "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --directory DSCR --id 12 --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\script-012"
python -m scummbucket scenes "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 34
python -m scummbucket images "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 34 --object 358 --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\object358-new-output"
python -m scummbucket palette-probe "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 23 --ticks 0 35 71 107 --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room23-palette-new-output"
python -m scummbucket palette-map "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 23 --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room23-palette-map-new-output"
python -m scummbucket palette-sequence "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 23 --fps 30 --duration-seconds 4 --counter-rate 60 --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room23-sequence-new-output"
python -m pip install -e ".[gif]"  # Once, for optional GIF encoding
python -m scummbucket palette-gif "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 23 --fps 30 --duration-seconds 4 --counter-rate 60 --output "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room23-preview-new.gif"
python -m scummbucket palette-events "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 23 --duration-seconds 4 --counter-rate 60 --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room23-events-new-output"
python -m scummbucket render-events "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room23-events-new-output" --fps 60 --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room23-render60-new-output"
python -m scummbucket palette-probe "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 23 --ticks 0 1 4 9 --counter-increment 4 --output-dir "F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\room23-delta4-new-output"
python -m scummbucket verify-descumm "F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA" --room 34 --script 201 --object 358 --descumm "F:\Dev\SCUMMBUCKET\TOOLS\ScummVMTools\descumm.exe"
python -m unittest discover -s tests -v
```

Use `F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA` for the copied read-only original game files. General image exports go under `FIXTURE\OUTPUT` rather than the source checkout. Inputs and output locations remain CLI-configurable for other machines, and proprietary game bytes remain outside Git.

The `extract-id` command exports one validated resource by directory type and ID, with byte-exact source provenance. Global script 12 in the supplied MI2 sample, for example, is a 94-byte `SCRP` chunk. This does **not** interpret the script instructions.

The `scenes` command pairs `OBIM` and `OBCD` by their actual object IDs, reports multi-state image candidates, lists room palette cycles and nearby script/costume storage context, and records **raw opcode-pattern candidates** from room-local scripts with exact offsets. The raw scanner itself cannot confirm instruction alignment; that requires separate disassembly verification. In the private sample, **all 1,145 object-image chunks match object-code chunks by ID**, and **158 paired objects contain multiple visual states**. This is not evidence that the states animate during gameplay.

The inspector now resolves index directory IDs to individual room, script, sound, costume and font chunks. The supplied MI2 sample resolves **646 populated references**, with **142 unused slots** and zero reference mismatches. This does not mean scripts or assets have been decoded.

The optional `verify-descumm` command can check candidate instruction boundaries against the separately installed ScummVM Tools disassembler. The tool is available from [official ScummVM downloads](https://www.scummvm.org/en/downloads/). **The user completed the external verification on Windows:** all 17 candidate instruction starts in local scripts 201 (11) and 202 (6) matched, with zero conflicts or missing starts. This is evidence of instruction alignment, **not** runtime execution or animation timing. The CI tests still use mocked disassembler output; the new optional private integration test can reproduce the real check on a local machine.

For object **358**, the fingerprinted MI2 sample contains **17 independently confirmed opcode starts** across room 34 scripts 201 and 202 (**11 drawObject / 6 setState**). The user-supplied disassembly also establishes **interaction-driven state selection**: `min(15, 3*n-1+r)` for number `n=1..5` and random `r=0..2`. That does **not** establish gameplay execution, rendered appearance or fixed animation timing. See the [original evidence register](docs/research/P1_OBJECT_358_SCRIPT_SURVEY.md), [behavior analysis](docs/research/P1_ROOM34_OBJECT_BEHAVIOR.md) and [machine-readable event metadata](docs/research/P1_ROOM34_OBJECT_EVENTS.json).

### Experimental P2 image export

The `images` command can now decode native-resolution **RGBA PNG object states**, plus separately preserved **Z-plane mask PNGs**, from the subset of original DOS MI2 strip codecs implemented so far. It uses the room's original `CLUT` palette and `TRNS` transparency index without external graphics dependencies. Initial decoding of object 358 yields **16 states (56 × 40 pixels)** and **three mask planes per state**. This is a **research-stage pixel decoder**: output has not yet been compared pixel-for-pixel against a ScummVM reference rendering, masks are not composited into the room, and no animation timing is inferred. See the [P2 image-state research note](docs/research/P2_MI2_OBIM_STATE_DECODING.md).

For our separate **autonomous background-animation investigation**, the [palette-cycle candidate survey](docs/research/P4_PALETTE_CYCLE_CANDIDATES.md) now includes direct source evidence: **all eight palette-cycle ranges in room 23 and all five in room 109 occur in their decoded native background pixel buffers** (480 and 65 pixel positions, respectively). The experimental `palette-probe` command reuses the limited background strip decoder, rotates copied palette entries using **explicitly hypothetical counter increments** (default one per simulated update), and exports labeled PNG snapshots plus a provenance manifest. Source inspection confirms that ScummVM advances palette-cycle counters by `max(VAR_TIMER,VAR_TIMER_NEXT)` per actual cycle update. The new `--counter-increment` option permits controlled timing scenarios. **It does not establish that any hypothetical increments match real gameplay.** The four `CYCLE_FLAGS_UNVERIFIED` warnings remain visible.

**Observed room-23 VGA gameplay evidence (2026-11-08):** A user-supplied 30-fps recording was aligned to the original 320×144 background. Of **480 source CYCL pixel positions**, **457 (95.2%)** exhibited strong color changes across 19 sampled frames, versus **1.43%** of comparison-region non-cycle pixels. All eight color pairs alternated with observed median swap intervals closely matching a **hypothetical ~60 counter-units/second** interpretation of their SCUMM rates. This is **strong visual/spatial and cadence corroboration** of water shimmer, **not** an authenticated runtime palette trace or frame-perfect animation reconstruction. New `palette-map` exports native-coordinate source pixel overlays, individual masks and provenance. See [room-23 VGA video spatial and cadence validation](docs/research/P4_ROOM23_VGA_SPATIAL_VALIDATION.md).

### Experimental P4 palette animation frame sequence

The new `palette-sequence` command exports a room's **native 8-bit indexed PNG frame sequence** while retaining the **same source pixel indices** in every frame. Frame-specific `PLTE` chunks represent modeled palette rotations; separate outputs preserve the initial source-indexed background, original `CLUT` RGB bytes and a detailed SHA-256 manifest.

For the fingerprinted room 23, a **four-second, 30 fps, 60-counter-unit/sec** configuration requests 120 PNG frames. The 60-unit model comes from the supplied VGA gameplay video and is **video-calibrated, not independently engine-timer verified**. The exporter models one palette update per output frame, doesn't assert seamless looping and does **not** composite actors, objects, depth masks or script-driven lighting. No animated WebP/APNG container is generated in this first pass. No extra graphics dependency is required.

Read [the P4 PNG sequence-export scope and acceptance criteria](docs/research/P4_PALETTE_SEQUENCE_EXPORT.md). Public CI tests the encoder, synthetic timing, manifest and failure paths; the optional original-archive regression has not yet been executed locally in this review.

### GIF preview and palette-event timeline

The optional **`palette-gif`** command exports a playable-once native-resolution GIF and an adjacent JSON manifest (install once with `python -m pip install -e ".[gif]"`). It reuses the indexed-background model from the PNG exporter. Consecutive sampled frames rendering identically are merged into one GIF segment with the correct accumulated duration; **nonadjacent recurrences remain separate**. The JSON manifest preserves every modeled palette rotation, including visually ineffective rotations, together with exact sample timing fractions, resource hashes, original indexed-pixel and CLUT fingerprints, warnings and limits.

The GIF writer is Pillow's maintained LZW encoder; after encoding, ScummBucket reopens the GIF and compares **every RGB frame and GIF duration** to the indexed-color source model. An encoder mismatch or missing library is an explicit failure. GIF playback timing has **10 ms resolution** and may be clamped by some viewers. **The GIF is a nonlooping convenience preview, not an authoritative indexed resource or a verified engine-timer capture.** The prior 120 PNG frames included 16 unique full-palette states; that does not imply the GIF will have exactly 16 frame segments, because states can recur later.

See [P4 GIF preview implementation and verification status](docs/research/P4_PALETTE_GIF_PREVIEW.md). The original archive is not modified and no game-derived image files are committed to the repository.

### Experimental FPS-independent source palette timeline

The new **`palette-events`** command exports a portable bundle containing one original indexed PNG, the exact original 768-byte `CLUT`, and `timeline.json` with source hashes, indexed-pixel fingerprint, original `CYCL` metadata, ordered model-event ticks and RGB palette changes. It independently verifies replay at **15, 30 and 60 fps** without rerunning the cycle algorithm. Palette rotations that are invisible on this background remain in the event log rather than being discarded.

**Its model is intentionally different from the earlier GIF/PNG exports.** It assumes a palette update once per *counter unit* instead of once per output frame. The approximately 60 counter units/sec rate is video-inferred for fingerprinted room 23, but the **engine scheduler has not been measured**. This is a transparent experiment, not a silent replacement or a verified ScummVM runtime trace. The existing `palette-sequence` and `palette-gif` outputs are unchanged.

See [P4 experimental counter-unit palette timeline](docs/research/P4_PALETTE_EVENT_TIMELINE.md). It needs no optional Pillow dependency.

### Render original indexed PNG frames from a saved event bundle

Use **`render-events`** to select a playback FPS **after** exporting a `palette-events` bundle. This command verifies the saved event timeline, exact indexed PNG source, original CLUT, file SHA-256 values, and every palette RGB patch. It **does not need the original game archive**, reinterpret `CYCL`, or rerun the palette model. Result frames are lossless native indexed PNGs plus a `render-manifest.json`, created without overwriting existing files.

The renderer explicitly warns when a selected FPS skips intermediate states that still exist in the source event log. For the verified uploaded four-second room-23 bundle, **15 fps samples 60 frames but misses 5 event states; 30 fps samples 120 frames but misses 2; and 60 fps samples 240 frames and misses none** under the *synthetic* update schedule. At 60 fps, the current 240-frame limit is reached.

The uploaded source bundle was independently checked: the 320×144 indexed background and 768-byte CLUT match their manifest fingerprints, and all **19 recorded event timestamps / 32 modeled rotations** replay with exact before/after palette SHA-256. This establishes **bundle consistency**, not actual ScummVM engine timing. Old GIF and PNG commands use a different hypothetical update-call cadence and have not been silently altered.

See [saved event-bundle renderer and actual room-23 verification](docs/research/P4_EVENT_BUNDLE_RENDER.md). No Pillow dependency is required.

The [Room 23 5/10/60-Hz scheduler sweep](docs/research/P4_ROOM23_SCHEDULER_SWEEP.md) adds independently verified 5-Hz synthetic timing against both prior GIFs and a source-derived 1-Hz stress-test prediction: 28 instead of 32 rotations after four full 60-unit callbacks. A subsequent user-run 1-Hz stress experiment confirmed the live 60/60 timer override with fast mode off and visibly abrupt background changes; exact RGB palettes remain unrecorded. The [Room 23 six-unit cadence comparison](docs/research/P4_ROOM23_SIX_UNIT_COMPARISON.md) independently confirms that the user-generated 10-fps, six-counter-unit GIF shares identical RGB pixels with the prior event GIF at all 40 corresponding 100-ms points: 14 vs 20 GIF segments, 13 vs 17 unique states, no changes outside the 480 water-cycle pixels. Those GIFs remain synthetic previews; the later [first real Room 23 palette trace](docs/research/P4_ROOM23_FIRST_LIVE_PALETTE_TRACE.md) independently records **180 actual SCUMM callback palettes**, though the recording has no closing `END` marker. The [P4 Windows engine-capture runbook](docs/research/P4_WINDOWS_TRACE_RUNBOOK.md) now supplies checked PowerShell source setup, an MSYS2 UCRT64 SCUMM-only build helper, and a fail-closed runner for real Room 23 captures at the 6- and 60-unit regimes. The initial Windows MSYS2 compile correctly exposed that V1 used C stdio functions forbidden in engine code. The corrected **V2 hook uses ScummVM-native `Common::DumpFile`** and includes a guarded in-place upgrade; the user subsequently confirmed a successful V2 Windows build and supplied 180 live palette samples. Formal complete-trace import and independent binary attestation remain outstanding. A guarded source-hook generator for pinned ScummVM `v2026.4.0` and a strict `import-scummvm-palette-log` converter form the optional [P4 real-engine capture bridge](docs/research/P4_SCUMMVM_ENGINE_TRACE_CAPTURE.md). Synthetic bridge tests passed, V1 compilation failures were diagnosed, and the user confirmed the full corrected V2 build. **The supplied 180-sample live capture is incomplete (no END)** and remains outside the strict importer acceptance path. For exact verification against a developer-captured ScummVM palette trace, `verify-palette-trace` compares per-update timer variables and 768-byte RGB palette samples with the source-based model. It reports the first mismatch and differing palette indices; the input must identify its archive fingerprint, engine build and exact capture point. The [first live Room 23 capture](docs/research/P4_ROOM23_FIRST_LIVE_PALETTE_TRACE.md) matches the source CYCL model in **180/180** recorded palettes across two phase-aligned segments (172 held-out exact predictions), but is incomplete (no END). A [subsequent fully completed 256-sample capture](docs/research/P4_ROOM23_COMPLETE_6UNIT_TRACE.md) matches **256/256** actual palette states (253 held-out predictions), with a valid `END|256|limit`; all its timer pairs are **6/6**, despite the filename saying stress. **No actual 60-unit capture has yet been obtained.** The separate [phase-aware Room 23 research command](docs/research/P4_ROOM23_PHASE_AWARE_VERIFICATION.md) now supports these incomplete but structurally valid SBP4 records while preserving the original strict importer/verifier unchanged: `python -m scummbucket analyze-room23-palette-log <MI2 archive> --raw-log <capture.raw.log> --output <report.json>`. The source CLUT and live BEGIN palette differ due to four stable runtime noncycle overrides and an active cycle phase. **Incomplete traces remain incomplete, and phase agreement does not authenticate the binary or verify full room compositing.** The phase-aware command now reports the observed timer-pair histogram and the Windows runner rejects a stress-label attempt with no actual 60/60 samples. See [P4 runtime trace contract and visual-check instructions](docs/research/P4_RUNTIME_PALETTE_VERIFICATION.md). The four `CYCLE_FLAGS_UNVERIFIED` warnings remain visible.

See [P1 prototype documentation](docs/P1_PROTOTYPE.md) for supported behavior, failure reporting and remaining limitations. The sample game files must remain outside the repository.

## Current status

As of 12 November 2026, historical P0 evidence from [closed PR #2](https://github.com/87otlto-coder/Scummbucket/pull/2) is preserved unchanged in [P0 research provenance](docs/research/P0_RESEARCH_PROVENANCE.md). The 161-commit head of [closed PR #3](https://github.com/87otlto-coder/Scummbucket/pull/3) is an ancestor of the current P4 research branch. The accumulated development is under review in [**draft PR #8**](https://github.com/87otlto-coder/Scummbucket/pull/8) and **has not been merged into `main`**. P1/P2/P3/P4 are not declared complete across games or editions; known gaps include cross-edition compatibility, general script-driven scene reconstruction, natural Room 7 entry and audio decoding.

Commercial game files and extracted copyrighted game assets must not be committed to this repository. Use authorized local copies for integration testing; favor synthetic fixtures in version control.

Repository: https://github.com/87otlto-coder/Scummbucket

## DOS music rendering

Use `scummbucket render-music` to produce the verified Woodtick AdLib suite, standalone themes and bridge stems from the original DOS VGA game files. The optional Windows backend and exact fixture requirements are documented in the [Woodtick render guide](docs/MI2_DOS_WOODTICK_RENDER.md).
