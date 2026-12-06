# C9 generalization and fidelity checkpoint

This pass starts from local checkpoint `b002ef9`. The audit uses the two
DOS portable catalogues, the original archive members and the native C6
pose audits. The private `held-out-selection.json` was written before the
changes. Its seed ranks scoped assets by SHA-256 within each stratum and
excludes known controls, including Guybrush and Largo initializer recipes,
the reported palette IDs, and the opening, Woodtick and Campfire cues. Empty
strata and unsuccessful examples remain in the report.

## Costume and action inventory

| Measure | MI1 DOS VGA floppy | MI2 DOS VGA |
| --- | ---: | ---: |
| Linked costumes | 120 | 162 |
| Declared selections | 4,667 | 7,193 |
| Drawable cold-start selections audited | 1,887 | 3,198 |
| Packaged selections available in Workbench | 1,887 | 3,205 |
| Extra verified initialization variants | 5 | 2 |
| Static | 846 | 1,386 |
| Repeating or intro then cycle | 593 | 948 |
| Changing then hold | 448 | 864 |
| Non-drawable cold starts | 317 | 257 |
| Empty selections | 2,463 | 3,719 |
| Decode failures | 0 | 12 |
| Visual analysis bounded | 0 | 7 |

The current UI exposes the seven bounded MI2 packages with provisional
visual analysis. It exposes all audited drawable cold-start selections.
The two native audits count 1,041 and 1,812 visually changing selections.
Packaged cold starts preserve source selections. Existing initialization
recipes add separate variants and do not replace cold-start records.
Bounded Workbench previews follow the decoded structural cursor period
beyond the old six-second package boundary. Complete visual samples still
determine shorter visible periods and genuine terminal holds.

ScummVM DOS v4/v5 actor defaults use initialization 1, walking 2, standing
3, talk start 4 and talk stop 5. The Workbench offers those labels as
engine-default candidates only for existing directional previews of
eligible character records. Partial and component records remain outside
that inference. Personal labels and evidence-backed assignments retain
precedence. The current portable catalogues expose walking candidate labels
on 25 MI1 and 33 MI2 costumes, and talking candidate labels on 24 and 50.
These are discovery denominators. Original scripts may assign other
actions. The frozen character samples include unsupported default actions.
For example, MI2 costume 157 supplies selections 1 and 6 only. The private
screenshot and callback show selection 6 as a static pose after authored
initialization.

An exploratory candidate check after implementation exercised slots 2, 3 and
4 through Workbench on MI1 costumes 27 and 105 and MI2 costumes 105 and 17.
The standing candidates held static poses and the four talking candidates
repeated. Three walking candidates repeated. MI2 costume 105 changed then
held. This is evidence about the decoded selections and a reason to keep
the engine-default label provisional. Seeding with slot 1 changed six of
the twelve first rendered poses. These examples supplement the frozen
sample without replacing it.

**Preview initialization** replays a chosen standalone selection in the
same direction for a chosen number of ticks before selecting the target.
This is an authored experiment in Explore. It does not establish the
actor's in-game initialization sequence or alter the source package.

## Audio inventory

| Measure | MI1 | MI2 |
| --- | ---: | ---: |
| Catalogue sound records | 124 | 199 |
| Located resources | 109 | 199 |
| Located AdLib renditions | 90 | 194 |
| Located Roland renditions | 19 | 142 |
| Located PC Speaker renditions | 90 | 65 |
| Located Sound Blaster renditions | 0 | 8 |
| Resources with verified non-silent packaged PCM | 108 | 198 |
| Packaged WAV references checked | 189 | 407 |

The present MI2 native parser found 401 MIDI renditions across 196
resources, plus eight PCM renditions. The earlier 195-resource and
336-rendition totals were not reproduced by the current archive-wide parser.
There are 254 MI2 directory slots, including 55 empty slots. Fifteen MI1
catalogue sound slots are unresolved. None of the MIDI counts establishes
the number of unique compositions or proves standalone playback.

All 596 packaged WAV references were opened and contained non-silent PCM.
This is file evidence. It does not verify original cue boundaries, trigger
requirements or audible device output. The per-record reports retain cue
classification, native tags, parse dispositions and packaged playback
roles. Trigger requirements remain unknown where the native or runtime
evidence does not establish them.

The **Synthesized audio candidates** filter finds unlabelled resources by
native rendition. Audio Studio now accepts either DOS edition with an
appropriate renderer. All eight frozen audio samples produced WAVs through
the same Workbench render function. They include MI1 IDs 24, 41 and 69,
MI2 IDs 179, 24 and 41, and sampled MI2 IDs 72 and 25. Windows accepted
playback requests for the rendered WAVs. Audible listening was unavailable.
Standalone success does not establish that an unidentified cue is music.

## Palette provenance and held-out visuals

All 120 MI1 costumes with media and 161 of 162 MI2 costumes have a room 7
CLUT in the portable packages. Storage room and runtime room are separate
evidence. Explore labels the packaged CLUT provisional and accepts any
supported physical room CLUT from a source whose archive fingerprints
match the active library. Costume-local mappings, geometry and alpha
continue through the existing decoder. The override applies in Explore
and leaves scene composition using its packaged palette context.

For the reported MI2 costumes, changing the CLUT from room 7 to the
recorded storage room changed frame-zero RGB on 109 pixels for 149
(room 87), 743 for 52 (room 34), and 525 for 53 (room 34). Alpha stayed
identical in each test. These results establish context sensitivity.
The correct runtime palette, actor-specific overrides and time-dependent
palette writes remain unverified for those actors.

The frozen visual retest covered 12 distinct held-out costumes, two MI2
multi-state objects, and MI2 Rooms 22 and 109. It exercised Workbench
costume callbacks, the palette chooser, image-state decoding, and the
general archive palette renderer. The two rooms yielded 25 and 32 distinct
samples. The two object fixtures decoded separate stored states. Their
runtime ordering and timing remain open. MI1's held-out multi-state and
palette-room strata were empty under the locked portable-catalogue query.
Reference files and generated PNGs, GIFs and WAVs remain under FIXTURE.

## Acceptance limits

This checkpoint supports private testing of the broader selection and
audition workflows. It has no complete original script assignment census,
in-game RGB capture for the tested costumes, exhaustive standalone audio
render census, or native timing verification for the engine-default action
candidates. The private reports retain denominators and source identities
for each costume selection and sound resource. Keep the held-out selection
fixed when extending verification.
