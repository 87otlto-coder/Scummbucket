# M4 coverage report for review

**Status: M4 acceptance remains open.** This report summarizes measurements
from the Windows private fixture and the synthetic regression suite.
The [M4 checkpoint log](M4_ASSET_COVERAGE.md) contains reproduction commands
and details of each comparison.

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
An in-memory decode reproduced the stored digest. The runtime inventory
display remains unverified.

The Room 23 timed reference comparison matched 8,017,920 indexed background
pixels and 8,017,920 RGBA pixels across masked and unmasked captures.
Disabling the depth mask caused 2,036 pixel differences. The comparison
supplied captured palettes, placements and one actor's limb cursors.
Separate original-engine observations matched 256/256 palettes and post-update
cycle counters at both the 6-unit baseline and the controlled 60-unit delta.

A stateful actor trace replay matched 68 cursor samples across two consecutive
Room 12 animation selections using the recorded selections and advance events.
A separate cross-room comparison matched all 341 multi-actor reference frames
with captured draw state, masks, and backgrounds. Reversing draw order caused
1,128 differing pixels. The two comparisons exercise separate paths.

An independent synthetic archive-to-recipe check compared four CLI-rendered
frames against 100 hand-authored pixel expectations. It exercised two actor
timelines, an inherited-limb transition, a shared palette update, a prop state
change, a cropped camera and a mask. All pixels matched. Removing the mask
produced six differences. Verification and frame export succeeded after the
archive was moved aside.

The held-out audio test verified native AdLib end-of-track with a trace-only
capture. The signal reached digital silence before the stop block. Runtime
sequence endings, loop measurements, and tail behavior remain representative
evidence rather than full-library coverage.

## Open acceptance items

- Costume 129 points to one truncated cel through 12 directions. Its 2 × 2
  header requires four pixels, and the bounded payload decodes three.
  Source offsets and failing limb/cursor details are in the private report.
  The 11 long cycles have joint cursor periods between 2,508 and 572,880
  ticks. Their limb cels decode. Compiled scenes now sample long stateful
  intervals on demand, with synthetic verification. Full-period
  original-game exports remain unverified.
- Original actor initialization and transitions remain unverified for
  representative partial costumes, including Largo. Static initialization
  evidence does not establish game execution order.
- The resumable batch command packages the supported room, object and font
  exports alongside supplied scene and audio manifests. Room layers and depth masks, object
  states and masks, and font atlases, character maps and optional glyph PNGs
  now emit verified links automatically. Compiled scene packages can be
  linked to rooms and costumes, including long on-demand animation tracks.
  Sound catalogue records can link verified loop and end-of-track evidence
  and optional WAV captures. Sound Blaster WAVs can be checked sample for
  sample against their archive chunks. Multiple media manifests can feed a
  single portable catalogue.
  Inventory presentation, broad costume and audio media coverage, and
  individual failure resolution still need work.
  The batch was verified on synthetic graphics, a compiled scene and a
  source-verified WAV. Recovery was verified for a missing manifest file.
- Script-driven room behavior and dynamic palette changes remain partial.
  The controlled engine stress run does not establish natural 60-unit
  scheduler behavior.
- Runtime inventory presentation and archive-to-recipe acceptance on
  an original-game held-out scene still need evidence. The independent
  archive-to-recipe fixture is synthetic. Original-game reference
  comparisons provide observed actor and room state.
  The two requested original-game demonstrations remain outside this report.
- Owner review and acceptance are pending.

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
The available trace lacks the rejection stage, so the cause and any
dependency on game state remain unresolved.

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
Sound 1 still needs a bounded loader recovery and runtime verification.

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
