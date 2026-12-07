# Feature register

One row per research finding or capability, as the project instructions require. Started on
7 December 2026 with the object-state evidence work; earlier findings are still tracked in
`docs/research/C9_PRODUCT_REGISTER.md` and the research notes and have not been migrated.

| Capability | Evidence | Level | Engine | Workbench | Deferred / notes |
| --- | --- | --- | --- | --- | --- |
| Object operations (setState, drawObject incl. setXY/setImage, setClass, setOwnerOf, pickupObject) at descumm-verified instruction starts, v4 and v5 | [OBJECT_STATE_EVIDENCE_20261207](research/OBJECT_STATE_EVIDENCE_20261207.md) | ENGINE-SOURCE BACKED opcodes; SCRIPT-STATIC ALIGNED rows | Implemented (`script_relationships.object_events`) | Not applicable (feeds the rows below) | — |
| Timing between state changes (breakHere, delay, delayVariable, wait) | same | ENGINE-SOURCE BACKED units; breakHere length RUNTIME OBSERVED (Room 7 only); waits AUTHORED | Implemented | Exposed in sequence descriptions | Frame length outside Room 7 unverified |
| `object-states` evidence file for both games | same | as above | Implemented (`object_states`, CLI) | Loaded from the settings folder | — |
| "As entered (script-backed)" kit arrangement | same | SCRIPT-STATIC ALIGNED + ARCHIVE DECODED initial states | Implemented | Exposed (Room layers…) | Global scripts started from ENCD not followed |
| Suggested state sequences as Create keyframes | same | SCRIPT-STATIC ALIGNED order; timing as above | Implemented | Exposed (opt-in checkbox) | — |
| Counted-loop / computed-object animation (e.g. MI1 Scumm Bar pirates, MI2 Room 34 object 358 states 2–15) | same | UNKNOWN | Not implemented | Not exposed | Deferred: needs a bounded loop recogniser; owner agreement pending |
| Runtime confirmation of object states (e.g. MI2 Room 13 door) | same | BLOCKED | Not implemented | Not exposed | No capture logs object state or covers Room 13 |
| MI1 MT-32 `RO` music → standard MIDI with durations | [MI1_AUDIO_EVIDENCE_20261207](research/MI1_AUDIO_EVIDENCE_20261207.md) | ENGINE-SOURCE BACKED (MidiParser_RO) | Implemented (`mi1_music.ro_midi`, `music-labels`) | Exposed (MIDI preview) | Instruments are General MIDI, not MT-32 |
| MI1 AdLib `AD` music → note sequences and MIDI | same | ENGINE-SOURCE BACKED (convertADResource) | Implemented (`mi1_music.ad_midi`) | Exposed, labelled "approximation" | OPL instruments not reproduced; AD effects (ASFX path) not decoded |
| MI1 AdLib/MT-32 pairing by sound card (global script 1) | same | SCRIPT-STATIC ALIGNED | Implemented (`object_states.soundcard_tables`) | Exposed in sound descriptions and tags | No runtime confirmation |
| MI1 AdLib vs MT-32 note comparison per pair | same | ENGINE-SOURCE BACKED decoding; comparison method AUTHORED (60 ms, 0.9–1.1 stretch) | Implemented (`mi1_music.compare_notes`) | Exposed (tags "notes agree" / "notes partly agree" / "arrangement differs") | — |
| Sound operations (startSound, stopSound, startMusic, stopMusic) at descumm-verified starts, v4 and v5 | same | ENGINE-SOURCE BACKED opcodes; SCRIPT-STATIC ALIGNED rows | Implemented (`object_events`, `object_states.sound_evidence`) | Exposed for MI1 (where-played rooms, effect roles) | MI2 labels still use their own pass; costume sound commands not checked |
| MI1 Special Edition music names | same | UNKNOWN | Not implemented | Not exposed | Blocked: no MI1 Special Edition files under FIXTURE |
| Catalogue bounded-prefix recovery for v4 sounds (MI1 sound 110) | same | ARCHIVE DECODED (recovery recorded per rendition and in `coverage.sound_recoveries`) | Implemented (`room_delivery.catalogue_renditions`, import /6) | Exposed (sound 110 renditions and description) | Only complete leading chunks are kept |
