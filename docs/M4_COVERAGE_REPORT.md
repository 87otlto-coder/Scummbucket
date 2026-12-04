# M4 coverage report for review

## M4 delivery on 4 December 2026

The private asset library and portable catalogue are built and verified.
Woodtick is ready for owner review. The preferred Bloody Lip Crowd Heads
preview is accepted and was packaged from the existing compiled scene.
PR [#30](https://github.com/87otlto-coder/Scummbucket/pull/30) remains
open and unmerged. The branch contains the accepted M1-M3 engine baseline
and the M4 delivery workflows. The delivery tools require no change to the
optional BigR backend.

| Deliverable | Verified private output |
|---|---|
| Room graphics | 110 room layers and 108 room masks. The layer count includes five fully transparent layers. |
| Object graphics | 1,047 states and 929 masks across 595 objects with images. An additional 550 object records have no separate graphics. |
| Bitmap fonts | Eight atlases, eight character-map files and 736 glyph PNGs. The maps preserve the glyph metrics for M5. |
| Browse previews | 110 room thumbnails and 33 inventory-state thumbnails with static pickup evidence. The earlier runtime verification of eight inventory draws is separate evidence. |
| Costumes | 3,205 playable selections across 161 costumes. The owner report records 3,719 empty slots, 257 cold starts with no drawable cels and 12 directions that reference the truncated Costume 129 cel. The previews use the explicitly selected Room 7 CLUT. |
| Native WAVs | 407 of 409 renditions. AdLib 193/194, Roland MT-32 141/142, PC Speaker 65/65 and Sound Blaster PCM 8/8. |
| Portable catalogue | 1,791 records, 7,157 validated media links and 6,335 unique files. The 167 script records carry metadata. |
| Woodtick | A 784 � 144 authored scene, eight PNG stills, an eight-second looping GIF and a self-contained ZIP. The GIF stores 91 frames after identical samples are combined. |

The audio batch reconciled the 17 earlier WAVs and added 390 verified
sequenced renditions. The combined library contains 167 complete tracks,
46 observed-loop captures, 186 bounded previews and eight native PCM
samples. All 100 trace-derived capture budgets produced complete tracks.
Sound 130 on AdLib and MT-32 completed the 24-second mixer run and emitted
jump events, but its PCM was silent in the default path. Both attempts
remain recorded with their console logs. A suitable saved context would
be needed to check whether it produces audible music. The batch also
flags renditions whose alternate contextual branches remain unverified.

Woodtick uses the original Room 7 palette cycles, four costumes stored
in Room 7, independent character timings and authored position and scale.
Largo initializes before the later limb-inheriting selections. The
compiled and portable packages matched across all eight stills. Every
actor produced visible pixels across the 25 ms timeline samples. Placement
and timing were authored for the panorama. Owner review of the visual
composition remains open.

### Private output locations

Paths below are under `F:\Dev\SCUMMBUCKET\FIXTURE`.

| Output | Path |
|---|---|
| Woodtick recipe, scene, stills and GIF | `OUTPUT\M4-Woodtick-final` |
| Accepted Bloody Lip preview and package | `OUTPUT\M3-Room9-Crowd-Heads-5bd4521e-4d17-4522-a9b6-8fef5dba2ac7\review.gif` and `OUTPUT\M4-Bloody-Lip-accepted-package` |
| Graphics and thumbnails | `OUTPUT\M4-graphics-delivery` and `OUTPUT\M4-asset-previews` |
| Costume library, manifest and selection report | `OUTPUT\M4-costume-delivery` |
| Native audio jobs, report and media manifest | `OUTPUT\M4-audio-delivery` |
| Portable catalogue and media | `OUTPUT\M4-portable-delivery\catalogue.json` |
| Pack, inventory and regression evidence | `REPORTS\M4-final-pack-20261204.json`, `REPORTS\M4-final-media-inventory-20261204-r2.json` and `REPORTS\M4-final-regression-with-private-20261204-r2.log` |

Follow the exact [local reproduction commands](M4_LOCAL_EXPORTS.md) for
Woodtick, graphics, audio, packaging and regression. The fixture, generated
game media, renderer binaries, ROMs and private captures are kept locally.
M5 can use the catalogue to browse already exported media and bitmap glyphs.
Creative Workbench UI development and installable TTF and OTF conversion
remain M5 work.

The GitHub Python regression workflow passed at the original handover
checkpoint `b1a5454` and the audio delivery checkpoint `412f078`.
The final Windows private-archive suite ran 261 tests with three skips
and no failures. The PR shows the latest pushed checkpoint and its
workflow status.

## Earlier coverage and verification checkpoints

The tables and acceptance gates below record the evidence available before
the delivery above. The [M4 checkpoint log](M4_ASSET_COVERAGE.md) contains
details of the underlying comparisons.

| Area | Baseline | Current evidence |
|---|---|---|
| Directory inventory | 646 linked records | 646 linked records. Repeat audits produced identical reports for the same inputs. |
| Rooms | 110 image layers and 108 masks decoded | All 110 layers accounted for, including five partially transparent and five fully transparent layers. The audit records 127 palette cycles across 21 rooms. |
| Costumes | 162 opened, 2,636 drawable direct entries, 636 direct failures | The stateful cold-start audit found 3,194 drawable entries inside the joint sampling budget and 11 longer cycles whose limb cels all decode. Of 3,474 populated slots, 257 had no drawable cels and 12 failed. The direct path reports 2,639 drawable entries. |
| Objects | 1,145 records, 1,047 image states and 929 object masks | All verified by the native coverage run. 550 records have no separate images. The script audit verified all 2,285 declared object verb entry points. |
| Fonts | 8 decoded, 736 glyph references | Bitmap text renders with explicit RGB slot colors. Synthetic pixel checks cover signed bearings, advance, transparent slots and missing colors. |
| Scripts | 167 global scripts resolved to bytes | Disassembly-backed audit of 167 global and 832 room script chunks, plus 1,145 object verb chunks. Six static initialization instructions supplied both costume and initialization-animation constants. |
| Audio | 199 sound resources resolved to bytes | 409 renditions structurally audited, including 299 with event-driven control flow, 102 linear endpoint candidates and eight exact sampled lengths. One held-out AdLib ending and two hardware-specific loop traversals were observed. |
| Catalogue | Coverage report only | 1,791 portable records with stable IDs, storage links and script evidence. Category refreshes validate provenance. Media packaging and room PNG batches can resume with hash checks. |

## Held-out checks and runtime validation

The seeded provenance check independently checked one archived record per
category and rejected a corrupted sound digest. The selected visual records
include a 320 × 144 room layer with two masks, a costume with 32 drawable
cold-start directions, and a two-bit font with 101 glyphs. The selected object
has no separate graphical states. A second seeded selection from graphical
objects with explicit pickup operands found a 16 × 16 state and one mask.
An in-memory decode reproduced the stored digest. A separate native Room 7
trace verified eight ownership transfers and eight corresponding inventory icon
draws. Pickup 49 selected Room 94 object 990, whose IM01 decode matched all 960
indexed draw pixels. A diagnostic cross-room substitution established that its
transparent-capable strips use the display room's transparency index. A
synthetic regression verifies compilation with display-room colors and
transparency and standalone export with source-room settings. The native
probe invoked the pickup script directly.

The Room 23 timed reference comparison matched 8,017,920 indexed background
pixels and 8,017,920 RGBA pixels across masked and unmasked captures.
Disabling the depth mask caused 2,036 pixel differences. The comparison
supplied captured palettes, placements and one actor's limb cursors.
Separate original-engine observations matched 256/256 palettes and post-update
cycle counters at both the 6-unit baseline and the controlled 60-unit delta.

Native replay matched 145 cursor samples across Rooms 9 and 12. The
Room 5 probe matched all 306 samples, while its cold-start control produced
590 mismatches. Largo's forced Room 7 trace matched all 320 cursor
snapshots with explicit per-limb facing changes. Removing those events
reproduced 18 differences. Cold starts lost active limbs and changed 368
pixels in a separate post-turn draw comparison.

Ordered restores and persistent viewport replay matched all 271 frames of
a scripted Room 7 scrolling run. A corrected-camera capture with Largo
matched all 131 indexed viewport and text-composite frames. Paired SDL
captures then verified RGB565 presentation on all 132 frames with the
software cursor suppressed. With the cursor enabled, the differences were
confined to its 15 × 15 region. These are controlled runtime comparisons
with captured inputs. The independent archive-to-recipe test below uses a
synthetic fixture.

An independent synthetic archive-to-recipe check compared four CLI-rendered
frames against 100 hand-authored pixel expectations. It exercised two actor
timelines, an inherited-limb transition, a shared palette update, a prop state
change, a cropped camera and a mask. All pixels matched. Removing the mask
produced six differences. Verification and frame export succeeded after the
archive was moved aside.

Audio verification includes all eight sampled Sound Blaster renditions,
nine sequenced renditions with eligible WAVs, 100 trace-derived capture
budgets, three representative default loops, and the contextual Room 7 to
9 marker handoff on AdLib and Roland MT-32. A capture budget records
runtime timing evidence and leaves WAV coverage to be verified separately.

## M4 feature freeze

M4 delivery focuses on asset extraction, playable animation and native audio
exports, portable catalogue links, and authored demonstration scenes. The
existing runtime comparisons remain regression evidence. Room 28 uses
captured prop and actor draw state. Independent reconstruction of its
entry scripts is outside M4 scope, and held-out scene acceptance may use
an explicit recipe. Costume 129 is an accepted bounded decoding exception.

## Remaining acceptance gates

| Gate | Evidence still needed |
|---|---|
| Costume completeness and exception handling | Costume 129 still points to one truncated 2 × 2 cel through 12 directions. Its bounded payload decodes three of four pixels. The 11 long cycles passed full-period cursor replay against the on-demand sampler. Original-engine full-period capture and export coverage remain open. |
| Original gameplay and script-driven behavior | The forced Largo and inventory paths verify runtime behavior for observed selections. The natural triggers and general discovery of the necessary script state remain open. Dynamic palette and room script behavior still need broader independent coverage. |
| Full-library media | The resumable batch validates supported graphics and supplied media on synthetic fixtures. The native metadata sweep established 3,205 drawable costume selections and 409 sound renditions. Media coverage is still incomplete across costume selections and native hardware variants. |
| Blind acceptance | The seeded probes covered Room 81 background and object frames, a Room 59 actor cursor sequence, inventory resource selection, a musical cue across three hardware variants, and a font phrase. Room 28 matched 32 final indexed and RGB viewport checksums using observed draw state and a palette predicted from the archive, the outgoing palette and measured timers. Held-out archive-to-recipe export remains a delivery check. |
| Demonstrations | The existing Bloody Lip Crowd Heads preview is the preferred review variant and shows Guybrush with his head visible. Four local Room 9 scene folders passed provenance and load checks. The Woodtick 784 × 144 source panorama is verified. A playable Woodtick scene and refreshed demonstration packages remain outstanding. |
| Release acceptance | Consolidate M1–M3 regression evidence, record the complete batch run and individually justified exceptions, and obtain owner review of the final report. |

The latest Windows suite ran 257 tests with eight skips and no failures.
Repository commits contain code, synthetic fixtures, and aggregate findings.
Original-game inputs and runtime captures remain in the private fixture.

## Existing sequenced audio capture audit

A read-only audit checked 17 local capture manifests that explicitly
identified AdLib, Roland MT-32 or PC Speaker. It checked archive provenance,
renderer hash, a unique native rendition, logged playback boundaries and,
for WAV captures, PCM geometry, hash and non-silence.

| Native rendition | Sound IDs with eligible WAVs | Trace only | Native renditions still without an eligible WAV |
| --- | --- | --- | ---: |
| AdLib (ADL) | 11, 108, 154 | 55 | 191 |
| Roland MT-32 (ROL) | 11, 108, 154 | None found | 139 |
| PC Speaker (SPK) | 11, 112, 154 | None found | 62 |

Thirteen WAV captures passed, representing nine distinct renditions.
The AdLib and Roland captures of sound 108 include an observed loop
traversal. The other qualifying WAVs have fixed capture budgets with no
verified natural stop. AdLib sound 55 has a verified natural stop and
mixer telemetry from a trace-only capture. Three older manifests lack a
rendition tag. Each corresponding sound and hardware pair has another
capture that passed. These figures describe the audited local captures.
No capture files were copied into the repository.

The capture checklist can be rebuilt from a native archive and any number
of existing capture directories.

```powershell
python -B -m scummbucket.audio_capture_checklist $archive --capture $capture
```

The checklist omits renditions with verified WAVs. It lists trace-verified
natural endings first, then static endpoint candidates, then renditions
with control flow or possible runtime dependencies. Static endpoints
remain candidates until a runtime capture verifies the ending. Rejected
captures are listed in the JSON and set exit code 2.

The DOS VGA checklist contains 392 pending renditions. AdLib sound 55
has an observed natural ending, 99 renditions have linear endpoint
candidates, and 292 have authored control flow or possible runtime
dependencies. Nine renditions with eligible WAVs were excluded.

A trace with a verified natural stop and at least one mixer block of
observed trailing silence can provide a WAV capture budget. The budget
adds half a second after the later of the end of the stop block and the
last nonzero PCM frame, then rounds up to whole seconds at 48 kHz. Static
endpoints leave the budget unset.

For AdLib sound 55, the stop block began at frame 39,424 and the last
nonzero PCM frame was 27,870. The minimum with the margin is 63,552
frames, rounded to a two-second capture budget of 96,000 frames. A
synthetic WAV exercised the budget, runtime audit and portable batch.

The checklist's `trace_queue` gives untested static endpoint candidates
an initial trace-only window. It rounds the latest linear endpoint up
to whole seconds, adds two seconds, and orders candidates by endpoint
confidence and probe duration. The initial DOS VGA queue had 99
candidates with windows of 3 to 11 seconds.

Three-second trace-only probes verified an end-of-track stop for AdLib
sound 37 at frame 2,560 and for PC Speaker sound 14 at frame 3,584.
Their measured signal tails yield WAV capture budgets of three seconds
and one second respectively. The updated queue contains 97 initial
probes. The two verified endings remain pending WAV coverage.

Run a checklist's trace queue with the trace-capable renderer.

```powershell
python -B -m scummbucket.audio_trace_probes $archive $renderer $checklist --output-dir $probeDir --runtime-bin $runtimeBin
```

Rerun the same command to reuse verified attempts with matching archive,
renderer, sound, hardware and frame budget. Failed attempts are kept for
diagnosis and subsequent attempts use new directories. The report
distinguishes natural endings, other stops, budgets reached without a
stop, and failures.

The remaining 97 initial DOS VGA probes recorded 94 natural endings.
PC Speaker sounds 25 and 52 reached their frame budgets with trailing
silence and no stop event. AdLib sound 1 failed to start twice in the
renderer. The resume run reused all 96 verified traces. Together with
the first three traces, 94 renditions now have a derived WAV budget.
AdLib sounds 32 and 33 and Roland MT-32 sound 29 have verified stops
but need longer traces to establish the required trailing silence.

### Longer probes for unresolved endings

| Hardware | Sound IDs | Trace window | Observed stop frame | Derived WAV budget |
| --- | --- | ---: | ---: | ---: |
| AdLib | 32, 33 | 16 s | 239,616 | 16 s |
| Roland MT-32 | 29 | 12 s | 119,808 | 7 s |
| PC Speaker | 25, 52 | 15 s | 175,616 | 5 s |

All five longer probes observed a natural end and enough trailing silence
to derive a budget. The PC Speaker renditions for 25 and 52 are
byte-identical. Their first three-second probes finished before the
actual stop at about 3.66 seconds, despite the much earlier static
endpoint and the trailing silence. The checklist now has 99 WAV budgets.

AdLib sound 1 has a linked ADL rendition with a parsed track endpoint.
Both standalone attempts reported that the renderer could not start the
sound and then entered the debugger until the process timed out. The
local iMUSE source has distinct rejection paths for a pending trigger,
resource lookup, driver selection, player allocation and parser startup.
The initial trace lacked the rejection stage. The diagnostic build below
identified the failure and verified recovery.

### AdLib sound 1 startup diagnosis

The diagnostic build exits cleanly on a failed start and reports the
failure stage. For sound 1 it reported `missing_rendition`. Resource
debug output showed the engine read a `SOU ` wrapper with declared
payload length zero and returned no resource. The native catalogue
found a single bounded `ADL ` chunk immediately following that wrapper
inside the enclosing `SOUN` resource. The runtime reader loops over the
declared inner payload, so it never reaches that chunk. This failure
precedes driver selection and parser startup.

As a control, the new build reproduced sound 55's stop at frame
39,424 and last nonzero PCM frame at 27,870 in a trace-only run.

The trace renderer now recovers a zero-length `SOU ` wrapper when the
requested AdLib chunk occupies exactly the rest of the enclosing
`SOUN` resource and the bytes fit within the file. Normal rendition
selection then handles the recovered chunk. Sound 1 reached a natural
ending at frame 18,432 and its last nonzero PCM frame was 4,090,
yielding a one-second WAV capture budget. Sound 55 reproduced the
previous trace without taking the fallback. The refreshed checklist
has 100 derived WAV budgets and no remaining initial trace probes.

### Runtime capture planning for authored control flow

All 292 pending control-flow renditions contain an unconditional jump
or authored loop that can be investigated with a standalone trace.
For 162 renditions the boundary audit found no conditional jumps,
marker IDs or unknown control events. The other 130 need a saved-state
or gameplay trace to verify contextual behavior alongside their default
path: 60 AdLib, 61 Roland MT-32 and nine PC Speaker.

The checklist lists the conditional jump hook IDs and marker IDs per
rendition. An unarmed nonzero jump hook is skipped. A marker only
releases commands if it matches the iMUSE queue, so a marker alone
does not establish a transition. One pending rendition, AdLib sound
178, also has an unknown control event that needs interpretation.
The classification describes the evidence each probe can collect.
It does not establish that every listed event is reachable.

### Representative standalone loop checks

| Hardware | Sound | Authored source → destination tick | Observed source → destination tick | Returns | Interval in frames at 48 kHz |
| --- | ---: | --- | --- | ---: | --- |
| AdLib | 16 | 2400 → 480 | 2397 → 480 | 3 | 95,744–96,256 |
| Roland MT-32 | 163 | 3760 → 1840 | 3757 → 1840 | 6 | 84,864–85,248 |
| PC Speaker | 40 | 9625 → 1944 | 9624 → 1944 | 2 | 536,064 |

All observed returns matched the authored track and destination tick.
The renderer logs the MIDI parser playback cursor during the jump
callback. The parser dispatches the event before updating that cursor
to the event tick, which explains why the logged source ticks precede
the authored ticks by one to three. The MT-32 trace also recorded a
forward entry jump before its repeated backward returns. All three
probes reached their capture budgets while still playing. These
trace-only results verify the selected default loops.

### Contextual marker handoff

Existing AdLib and Roland MT-32 gameplay traces independently show the
same room 7 to room 9 branch. Script 96 queued two triggers for sound
101. Marker 0 fired at track 0 tick 13,360 and released a jump to
track 1 tick 1,840. Marker 1 fired at track 1 tick 1,920 and released
the commands that started sound 103 at track 0 tick 0. Both marker
positions match the corresponding native renditions. An earlier
marker 0 at tick 11,440 occurred before the queue was armed and
did not release the branch. This verifies the contextual handoff
for both captured drivers.
