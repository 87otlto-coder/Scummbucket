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
