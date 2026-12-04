# M4 coverage — first checkpoint

Stacked on M3 at f843aef. No original assets are committed.

The strict opaque room decoder remains unchanged by default; opt-in
`allow_transparency=True` returns original indices plus a binary alpha plane,
applied only on transparency-aware strips using the room TRNS index.
Transparent layers require composition context. The five fully transparent
8-pixel-wide resources are not ordinary wallpapers.

The CHAR decoder preserves glyph dimensions, signed bearings, advances and
packed color-slot pixels without guessing runtime colors. Source layout reference:
https://sources.debian.org/src/scummvm/2.9.0%2Bdfsg-1/engines/scumm/charset.cpp
The direct COST playback path allows timed blank 0x7b cels but does not implement
persistent stop/resume/counter state. Reference:
https://sources.debian.org/src/scummvm/2.9.0%2Bdfsg-1/engines/scumm/costume.cpp

Private chat adapter probe: 110/110 room layers decoded, five fully transparent;
8/8 CHAR resources with 736 nonzero glyph references. Revised costume probe:
2636 direct visual entries versus 2404 on the same 2048-tick ceiling,
161/162 costumes with at least one pose, 154/162 with a multi-tick sequence.
3719 unused directional slots, 184 empty poses, 18 hidden-only entries,
636 remaining unsupported/failed entries. All 199 SOUN containers bounded
structurally: 194 ADL, 142 ROL, 65 SPK, 8 SBL renditions.
These are adapter findings, not results from executing this native code.
Windows private scan and reference comparisons remain outstanding. No audio
render sweep, script disassembly, Largo fix or M1 palette integration claimed.

Run synthetic tests: `python -B -m unittest discover -s tests -p test_m4_coverage.py`.

## Native coverage command

Run from the repository root against the private DOS archive. The report
separates unsupported or empty animation slots from drawable entries and
does not count raw scripts or sound chunks as decoded assets. Optional
PNG output preserves room layer alpha, not a guessed scene composition.
The standalone scanner is a first-pass audit; native execution still required.

```powershell
$root = 'F:\Dev\SCUMMBUCKET\FIXTURE'
$game = Join-Path $root 'GAMES\MonkeyIsland2_DOS_VGA'
$stamp = [guid]::NewGuid().ToString('N')
python -B -m scummbucket.asset_coverage $game --output (Join-Path $root "REPORTS\M4-$stamp.json") --room-images (Join-Path $root "OUTPUT\M4-RoomLayers-$stamp")
```

The original game data and generated outputs remain outside Git.

## Native Windows baseline

The metadata-only audit ran against the private DOS VGA fixture at
`61dd79c689c9ab755d4997ccdcbeb4ce9b58fbf2`. Run the command above
without the optional room-image argument to reproduce it. Two reports
generated with distinct output paths were byte-identical. SHA-256 checks
before and after the first run matched for both original archives.

| Measurement | Native result |
|---|---:|
| Populated directory references linked | 646 |
| Room layers decoded | 110 |
| Room layers with partial transparency | 5 |
| Fully transparent room layers | 5 |
| Room depth masks decoded | 108 |
| Object records | 1,145 |
| Object records with separate images | 595 |
| Object records with multiple states | 158 |
| Object image states decoded | 1,047 |
| Object depth masks decoded | 929 |
| Costumes opened | 162 |
| Costumes with a direct pose | 161 |
| Costumes with a multi-tick direct pose | 154 |
| Directional entries with a direct pose | 2,636 |
| Directional failures | 636 |
| Fonts decoded | 8 |
| Glyph references decoded | 736 |
| Sounds resolved to archive bytes | 199 |
| Global scripts resolved to archive bytes | 167 |

Rooms 20, 32, 36, 49 and 74 contain partial transparency. Rooms 99, 100,
101, 102 and 107 are fully transparent. The directional audit also
recorded 3,719 unused slots, 184 empty poses and 18 hidden-only entries.
Costume 129 still reports truncated cels and has no successful direct
pose. The audit does not establish the cause of that failure.

The native results reproduce the overlapping adapter counts. Native
hardware rendition counts, palette cycles, stateful playback, script
disassembly and reference-render fidelity remain unverified by this
run. The Windows regression suite ran 217 tests with eight skips and
no failures.

## Structural sound and palette inventory

The coverage command now uses the M2 sound container parser. The private
fixture yielded 199 parsed containers and 409 bounded renditions (194
AdLib, 142 Roland MT-32, 65 PC Speaker and 8 Sound Blaster). The report
records per-rendition source offsets, lengths and hashes. Structural
parsing is tracked separately from archive resolution. No audio synthesis
or PCM validation is performed by this check.

The same audit lists 127 palette-cycle records across 21 rooms, using
the archive inspector's decoded CYCL metadata. These counts cover the
authored records and do not verify runtime cycle activation or timing.

## Metadata catalogue

Build a deterministic, portable JSON catalogue from the native coverage
report. The catalogue retains archive provenance and audit diagnostics,
assigns stable resource keys, and links objects to their source rooms.

```powershell
python -B -m scummbucket.asset_catalogue build $report --output $catalogue
python -B -m scummbucket.asset_catalogue validate $catalogue
python -B -m scummbucket.asset_catalogue inspect $catalogue --room 20 --kind room
```

Set the two paths to a coverage JSON report and a new catalogue JSON
file before running these commands. Building from an existing report
does not reopen the game archives. The private report yielded 1,791
records and repeated builds had matching hashes. The metadata catalogue
currently has room-to-object links. Script-derived relationships and
exported media references remain outside its schema.

## Stateful costume playback

`CostumePlayback` accepts explicit animation selections and ticks and
provides the limb cursors expected by the existing compositor. A selection
can leave limbs untouched, clear them, hide them while their cursors
advance, or reveal their current pose. The player tracks animation and
sound counters while stepping over counter commands in multi-frame ranges.
It uses the classic v5 behavior described by the ScummVM 2.9.0 classic
costume loader. Counter-only ranges that cannot advance are rejected.

The synthetic regression covers a partial selection inheriting a second
limb, hide and resume, both counters, a timed blank, an explicit limb
clear and mixed looping and hold-last behavior. The direct-pose compiler
and audit still use their existing playback policy. The native fixture
audit matched the previous checkpoint byte for byte. Runtime verification,
script-derived initialization and recipe integration remain outstanding.

## Stateful scene recipes and audit coverage

Set `"stateful": true` on an actor to carry its limb state across the
existing animation selections in its `states` timeline. Each interval
uses its own `tick_ms` for sampling. At an exact tick boundary the
previous selection advances before the new selection is applied.
Stateful intervals support 1–2,048 ticks and use explicit recipe times
in place of phase, looping and base-animation overrides. Repeated poses
in an interval reuse their compiled image. Existing recipes retain
their direct-pose playback.

On the private fixture, 3,474 populated directional slots were sampled
from fresh limb state. 3,191 reached a drawable cel and repeated within
the limit, 257 had no drawable cel, 11 exceeded the tick limit and 15
failed decoding. These counts do not establish original initialization
or a complete composed pose. The direct-pose metric remains 2,636.

| Costume | Archive offset | Failed directions | Diagnostic |
|---|---:|---:|---|
| 50 | 4443091 | 2 | Invalid cel dimensions |
| 61 | 5413058 | 1 | Invalid cel dimensions |
| 129 | 7662434 | 12 | Truncated cel |

The JSON report identifies the animation, direction, limb and cursor
for each cel failure. To resolve them, compare the exact cursor and cel
boundary with a runtime trace before altering run decoding. For the 11
long sequences, measure limbs independently before choosing a longer
composite sampling budget.

Coverage now records 612 LSCR, 110 ENCD and 110 EXCD chunks under
their source rooms. The catalogue links global resources to directory
storage rooms. Storage provenance does not establish runtime triggers.
Verified script operands and actor initialization remain outstanding.

Use `--checkpoint-dir` on the audit to resume successful costume
checks by source hash. Unresolved ranges are audited again. Choose a
new report path on each invocation. The verification run reused a
directory containing 108 checked costume entries and produced a report
identical to the first run with the same inputs.

The synthetic scene regression checks a two-limb silhouette, an
inherited limb after a stop command, camera translation and the
difference caused by omitting initialization. The Windows suite ran
220 tests with eight skips and no failures. Original-room palette
timing in the compositor, native hardware audio fidelity, and blind
whole-game acceptance remain open.

## Incremental catalogue updates

Pass `--previous` with one or more `--kind` arguments to refresh complete
categories from a coverage report. Selected categories replace their
records and coverage counters. The existing catalogue and archive are
read-only. Use a new output path.

```powershell
python -B -m scummbucket.asset_catalogue build $report --previous $catalogue --kind sound --output $updated
python -B -m scummbucket.asset_catalogue validate $updated
```

The update validates archive provenance and references across the merged
catalogue. Refreshing sounds against the unchanged private coverage
report produced a byte-identical copy of the 1,791-record clean build.
Synthetic validation also exercises replaced records, changed counters,
dangling room references and mismatched provenance.

## Global script operand audit

With official ScummVM Tools descumm available, run the audit against
one or more global scripts using repeated `--script` arguments. Omit
that option to process all linked global scripts. The audit requires
emitted opcode positions to agree with the source bytes and records
per-script failures, executable provenance and disassembly hashes.

```powershell
python -B -m scummbucket.script_relationships $game --descumm $descumm --output $scriptAudit
python -B -m scummbucket.asset_catalogue build $report --previous $catalogue --kind script --script-audit $scriptAudit --output $updated
```

The first implementation records start/stop sound, start music and
animate actor operands. Constants and runtime variables have separate
fields. An instruction boundary and its operands do not establish
reachability or execution. Actor-costume assignment, local and object
scripts, and control-flow analysis remain open.

The Windows security scanner blocked the official Tools ZIP before its
checksum could be verified. The package was not expanded or executed.
Synthetic tests cover immediate operands, indexed variables, truncated
operands, mismatched opcode boundaries, and catalogue provenance checks.
No private script operands have been verified by this checkpoint.

### Private Windows verification

The local descumm executable supplied through the project tools folder ran
against all 167 linked global scripts with zero failures. The audit
recorded 550 animateActor, 143 startSound and 34 stopSound instructions.
The audit was imported as a script-only refresh and validated against
the complete 1,791-record catalogue. Counts describe static instruction
operands. Local and object scripts and runtime execution remain unverified.

### Room script verification

Use `--room-scripts` for all rooms or repeat `--room` to select room
IDs. The private audit verified all 832 room script chunks (612 LSCR,
110 ENCD, 110 EXCD) with zero failures. It recorded 2,436 animateActor,
191 startSound and 70 stopSound instructions. Object verb scripts are
still outside this pass.

Import the room audit using `--kind room --script-audit $roomAudit`
against a previous catalogue. This preserves the global script audit
while attaching room script evidence to its source room. The import
checks the tag, archive offset and byte length against the room
inventory. The merged private catalogue validated all 1,791 records.

### Actor costume and room evidence

The audit now reports costume assignments when Costume is the first
ActorOps subcommand and room assignments from putActorInRoom. Operands
are read from the archive at independently verified instruction
boundaries. A later subcommand may require parsing a variable-width
operand or a string before reaching it, so this pass stops at the
first subcommand.

All 167 global and 832 room script chunks passed the refreshed audit.
It found 227 costume assignment instructions, including 74 with both
operands constant, and 473 actor room assignment instructions, including
390 with both operands constant. These are script instructions. Actors
may receive different costumes in different branches or at different
times. The combined catalogue validated all 1,791 records. Object verb
scripts and runtime actor initialization remain open.

### Object verbs and extended actor operations

Use `--object-scripts` to audit VERB chunks. Each verb entry offset
must appear as a disassembled instruction boundary and agree with
the source bytes. Object evidence uses VERB-chunk-relative offsets.
Import with `--kind object --script-audit $objectAudit` and a fresh
coverage report that includes object verb chunk locations.

The private sweep accounted for 1,145 VERB chunks. 693 passed
independent instruction checks covering all 2,285 declared verb
entries. The other 452 contained no verb entries. The merged
1,791-record catalogue includes global, room and object evidence.

The actor operand audit now walks fixed-width and variable-valued
ActorOps subcommands and records costume and init animation
assignments. Across the three script scopes it found 483 costume
assignments and 15 init animation assignments. It explicitly flagged
92 ActorOps lists at an unsupported subcommand boundary, such as
Name string data. Later operands in those lists remain unresolved.
Runtime reachability and actor initialization are still unverified.

### Authored actor initialization pairs

All 92 previously unresolved ActorOps lists stopped at the Name
subcommand. The audit now skips bounded, NUL-terminated plain names
and leaves encoded string controls unresolved. The private sweep
resolved all 92 lists and found 497 costume assignments and 17 init
animation assignments across global, room and object scripts.

The audit records a candidate initialization pair only when a single
ActorOps instruction supplies constant actor, costume and init
animation operands with no unresolved subcommands. Six occurrences
yielded five distinct triples. Cross-checking every authored direction
for the six occurrences produced 24 drawable cold-start results.
These checks establish decoding coverage. They do not establish when
the engine applies the init frame, facing, or branch selection.

## Palette cycling in compiled scenes

A scene recipe can opt in with
`"palette_cycle": {"tick_ms": 25, "counter_delta": 2}`. The compiler
uses the selected room's authored CYCL records and these explicit timing
inputs to compile a palette timeline. Version 2 packages preserve room
palette indices and separate alpha for actors and objects. Assets bound
to the room palette receive the same current palette during composition.
Independent actor timing and existing depth masks continue to apply.
Version 1 packages still load with their original static palette behavior.

Synthetic checks compare background, actor and object pixels before and
after a rotation, verify that an unaffected actor palette index retains
its color, and render frames out of timestamp order. A native GIF export
sampled 16 frames from an independently compiled synthetic package.
The Windows suite ran 228 tests with eight skips and no failures.

The recipe supplies a constant counter delta and update interval.
Original script-controlled palette events and timer calibration remain
open. This change has no original-room runtime fidelity claim.

### Explicit palette updates

A recipe can supply `palette_cycle.updates` in place of a fixed
interval. Each update has an `at_ms` and either a `counter_delta`
or an `index` and three-byte `rgb` list. Counter deltas advance the
authored room cycles. RGB edits directly change the shared palette.
Events at the same time apply in recipe order and produce one palette
state for rendering. Times begin after zero and end before the scene
duration. The fixed-interval recipe remains supported.

The synthetic composition regression now checks irregular counter
updates, an ordered same-time RGB edit, and rejection of out-of-order
events. The synthetic preview samples 16 frames in two seconds.
Explicit updates allow a recipe to encode observed timing once that
timing is available. This pass does not recover it from original
scripts or runtime traces.

### Room 23 captured palette timing

The palette timing audit feeds observed timer deltas and elapsed
timestamps into the scene compiler's palette scheduling code. Run
`python -B -m scummbucket.palette_timing_audit $game --trace $trace --output $report`.
The report records archive/capture palette differences and the
first divergent update. A divergent trace produces a report and
returns exit code 2.

Both private captures differ from the archive CLUT before their first
logged update. With the captured initial RGB palette and counters
initialized to zero, the normal trace matched all 256 update samples.
The stress trace matched zero of 256 and diverged at the first update
on indices 176, 177, 188 and 189. The cause remains unresolved.
The comparison verifies the palette schedule at logged times.
Composited pixel fidelity and the pre-capture runtime state were
outside this check.

### First divergence and initial counter contract

Both Room 23 captures recorded 256 timer pairs of 6/6. The capture
labelled stress therefore did not measure the intended 60-unit run.
Both describe the same hook order: capture the initial palette before
the first logged cyclePalette call, then sample after each call and
before palManipulate. The normal capture has a 40,746 ms wall-clock
gap. The stress-labelled run has a maximum gap of 105 ms. Neither
trace logs pre-capture cycle counters or intervening script writes.

The first mismatch swaps both entries in cycles 1 and 7. The authored
ranges are 176–177 and 188–189, both with delay 71 and forward flags.
At delta 6 the zero-phase model moves counters from 0 to 6 and
predicts no rotation. If the observed swaps were cycle rotations,
each counter was at least 65 before the call (65–70 for a normalized
counter). Two-color ranges swap identically in both directions. The
swaps do not identify the initial counters or establish whether a
script wrote the colors. The extra baseline difference at 180–181
is consistent with earlier palette activity. The existing phase-fit
research uses early reference samples for calibration, so it is
evidence of compatibility and cannot independently initialize replay.

The timing audit optionally accepts an `initial_cycle_counters`
object keyed by every authored cycle ID. Values are observed counters
immediately before the first recorded cyclePalette call. Existing
traces without the field use an explicitly labelled zero-counter
assumption. Capture effective delays and flags alongside counters
when investigating runtime mutations. Keep pre- and post-update RGB,
room-entry/reset markers and script writes in future instrumentation
when testing competing explanations.

The first-divergence JSON includes expected and observed RGB per
affected index, predicted rotations, before/after counters, both
timer values and the derived delta. A private regression preserves
the normal trace's 256/256 result. Final composited pixel validation
is a separate acceptance check.

### Pre/post palette-state capture

The audit accepts `--state-sidecar` with the existing trace JSON. The
sidecar starts with a tab-delimited SBP4STATE v1 header and holds one
before and one after row per palette update. Each row records the
sequence, sample position, RGB palette and 16 ordered cycle slots
with ID, counter, effective delay, flags and color range. The audit
cross-checks the paired RGB data with the trace, validates initial
authored cycle definitions and uses the observed initial counters.
It reports changes between one call's post-state and the next call's
pre-state. Those observations cannot identify which script or palette
effect wrote the changed state.

The local Windows capture build adds this sidecar alongside the
existing SBP4 log in a fresh working directory. The original binary
is preserved. The windowless attempts did not produce a usable Room
23 capture. The importer was verified against synthetic before/after
records, including an out-of-order rejection and a detected
inter-update change. The private normal timing regression still
matches 256/256. A fresh instrumented room capture is needed to
verify the complete path against the runtime.

### Independent desktop capture result

The OpenGL desktop run completed 256 paired Room 23 updates. The
compiler schedule matched all 256 post-update RGB palettes and a
separate replay check matched all eight authored counters after
every update. Both timers were six throughout. No RGB or cycle
state changes were observed between updates in this capture.

The measured pre-update counters were 70, 36, 33, 18, 4, 18, 70,
and 36 for cycles 1–8. The captured initial RGB palette exactly
matched the historical stress-labelled capture. Replaying the
historical trace with these independently measured counters matched
all 256 historical samples. This establishes a reproducible
initial-state explanation for the old divergence. The historical
counters themselves were never recorded. No later reference palette
samples were used to initialize either replay. A genuine 60-unit
stress capture and final composited pixel checks remain open.

### Indexed compositor and representative audio validation

Run `python -B -m tools.verify_compiled_room23 $fixture` to compare
the indexed compositor at the timestamps in the private Room 23
walk capture. Both the indexed actor and the indexed background
receive the captured room palette at each timestamp. The check
compared 8,017,920 background indices and 8,017,920 composited RGBA
pixels across 87 masked and 87 control frames. All matched. Removing
the depth mask yielded 2,036 differing pixels. The fixture verifies
a single actor with captured placement, cursors, and palette values.
It does not test a newly inferred actor timeline or a true 60-unit
runtime capture.

Read-only checks on an existing four-variant sound bundle verified
archive tags, renderer selection logs and PCM hashes for AdLib,
Roland MT-32 and PC Speaker. Each had 144,000 stereo 48 kHz frames
with signal and no clipping. The Sound Blaster WAV independently
matched 924 unsigned mono samples decoded from its archive chunk,
at 11,025 Hz. The synthesized takes are three-second samples.
They establish representative pipeline integrity and do not
establish playback completeness or all-rendition fidelity.

### Held-out catalogue provenance check

Run `python -B -m tools.verify_catalogue_sample $game $catalogue --seed m4-catalogue-holdout-2026-12-01`.
The command selects one record per kind by a hash of the seed and stable
ID without consulting decode status. It checks the catalogue against the
archive and emits identifiers and verification scope. The private pass
matched all six selected records, including a separate check of the
selected object's OBCD ID and VERB locations. An intentionally corrupted
copy of the sound digest was rejected. This is a provenance and lookup
acceptance check. Blind visual, audio and scene export acceptance remain
open, as does a true 60-unit runtime capture.

### Static audio boundary audit

Run `python -B -m scummbucket.audio_boundaries $game --output $report`
to audit playback metadata without rendering sound. The private run
parsed all 409 renditions: 299 contained authored iMUSE control
flow, 102 exposed linear end-of-track candidates, and eight had
exact decoded PCM sample counts. The report records endpoint ticks,
linear MIDI times, and the archive offsets of relevant iMUSE events.
Linear times omit runtime branch decisions, script control, and
synthesizer tails. The audit does not establish audible endings
or the first complete runtime loop.

### Controlled timer stress acceptance check

The timing audit now reports a histogram of effective timer deltas
and checks model counter values against paired post-update observations.
`--require-timer-delta 60` fails unless every captured update used 60.
The private 6-unit capture remains a 256/256 RGB and counter match
but correctly fails the 60-unit requirement. A synthetic regression
checks single-rotation behavior even when 60 crosses several
nominal thresholds in one call.

The separate local capture probe can temporarily feed 60 to both
timer inputs around the captured cyclePalette call and restore them
before other effects run. This is an instrumented engine stress
test. Natural scheduler behavior at a 60-unit cadence requires
separate evidence.

The controlled Windows engine run completed all 256 updates with a
logged effective delta of 60. The compiler matched all 256 RGB
palettes, and the counter comparison found zero mismatches. The
sidecar recorded no RGB or cycle state changes between updates.
The hook restored both original timer variables before palette
manipulation, preserving the natural cadence outside the measured
calls. Captures and the modified ScummVM build remain local.

### Observed audio loop traversals

Use `python -B -m scummbucket.audio_runtime_audit $capture --output $report`
to check existing native renderer captures. The audit verifies the
start, hardware tag, fixed frame budget and WAV PCM hash. It reports
an observed traversal when one jump enters a track position and a
later backward jump returns to that position with no intervening
logged jump for that sound.

Five private captures validated. Sound 108 yielded one observed
traversal in each of its AdLib and MT-32 captures, spanning about
89.269 s and 89.277 s respectively at the mixer's trace resolution.
Three long sound 154 captures recorded forward jumps but no
complete return in the available logs. All five jobs ended at
their fixed capture budgets. A natural ending requires a separate
stop observation and tail measurement.

### Runtime stop evidence and PCM tails

The audio runtime audit records the final nonzero PCM frame and
trailing digitally silent frames. A natural stop requires a renderer
event tagged end_of_track. When an observed stop is present, the
audit reports the post-stop capture length and signal span separately.
Synthetic captures verify both paths with the same PCM and different
stop evidence.

No existing held-out linear-end candidate had a paired capture in
the inspected output directories. A read-only check of the existing
AdLib demonstration found 104,888 trailing zero frames at 48 kHz
but no stop event. That capture does not establish a natural ending
or a post-stop tail duration. Runtime end-of-track instrumentation
and a held-out capture remain open.

### Held-out natural ending

The native renderer now logs an end_of_track stop at the start
frame of the mixer block in which the sequencer handles MIDI
end-of-track. This records the cause at the point the player
clears the sequence. Trace-only mode uses a versioned render job,
records the final nonzero frame in memory, and writes no audio file.
Older backends reject that job format before capture.

A fixed hash seed selected Sound 55 AdLib from 51 eligible linear
end candidates without previous demonstration IDs. The private
trace-only run confirmed the ADL tag and recorded an end-of-track
stop in the block starting at frame 39,424 (0.8213 s at 48 kHz;
block width 128 frames). The static linear endpoint was 0.8260 s.
The final nonzero PCM frame was 27,870, before the stop block, and
the capture was silent after the stop. These measurements verify one
held-out native sequencer ending. The case has no measurable
post-stop tail, so a cue with a sustained tail remains to be tested.

### Held-out graphical pickup candidate

The script audit now reads v5 pickupObject operands from verified
instruction boundaries. Catalogue inventory lookup joins constant
object and nonzero room operands to decoded object states. A zero
room operand uses runtime context and is left unresolved. Run
`python -B -m scummbucket.asset_catalogue inventory $catalogue` on
a catalogue built with the updated global, room and object script
audits.

The private sweep verified 454 pickup instructions and found 33
graphical candidates with explicit static room evidence. A fixed
seed selected one candidate independently of pixel appearance. Its
16 × 16 state and one depth mask decoded in memory, and the PNG
digest matched the previous audit. The state is fully opaque. This
verifies a stored graphical state and an authored pickup operand.
Runtime inventory display and selection of its graphics remain open.

### Actor selection and transition replay

`scene verify-actor-trace --timeline` accepts consecutive selections
and advance events from a ScummVM log. It starts with fresh limb
state and compares raw cursor values, including the one-shot flag.
It does not use observed cursors to seed state. The Room 12 capture
matched all 68 samples across two selections. It supplies the
selections and advancement times, so automatic game initialization
and transition discovery remain open. The synthetic case exercises
retained limbs and rejects a changed cursor.

A separate read-only cross-room replay matched all 341 multi-actor
reference frames. It used observed draw state and masks. Reversing
actor order produced 1,128 differing pixels. This comparison
checks composition given captured context, while the timeline
comparison checks cursor state across recorded selections.

### Held-out synthetic archive-to-recipe acceptance

Run `python -B -m unittest discover -s tests -p test_m4_scene_acceptance.py -v`.
The fixture authors a small archive and four independent pixel
references. It uses CLI compilation, verified asset loading,
pixel comparison and PNG export. All 100 pixels matched across
the four frames. The missing-mask control caused six differences.
The package played and exported after the source archive was moved.
This validates the combined recipe path with original synthetic
data and leaves the original-game held-out scene open.

### Cel boundary diagnosis

The remaining dimension failures in Costumes 50 and 61 were complete
zero-area cel headers. The decoder now consumes no pixel runs for
such a cel, preserves its relative movement for the following limbs,
and omits zero-area placements from sprite bounds. Synthetic checks
cover both ordinary and scaled rendering. The Room 23 comparison
still matches all reference pixels.

The fresh stateful audit improved from 3,191 to 3,194 drawable
directional entries. Only Costume 129 still fails stateful cel
decoding. Its twelve failed directions share the same cel at
resource offset 155. The 12-byte header specifies 2 × 2 pixels.
The payload occupies offsets 167–168 and the costume ends at offset
169. The two runs decode three pixels. A bounded read has no
remaining byte to decode a fourth pixel. No synthetic pixel is
substituted. Original execution of the affected resource remains
unverified.

The native audit gives truncated cels a structured diagnostic with
the cel and payload offsets, resource limit, decoded pixel count,
and required pixel count. The costume checkpoint namespace was
updated so existing cached decoder results cannot mask the change.

### Long joint cursor periods

The audit now resolves a sequence that exceeds the joint sampling
budget by decoding each limb up to its own repeated cursor. It
records each limb's transient length and period. The joint cursor
period is the least common multiple of the limb periods after
all transients have settled. This treats cursor state separately
from cumulative animation and sound counters.

All 11 former tick-limit cases had decodable limb cels. Their
combined cursor periods ranged from 2,508 to 572,880 ticks, with
no transient in these 11 cases. The synthetic regression checks
two coprime limb cycles and a one-shot limb with a transient.
Coverage differentiates these cases from sampled joint playback.
Full-period scene playback and export remain outside this check.

### On-demand long costume playback

Stateful scene intervals longer than 2,048 ticks compile to scene
format version 3. The package stores each limb's cursor track and
repeat index plus one checksummed costume asset per resource.
The player resolves each limb from the requested timestamp and
composes that pose with the current palette. Visual cursors carry
into the next authored state. The recipe does not execute sound
or animation counter effects. Shorter intervals still compile
through the existing frame path, and versions 1 and 2 still load.

A synthetic 2,491-tick joint cycle was sampled out of order after
40 complete repetitions. Its distant and post-transition frames
matched a short replay, including native scaling, a cropped camera,
masking and palette cycling. A changed costume asset failed hash
validation. The private Room 23 comparison still matched all
reference pixels, and the native audit report matched the previous
checkpoint byte for byte. Full-period original-game exports remain
unverified.

### Resumable room exports and portable media links

Pass `--room-images $layers --resume-room-images` to the native
coverage command to reuse matching room PNGs or finish a partial
directory. Use a new report path. A differing file is preserved and
the report records its export failure separately from image decoding.

Build a media package from a metadata catalogue and a manifest with
schema `scummbucket-media-input/1`. Each row in `media` contains a
stable `key`, a `role`, the source `path` relative to the manifest,
and its lowercase `sha256`.

```powershell
python -B -m scummbucket.asset_media pack $catalogue $mediaManifest --output $package
python -B -m scummbucket.asset_media validate (Join-Path $package 'catalogue.json')
```

The packager uses content hashes in relative filenames. Failed
entries are reported by key and role. A retry reuses verified files,
and the catalogue publishes only when every requested link checks.
A synthetic package validated three references to two files and
repacked with all files reused. A corruption control failed without
overwriting the destination. Native room PNG resume also produced
identical successful reports and diagnosed a corrupted PNG.
Other native batch export categories still need integration.

### Native graphics manifests

`asset_coverage` can write a media manifest directly from the
verified room layers, object-state PNGs and object depth masks
that it exports. Place the output directories under the manifest's
parent so their paths stay portable.

```powershell
python -B -m scummbucket.asset_coverage $game --output $report --room-images $layers --object-images $objects --media-manifest $mediaManifest
python -B -m scummbucket.asset_catalogue build $report --output $catalogue
python -B -m scummbucket.asset_media pack $catalogue $mediaManifest --output $package
```

Use new report and manifest paths with `--resume-room-images` or
`--resume-object-images` to retry. A corrupt destination remains
intact. The audit preserves its decode result and reports the
separate export failure. The new manifest lists verified files
and records how many requested exports failed.

The native synthetic fixture generated nine verified links and
the packager deduplicated them to four files. The manifest remained
byte-identical on resume. A conflicting object file caused an
explicit partial result while the eight unaffected links remained
available.

### Room masks and font atlases

Add `--room-depth-masks` with `--room-images` to include room depth
mask PNGs. Add `--font-images $fonts` to export an atlas and JSON
character map per font. Use `--resume-font-images` to reuse verified
font files, and keep the font output directory under the media
manifest's parent.

The atlas uses native glyph rectangles and a reversible grayscale
mapping of color slots for preview. The character map records the
original codes, signed bearings, advance, font metrics, original
color map, atlas coordinates and source and atlas checksums.
Slot zero is transparent. Runtime text colors come from the caller.

The synthetic pipeline verified pixels for a binary room mask and
a two-bit atlas. A complete synthetic package produced 12 verified
links to seven unique files, with byte-identical media manifests
on resume. Individual glyph PNGs remain a separate export task.

### Individual glyph PNGs

Pass `--font-glyph-images` with `--font-images` to include one
native-size transparent PNG for each nonzero-area glyph. Individual
images and the atlas share the reversible color-slot preview
palette. Each character map entry identifies its glyph PNG by
catalogue role and checksum, and retains original metrics. Zero-area
glyphs retain metrics and carry an explicit zero_area status.

The option writes a separate characters-with-glyphs map, so
resuming an atlas-only export preserves the existing map. The
synthetic test compared a glyph pixel for pixel with its atlas
rectangle, verified the portable reference, and checked that a
zero-area glyph emits no image. A separate three-glyph synthetic
package validated five links across its atlas, map and glyph files.

### Portable scene and costume animation packages

Build a checksummed ZIP from a compiled scene manifest and link it to
its source room and all referenced costumes:

```powershell
python -B -m scummbucket scene media-manifest $scene --catalogue $catalogue --output-dir $bundle
python -B -m scummbucket.asset_media pack $catalogue (Join-Path $bundle 'media.json') --output $package
```

The scene packager checks archive, room and costume provenance and
includes only the scene manifest and its declared, hash-verified
assets. The catalogue uses one relative ZIP reference per linked
asset and deduplicates shared bytes. Scene validate, render and
verify-pixels accept the ZIP directly. Version 3 limb cursor tracks
and their COST data travel with the package.

The synthetic long-animation package verified two links to one ZIP,
repacked deterministically, and replayed after the package moved and
the source archive and scene were set aside. Sampled pixels after
40 joint periods matched the reference replay. This verifies
portability with synthetic data. Batch creation of a complete
original-game costume media library remains open.

### Portable audio capture evidence

Build portable media links from completed single-sound captures:

```powershell
python -B -m scummbucket.audio_media $catalogue $capture --output-dir $audioMedia --evidence-only
python -B -m scummbucket.asset_media pack $catalogue (Join-Path $audioMedia 'media.json') --output $package
```

The audit matches archive provenance and a unique native rendition in the
catalogue. It checks renderer selection and capture bounds against the log.
For WAV captures it also checks the PCM hash. Trace-only captures validate
their signal bounds and playback events against mixer telemetry. Evidence JSON
carries the renderer and console hashes and the catalogue rendition checksum.
Omit evidence-only when an existing WAV should travel with its evidence.

A synthetic WAV and its end-of-track evidence survived publication and
validation as two separate links. A private evidence-only package validated
one AdLib ending and two loop captures across two sound IDs. It contains no
WAV or raw trace files. The current tool covers sequenced renderer captures.
Linking source-verified Sound Blaster sample exports remains open.

### Source-verified samples and combined media packages

Use `--soundblaster SOUND_ID WAV --archive $game` with audio_media
to verify an existing sampled WAV. The verifier locates the
native Sound Blaster rendition and checks mono unsigned PCM,
sample rate, sample count, exact sample bytes and archive checksum.
Evidence-only mode publishes JSON and leaves the original audio
where it is.

```powershell
python -B -m scummbucket.audio_media $catalogue --archive $game --soundblaster $sound $wav --evidence-only --output-dir $sampleEvidence
python -B -m scummbucket.asset_media pack $catalogue $graphicsManifest $sceneManifest $audioManifest --output $package
```

Each media manifest's paths stay relative to that manifest. Generated
manifests record the archive provenance, and the packager rejects
mismatched sources or duplicate roles for one asset. Input order
does not affect the packed catalogue.

A private read-only wave comparison checked all 924 samples in one
Sound Blaster rendition. Its evidence was combined with three prior
sequencer reports, without copying any WAV or raw log. A separate
synthetic package merged graphics, a playable scene and a verified
sample in five references to four files. A changed sample byte
and a mismatched archive fingerprint were both rejected.

### Resumable batch exports

Run the batch with an archive and a fresh output directory.

```powershell
python -B -m scummbucket batch $archive --output-dir $batch
```

Repeat `--media-manifest` for prebuilt scene and audio manifests from the
same archive. Supply `--script-audit` to include script relationships and
repeat `--category` to select from room, object and font. The batch writes
coverage and failure reports under `reports/`. A successful run writes
`portable/catalogue.json` and verifies every linked file. An incomplete run
exits with code 2. After repairing a missing input file, rerun with the
same options and `--resume` to reuse verified exports and checkpoints.
Changes to the archive, selected categories or input manifest contents
require a fresh output directory.

A successful batch also writes the per-resource media inventory under
`reports/` and includes its counts in the batch summary. To inspect an
existing portable catalogue and verify its files again, run

```powershell
python -B -m scummbucket.asset_media inventory (Join-Path $batch 'portable/catalogue.json')
```

The inventory reports whether each resource has a supported media link,
has only audio evidence or other links, or has no links. The supported
links counted here are PNGs for rooms, objects and fonts, scene ZIPs for
costumes, and WAVs for sounds. Scripts are tracked as metadata. A verified
link establishes file integrity for that resource. Completeness across all
states, animation tracks and audio renditions requires further checks.

Costume records list each archive animation and facing pair, its archive
and cold-start statuses, and the scene roles that reference that pair.
An empty scene-role list identifies a selection absent from the supplied
scenes. A scene can represent a selection for only part of its playback.

Sound records list each native rendition by tag and source SHA-256.
The inventory matches audio evidence to that rendition and checks its
WAV role and hash against the linked files. Each rendition is reported
as `verified_wav`, `evidence_only` or `missing`.

### Media gap summary

The batch and standalone inventory summarize drawable costume selections
with and without scenes, empty slots, failed decodes, and entries whose
drawable playback remains unestablished. Drawability can be established
by direct poses, a drawable cold start, or a decoded long cycle with
drawable cursors. Audio counts are grouped by native tag and WAV status.

A current read-only DOS VGA metadata sweep identified 3,205 drawable
costume selections. Its catalogue contained no scene links. The same
sweep found 409 native sound renditions: 194 ADL, 142 ROL, 65 SPK and eight
SBL. A separate existing portable package verified evidence for two ADL
and one ROL rendition, with no WAVs in that package.

The scene compiler can package explicitly authored costume selections,
including long cursor timelines. Bulk recipe generation and per-selection
playback validation remain open. The Sound Blaster path can verify WAV
samples directly against native PCM. Sequenced renditions need
hardware-specific capture and verification before they count as WAV coverage.

To include a supplied Sound Blaster WAV, repeat `--soundblaster SOUND_ID WAV`
for each sound you want checked.

```powershell
python -B -m scummbucket batch $archive --output-dir $batch --soundblaster 11 $wav
```

The batch verifies WAV format, sample count and every PCM byte against the
archive before publishing the sound links. Failed checks are reported by
sound ID. To retry a failed WAV, correct the input and rerun with
`--resume` and the same set of sound IDs. Use a new output directory to
change the selected IDs or replace a verified output.

A read-only check of existing local files verified WAVs against all
eight sampled DOS VGA renditions, for sounds 11, 13, 25, 26, 63, 70, 71 and
72. The combined batch and its resume path were exercised with synthetic
media.

Repeat `--audio-capture DIR` to include existing native WAV and trace-only
captures. Each directory must contain its capture manifest and console
log, plus the WAV for a sampled capture.

```powershell
python -B -m scummbucket batch $archive --output-dir $batch --audio-capture $wavCapture --audio-capture $traceCapture
```

The batch reports each directory separately and counts verified WAV
captures, trace-only captures and failures. Identical links from copied
captures appear once in the portable catalogue. Fix failed inputs and
rerun with `--resume` using the same capture directories. Use a fresh
output directory to change the capture list or replace a verified capture.

### Cold-start control for actor timelines

Timeline verification now scores two predictions against the same
cursor observations. One carries the previous selections forward.
The other starts each selection with clear limb state. Both use the
recorded selections and advances, and both start without using the
observed cursors as inputs.

The Room 12 actor 8 trace matched both predictions on all 68 samples.
Its partial animation omits limb 2, which the previous selection had
already cleared. The Room 9 actor 10 trace also matched both on all
77 samples. Neither native trace distinguishes the models. The
synthetic control does: the persistent prediction matches all samples,
while the cold prediction loses a retained limb at the selection and
subsequent advance. A native trace with a previously active omitted
limb is still needed.

### Native retained-limb control

A headless Room 5 probe loaded the existing Room 7 save, forced room
entry, and triggered local script 201 as needed. For actor 12, costume
32, facing 180, the trace recorded four selections and 306 samples.
Persistent replay matched every cursor and one-shot flag. Resetting
at each selection produced 590 mismatches, all on limbs 0 and 1.
Both limbs were active after animation 1 and remained active through
animations 4 and 5, which did not initialize them from empty state.
The first cold mismatch was at sample 11, where the cold predictor
returned 65,535 and the runtime cursor was 0.

This verifies retained limb state on the forced native script path.
The selected 32-second capture reached animation 5. It leaves later
selections and the original gameplay trigger unverified.

### Largo's Woodtick costume

A headless probe forced Room 7 entry from a local save and invoked
local script 203 when needed. Actor 6 used costume 16 throughout
319 samples and 14 selections. Resetting state at each selection
produced 322 cursor mismatches. The most common was limb 1 becoming
inactive in the cold prediction during animations 4 and 5 while
runtime retained drawable cursor 0. Limb 2 also retained drawable
one-shot state after animation 7. The cursor checks explain how a
cold-start panorama can omit parts of the costume.

Persistent replay reduced the count to 18 mismatches, all on limb 3.
The first divergence followed the change from facing 180 to 90:
the predictor retained cursor 2, and runtime had cursor 1. The local
ScummVM source shows that a facing change can reselect each limb's
recorded animation independently. The capture contract currently
records animation selections and advances. Explicit direction events,
the original gameplay trigger and final composited pixels remain open.

A follow-up probe records explicit direction events. The predictor
keeps each limb's last authored animation and reselects that limb at
the new facing. It matched all 320 cursor snapshots, including three
direction events. Removing those three rows from the same capture
reproduced the 18 persistent-replay mismatches. The cold-start
control still showed 322 cursor mismatches with direction events.
The probe used forced room entry. Composited pixel validation is open.

The post-turn pixel probe centered the diagnostic camera on Largo
without moving the player. For one visible animation 4 draw facing
90 degrees, the native draw changed 490 pixels in the 320 × 144
indexed viewport. In-memory replay using the captured draw inputs,
including the prior composite and depth mask, matched all 46,080
pixels immediately after the actor draw. A cold animation selection
left 368 pixels different. This checks the actor's contribution to
the indexed composite. Later draw passes and the presented frame
remain outside this comparison.

### Room 7 final indexed viewport

An in-memory replay of the existing cross-room capture checked all 228
Room 7 viewports after the engine draw passes. It started each frame
from the captured back buffer and applied the observed draw order,
palette overrides, scaling and depth masks. The replay matched 170
frames exactly. The 58 other frames had 15,718 differing pixels across
10,506,240 compared. The capture does not contain Largo's draw.

For 51 of the differing frames, no actor draw was recorded. All 13,723
differences in those frames matched pixels at the same world positions
in the preceding engine viewport. This identifies retained screen
state as an input to replay. Seven frames with one actor draw still
need dirty-region and retained-state analysis.

The final engine viewport matched the corresponding indexed viewport
in the backend surface on all 228 frames, including the frames where
fresh replay diverged. This check covers the 320 × 144 room viewport
and leaves the interface, cursor, and RGB presentation outside scope.

For frames 41–47, the trace records only actor 11 redrawing. Each
fresh redraw differed at 285 pixels. All 285 pixels on every frame
match actor 1's draw from frame 40 at the same room coordinates,
including their palette indices. The difference region moves eight
screen pixels as the camera scrolls eight pixels in the opposite
direction. The last frame keeps the same region when scrolling stops.
This accounts for all 1,995 differences in the seven frames.

The engine restores background strips based on graphics usage bits
and actor redraw or reset flags. The existing captures identify pixels
that survived those passes. They do not record the exact strip and
row intervals the engine restored.

### Ordered viewport restores

The prepared native capture build now has an optional source patch
that records strip restores and rectangular restores in draw order.
The verifier carries its own previous viewport forward, applies
recorded restores from the captured background, and composites actor
draws using the captured masks and draw inputs. Reference front
buffers are used only for scoring.

```powershell
python -B -m scummbucket.viewport_trace $archive $capture --room 7
```

A new headless Room 7 run matched all 515 viewports, with 8,755
recorded restores and zero differing pixels. Every frame redrew
multiple actors at a fixed camera position. A synthetic regression
exercises scrolling and clipped restore validation. The earlier
228-frame capture has no restore records, and a native scrolled
replay with omitted actor draws remains open.

A follow-up headless run forced two walks in Room 7 and recorded
271 viewports, including 58 camera changes and four frames that
omitted an actor drawn on the preceding frame. Stateful replay matched
every indexed pixel using 1,006 recorded restores. The same trace
with the verifier's `--fresh-viewport` control matched only 114
frames and differed at 42,441 pixels. Walk commands were injected
for this probe. It separately verifies scrolling and retained
draws with the new trace format.

### Full Room 7 viewport with Largo

A headless probe loaded the Room 7 save, invoked local script 203
after the room had initialized, and followed Largo with the diagnostic
camera. Stateful replay matched all 132 final indexed engine
viewports. Largo was drawn within the viewport on 116 frames,
including 103 after the last recorded turn. The separate actor
timeline matched all 133 cursor samples across three turns.

The verifier now also compares the engine viewport to the indexed
backend surface. The backend matched on 40 of 132 frames. The first
difference was frame 35, with 27,119 differing indices. This check
reports backend differences separately from the engine replay verdict.
The backend discrepancy and RGB presentation require separate checks.

### Room 7 backend copy and diagnostic camera order

From frame 34 to 35, the virtual viewport origin advanced from 400
to 408 while the reported camera center stayed at 571. Over the
shared 312 columns, the new engine viewport exactly matched the
previous backend viewport shifted eight pixels. The engine selects
a full viewport blit when the camera center changes. The probe had
set the camera target after the engine updated its strip origin,
allowing the full-blit check to miss that shift.

A second probe set a strip-aligned target before the camera update
and cleared the existing follow movement. Engine replay again
matched all 132 frames. Backend differences fell from 983,250 to
152,805 pixels. Every remaining difference was in rows 1–10 and
used backend index 0 or 10. The engine composites its text layer
during the backend copy. The residual is consistent with a text
overlay and still needs verification against the actual text plane.

### Text-plane composition

The capture writer can append the indexed text plane with
`instrument_viewport_restores.py --text-plane`. The verifier
composites it over the replayed room viewport, treating index 253
as transparent. In the corrected-camera Largo capture, all 131
engine viewports matched. Compositing the captured text plane
accounted for all 152,805 differences against the indexed backend.
All 131 composited viewports matched the backend exactly. The check
uses captured text pixels and covers the room viewport through the
indexed backend copy. Font rasterization and RGB presentation are
separate checks.

### RGB565 presentation

The one-to-one 320 × 200 software-renderer readback uses an RGB565
texture. The verifier maps the indexed backend through the captured
palette, packs RGB565, and uploads that texture to an independent SDL
software renderer for RGB24 readback.

```powershell
python -B tools/verify_sdl_rgb.py $capture --sdl-dll $sdlDll
```

The capture pairs each indexed snapshot with one SDL readback by
sequence ID, with a measured lag of 1–50 ms. Of 131 pairs, 115 matched
exactly. The other 16 each differed at 24 pixels in the same screen
rectangle from (97, 49) through (111, 63). The rectangle is consistent
with the software cursor. The cursor draw needs separate evidence.

The SDL probe can be built with the optional `--cursor-control`
source patch. A `no-cursor.enabled` file in the capture directory
suppresses the software cursor draw for that run. The same binary
was used for both captures. With the cursor enabled, 17 of 132
frames differed by 24 pixels each in the same 15 × 15 rectangle.
With the cursor suppressed, all 132 RGB frames matched exactly.
Indexed viewport and text-composite comparisons matched all frames
in both runs.

### Native inventory ownership and icon selection

A metadata-only Room 7 probe ran local script 203 from an existing
save. All eight pickups, objects 49–56, changed owner from 0 to
player actor 1. After each pickup, the inventory script replaced a
placeholder in the next verb slot, from 200 through 207. The first
pickup replaced placeholder 956 with icon object 990 from room 94.
The bitmap draw completed at 40 × 24 pixels. The other seven
pickups also selected and drew separate room 94 icon objects.

The probe executes the native inventory update and records the
selected art resource and draw geometry. The initial script
invocation was forced. Icon pixel fidelity and the original
gameplay trigger remain separate acceptance checks.

### Inventory icon pixel validation

The optional inventory probe sampled the indexed rectangle before
and after the native draw of Room 94 object 990 in Room 7. The
decoder's IM01 state matched all 960 pixels of the 40 × 24 draw at
screen position (160, 152). The draw changed 836 pixels from the
prior rectangle. This icon is opaque. Using the source room or
runtime room transparency index produced the same result, so this
sample does not distinguish transparency behavior.

### Inventory icon transparency control

All 140 decoded Room 94 IM01 images use opaque strip codecs. To
distinguish the transparency rules, a local diagnostic build
substituted a Room 9 image with transparent-capable strips into
the first Room 7 inventory slot. The native verb renderer handled
the draw. The substitution was only used for the probe.

The source room uses transparency index 13 and the display room
uses index 191. Predicting with source index 13 kept 128 pixels
from the preceding draw and produced 128 mismatches. Predicting
with display index 191 matched all 768 indexed pixels. For this
cross-room verb draw, transparency follows the display room.

A scene object can specify `source_room` to read its image from
another room, as for an inventory icon. The compiler uses the
display room's palette and transparency index and records the
source room in the sequence provenance. Standalone object export
uses the source room's palette and transparency. A synthetic
archive verifies both paths with different transparency indices
and different colors for the same palette slot.

### Costume 129 resource boundary recheck

A fresh archive audit reproduced the truncation for animations 1, 2
and 3 at all four facings. Every failure reaches limb 0, cursor 0,
at the same offset in the 169-byte costume. The next archive bytes
belong to the independently indexed charset 8 resource. There is
no remaining COST payload from which to obtain the fourth pixel.
A synthetic archive regression now checks that an adjacent resource
cannot extend a truncated cel. The twelve directions remain
unsupported for bounded decode.

### Full-period costume cursor verification

A fresh archive read stepped each of the eleven long selections
through its first joint wrap and two additional ticks. The first
return to the initial raw cursor tuple matched the predicted period
for every selection. The smallest period was 2,508 ticks and the
largest was 572,880. The on-demand evaluator also matched the raw
and drawable cursors at each wrap boundary and at intermediate
checkpoints. These are decoder comparisons using native archive
inputs. A synthetic portable scene now checks final pixel equality
on both sides of consecutive full-period wraps.

### Blind room candidate

The room check ranked catalogue candidates by SHA-256 of the seed
`m4-blind-room-2026-12-02` and the room key, joined by a slash.
Eligibility required a background depth plane, object image records
and palette-cycle declarations. Rooms 4, 5, 7, 9, 12, 14, 20, 23,
85 and 94 were excluded because they were already used in targeted
checks or diagnostics. Room 81 ranked first of 13 candidates.

A fresh in-memory decode verified the 320 × 144 background, one
background depth plane, three object image states and their three
masks. The hashes matched the earlier catalogue. Seven palette
cycles produced 276 rotations across 96 explicit updates. A
separate deque-based reference matched all palette entries and
cycle counters after each update. Freezing the palette changed up
to 522 background pixels relative to the rotating prediction.
The check establishes reproducible archive decoding and palette
arithmetic. An independent original-engine capture is still needed
to complete native room acceptance.

### Native Room 81 reference

A headless ScummVM probe entered the seeded Room 81 from a local
save and captured 97 engine updates. The runtime back buffer
includes room object 780. Compositing its observed state at its
archive-authored position matched all 4,469,760 indexed pixels.

Starting each palette step from the captured pre-update palette
and counters, the predictor matched every post-cycle RGB channel
and counter across all 97 updates, including 81 rotations. The
first captured palette already differed from the archive palette
in 65 channels. Subsequent pre-cycle palettes matched the prior
prediction. The comparison verifies the cycle update and the
observed object composition. Room-entry palette initialization
and independent prediction of object state remain open.

### Room 81 entry palette

A second forced-entry probe recorded the outgoing palette, the
palette immediately after the native room load, and subsequent
palette writes. The v5 loader preserved 18 outgoing slots whose
Room 81 entries had all three channels at least 252. Those slots
account for 54 of the 65 channel differences. Four writes to
indices 2, 3, 1 and 6 account for the other 11.

Loading the archive palette with the observed outgoing state and
applying the four writes reproduced all 768 channels of the first
pre-cycle palette in both captures. The script conditions that
trigger the four writes remain to be verified.

A run with opcode tracing located all four writes in global script 6.
Its entry branch tests `VAR_VIDEOMODE == 19`. On that branch, the
RGB operands come from variables 469–480, in groups of three,
for palette slots 2, 3, 1 and 6. The alternate branch writes
literal colors to the same slots. The native opcode offsets matched
the archive disassembly after accounting for the script header and
the already fetched opcode. The observed values depend on the
incoming script state. Their earlier assignments remain open.

Boot script 1 calls global script 36 at body offset 0x0888.
Script 36 initializes variables 469–480 with constants. The
twelve values decoded from its instructions match the RGB operands
observed in global script 6 on Room 81 entry. The capture resumed
from a save and did not run script 36 again before those writes.
The engine serializes global variables and restores them on load,
which accounts for the values being available on this path.

### Blind actor cursor check

The seeded actor check ranked eligible local scripts with static
actor, costume and initialization-animation operands. It selected
Room 59 script 201, actor 11, costume 49 and animation 11. The
costume audit found 16 drawable directional slots and 32 empty slots.

A forced-entry headless native probe matched all 95 limb-cursor
samples at facing 180. The initial verifier run lost one advance
record because a music message followed its terminator on the same
line. The parser now accepts the terminated record and a synthetic
regression covers that case. This check verifies the selected native
animation's cursor playback. Transparent animation export and
the original gameplay trigger remain open.

### Blind inventory art selection

The seeded check ranked catalogue items with verified pickup
instructions in room scripts and selected Room 48 object 514.
A forced Room 39 entry invoked local script 210. The native trace
recorded the pickup transferring ownership from 15 to player 1.
Inventory slot 200 then replaced placeholder 956 with Room 94
object 921 and drew it at 40 × 24 pixels. The corresponding IM01
state decoded in memory at the same size, with 960 opaque pixels.
This verifies the selected inventory resource and draw geometry.
The original gameplay trigger and pixel comparison for this icon
remain open.

### Blind musical cue hardware selection

The seeded check ranked 18 cues with ADL, ROL and SPK renditions
and no prior local hardware-tagged capture. Sound 202 ranked
first. The native AdLib, Roland MT-32 and PC Speaker probes each
selected its corresponding archive rendition. All three observed
the authored forward jump on track 0 from the event at tick 120
to tick 1,920. The logged playback cursor was at tick 118 or 119
at dispatch, consistent with the parser updating its cursor after
the callback. All three advanced through a 12-second trace budget.
These probes verify rendition selection and the initial jump.
Full loops, conditional routes and WAV coverage remain open.

### Blind font glyph rendering

The check ranked linked DCHR entries containing the ten-character
phrase `Room light` by SHA-256 of
`m4-blind-font-2026-12-03/font:<id>`. Font 4 was excluded because it
was sampled earlier. Font 3 ranked first among the seven eligible
entries. The archive prediction and ScummVM's classic glyph renderer
used identity color slots on a zero-filled 128 × 40 indexed surface.
The probe read bearings from the native charset resource and used
the engine's character widths to advance the pen.

Both paths agreed on the 8-pixel font height, 53-pixel total advance,
108 nonzero pixels, and whole-surface FNV-1a checksum `93f62f51`.
This covers the selected one-bit font's glyphs, slot transparency and
placement for the phrase. Script-driven text placement and runtime
palette mapping are outside this check.

### Blind Room 28 composite check

The selection ranked 42 previously untested 320 × 144 opaque rooms with
at least one decoded object state by SHA-256 of
`m4-blind-composite-2026-12-03/room:<id>`. Room 28 ranked first after
excluding rooms already used in targeted checks, including Room 48
from the inventory check.

A forced entry from a local save drew object 266 in state 1 and actor 10
in costume 56, animation 7, at full scale on depth plane zero. The
archive background and object matched all 144 native back-buffer row
checksums. The first viewport differed from the back buffer on 29
rows. Compositing the archive costume with the captured actor position,
facing, limb cursors and color overrides changed 608 pixels and resolved
the first divergence.

All 32 main-viewport frames matched the native final indexed checksum
over 46,080 samples per frame. Applying the captured palette for each
frame also matched all 32 RGB checksums, including 17 distinct RGB
results. The first native palette differed from the archive palette in
35 channels. The text plane was empty throughout this sample. This
check verifies compositing with observed runtime inputs. Independent
prediction of room entry, the palette timeline and draw state remains
open for this scene.

### Room 28 entry palette reconstruction

The predictor merged the Room 28 CLUT with eight high-white slots
inherited from the outgoing room's palette. That accounted for 24 of
the 35 channel differences at entry. Native instrumentation traced
the remaining 11 channels to four writes to slots 2, 3, 1 and 6.
The same video-mode-19 branch of global script 6 observed in Room 81
made the writes. The RGB operands match the constants assigned by
boot script 36 to variables 469–480. The predictor decoded those
operands from the archive and applied them to the merged palette.

The nine counters started at zero, and both timer variables were
6 on all 32 updates. With archive cycle definitions, this entry
state and the measured timers, the predictor matched all pre-cycle
and post-cycle palettes and counters, including 36 rotations. It
also matched all 32 final RGB viewport checksums in both native
runs using the previously verified indexed composition. The outgoing
palette and actor draw state came from the runtime. Every reference
palette from Room 28 served only as a comparison.
