# C2 — MI1 visual-review checkpoint

Status: selection-level visual review started; not complete classification.

## Input and evidence

- Private original MI1 DOS VGA floppy ZIP SHA-256: `8eccc094ed123c0015185bde6e2ba8b3e2d5f76ce711f1b18313c0fb0ab319b7`.
- Prior independent audit SHA-256: `3cb98647b0351642e6b57e4749b4762672323aaca3887cfc5b5e172429cde360`.
- Private review pack: `MI1_C2_visual_review.zip`, SHA-256 `45e8a5adfc8291b8e1051af422bcd53130435d32732e71bdb91859c167c9ee7b`.
- Preview CLUT: Room 7, SHA-256 `2c8f214d3014823161bf73ab2961d6a29f2dbc2e7ad4b7ce370e167247a1ad82`. This shared preview palette is not evidence of original room-specific colors.
- All 120 located/previously opened costume payload hashes rechecked against the private archive. Archive hash unchanged after generation; ZIP CRC check passed.
- No original archive, extracted images or private review pack committed.

## Visual review coverage

The independent chat adapter reconstructs classic v4 cel data, selects cold-start limb cursor tracks, composites visible limbs in order with transparency and mirrored facing where applicable, and samples the joint cursor span. The sample ticks are 0, floor(span/3), floor(2*span/3), and span-1, deduplicated; if all samples are blank, search for the first visible pose. Intro and period counts were checked against the earlier independent inventory for each drawable selection.

| Measure | Count |
|---|---:|
| Opened costumes represented | 120 |
| Declared slots indexed | 4667 |
| Drawable selections represented | 1887 |
| Empty slots explicitly indexed | 2463 |
| No drawable cold-start selections explicitly indexed | 317 |
| Sampled poses | 4893 |
| Detailed pages | 214 |
| Overview pages | 5 |

Detailed pages contain up to 12 selections per costume and list animation, facing and sampled ticks. review-index.json links each drawable selection to its page and tile. Each overview uses a largest-visible sampled pose for navigation only; it is not a complete costume review.

**Limitations:** No unique-frame coverage or original timing is claimed. No initialized variants have been exercised. Color anomalies were visible in the Room 7 preview palette. The detailed pages are generated but not all visually inspected; the five overview sheets were visually reviewed. This adapter is separate from the new native manifest module. Local Git transport could not resolve github.com, so the complete native repository implementation was not executed in this chat. Windows CI run [#545](https://github.com/87otlto-coder/Scummbucket/actions/runs/47573970163) succeeded on checkpoint 20bd92c, but this is not a native private-fixture comparison.

## Initial selection-level visual candidates

All entries below are descriptive visual observations/candidates based on the overview sample and exact index locator. Do not promote a suggested identity, semantic category, original game role, group membership, or animation mechanism for an entire costume from these rows. Costume 1 retains its existing separately verified identity; Costume 57 retains its prior suggested cannon identity.

| Costume | Animation | Facing | Tick | Candidate label | Detailed page / tile |
|---:|---:|---:|---:|---|---|
| 1 | 12 | 0 | 0 | Guybrush (existing identity) | C001-04 / 9 |
| 5 | 6 | 180 | 0 | Black bird | C005-01 / 5 |
| 6 | 1 | 270 | 2 | Monkey-like creature | C006-01 / 1 |
| 31 | 2 | 270 | 0 | Gull-like bird | C031-01 / 5 |
| 34 | 2 | 270 | 2 | Three-headed monkey | C034-01 / 5 |
| 35 | 8 | 270 | 3 | Guybrush-like character | C035-03 / 5 |
| 44 | 12 | 270 | 4 | Guybrush-like sword-fighting pose | C044-03 / 8 |
| 48 | 3 | 270 | 1 | Flame | C048-01 / 5 |
| 49 | 1 | 180 | 0 | Sailing ship | C049-01 / 1 |
| 57 | 3 | 180 | 14 | Cannon | C057-01 / 5 |
| 59 | 5 | 270 | 0 | Cloud-like effect | C059-01 / 5 |
| 61 | 1 | 270 | 0 | Fish | C061-01 / 1 |
| 65 | 1 | 270 | 0 | Skull-and-crossbones flag | C065-01 / 1 |
| 83 | 6 | 180 | 1 | Guybrush-like close-up | C083-01 / 5 |
| 89 | 6 | 180 | 2 | WUMP text graphic | C089-01 / 2 |
| 92 | 2 | 0 | 5 | Guybrush-like character | C092-01 / 8 |
| 101 | 16 | 270 | 2 | Guybrush-like character holding a line | C101-02 / 11 |
| 120 | 8 | 270 | 0 | Door-like panel | C120-01 / 5 |

Costume 89's selection now has a readable visual text candidate: WUMP. It remains a costume sprite, not a font resource; purpose and runtime use remain unverified. Existing v1 and v2 semantic data are unchanged.

## Continuation

1. Preserve review pack privately under FIXTURE/OUTPUT. The index contains all 4,667 slots. Do not commit media.
2. Compare the native review-manifest module on Windows against the original private archive and independent audit. Record actual results.
3. Review individual detailed sheets in batches; distinguish named characters, variants, creatures, and noncharacter assets. Use source or runtime evidence only when necessary to disambiguate or reconstruct useful animations. Retain uncertain candidates.
4. Resolve preview palette context using archive storage-room or script/runtime evidence; do not equate storage with original usage. Keep the shared Room 7 palette explicitly labeled.
5. Where a selection lacks a standalone image or appears partial, investigate initialization only if useful for asset reconstruction. No arbitrary inherited-limb fixes.
6. C1 static Object 539 classification remains bounded; no catacomb puzzle work needed. C2 is underway, not complete.

## Guybrush group review — next checkpoint

The separate [metadata-only candidate register](MI1_C2_GUYBRUSH_CANDIDATES.json) covers 24 costumes: the existing verified Guybrush Costume 1 and 23 suggested variants. All 46 detailed pages for this batch were examined in half-size montages, representing 420 drawable cold-start selections and 1,216 sampled poses. The register also retains counts for the batch's 467 empty and 68 no-drawable standalone slots (955 total). Every example locator was checked against the private review index. These are sampled visual observations, not complete frame or initialization-variant review, and the original game palette and script-triggered actions are not verified.

The independent bounded archive scan rechecked the archive fingerprint and each of the 120 opened costume chunk hashes, decoded referenced cel runs within their chunk boundaries, and compared nontrivial cel signatures against verified Costume 1. A signature includes dimensions, column-major mapped palette indices and an independent transparent sentinel; exclude cels smaller than 5x5 or with fewer than 32 opaque pixels. Costume 1 contains 46 distinct signatures under this definition. Only Costume 92, selection slot 18 (animation 4, facing 180), matches: two mapped-index signatures, one local-slot-pattern signature when tested separately using first-appearance color canonicalization. There were no slot-scan errors. Exact cel reuse is supporting evidence only, and absence of exact reuse does not disprove visual group membership. This was an independent analysis, not a new native decoder or runtime validation.

Costume 101 already had suggested Guybrush group membership in the v1 overlay; it is not promoted to verified. The other suggested group records likewise do not modify the production v1 overlay or the C1 evidence register. Keep the candidate register distinct until an explicit integration/review step.

Next: review the remaining 96 costumes (168 detailed pages, 1,467 drawable selections), prioritizing named human characters and recurring NPC/creature groups, then scenery and special-purpose costumes. Establish descriptive candidates where names are ambiguous; use targeted script references only when needed. The native private-fixture comparison remains pending because local Git transport could not resolve github.com. Do not reopen Room 39 or conduct exhaustive puzzle research merely to label an asset.

## NPC and recurring character review

The [NPC candidate register](MI1_C2_NPC_CANDIDATES.json) records 38 additional costumes, each with a precise representative selection and sampled tick. For each, the independent chat adapter decoded the same pose using the shared Room 7 palette and the archive storage-room palette; all 38 storage palettes were structurally available. Storage palette selection is an alternative preview context, not proof of original in-game color or room usage. Several ghost-like sprites remain visually ambiguous under both palettes.

Of these 38, 18 received detailed review of all 31 sampled contact-sheet pages, representing 299 drawable standalone selections and 809 sampled poses. The remaining 20 received representative-pose comparison only; their 611 drawable selections and 58 pages must not be counted as detailed visual review. All labels and new group proposals remain suggested. The candidate groups include Meathook (2/69), Carla (25/45/70), Elaine (77/109), LeChuck-related assets (32/93/96/99/115/116) and the Scumm Bar cook (26/37). Costume 99 contains multiple visible characters in at least one selection, and must not be treated as a standalone actor. Costumes 96 and 115 include transformations/effects in sampled poses; these observations do not establish runtime sequencing. Names such as Stan and the Voodoo Lady are representative visual candidates only.

An independent bounded cel scan using the previously documented mapped-index signature method found zero shared nontrivial exact signatures in all 14 targeted cross-costume pairs. This does not establish or disprove character membership. The original archive fingerprint was verified unchanged. No production semantic overlay, decoder or game media changed.

Cumulative progress: 42 of 120 costumes have all their sampled detailed pages reviewed (77 of 214 pages, 719 of 1,887 drawable standalone selections and 2,025 of 4,893 sampled poses). 20 further costumes have received representative-pose comparison and still need detailed review. The earlier full overview pass is not counted as detailed review. Next: finish the 20 partially reviewed NPC costumes, then review the remaining 58 costumes in creature, scenery/effect, prop and special-purpose batches. Verify identity only where evidence warrants it, and retain unknown identities. Native private-fixture comparison and runtime initialization/palette limitations remain outstanding.

## Completion of first sampled review pass

[Remaining candidate register](MI1_C2_REMAINING_CANDIDATES.json) records the 20 completed NPC reviews and all 58 previously overview-only costumes. Review inspected 137 pages (58 NPC and 79 miscellaneous), covering 1,168 drawable cold-start selections and 2,868 sampled poses. The review ZIP CRC, archive and pack SHA-256, unique costume/slot identities, unique playable page/tile mappings, and page availability were checked. The cumulative sampled review covers all 120 opened costumes, 214 pages, 1,887 drawable selections and 4,893 sampled poses; the index explicitly retains 2,463 empty slots and 317 non-drawable cold starts. This is not complete classification or original runtime validation. Six unresolved directory entries still have no known selection count.

The remaining candidate register includes descriptive visual observations and exact indexed selection locators for each of the 58 new costumes. Unknown category remains null; no whole-costume verified identity is inferred. Costume 51 is ambiguous and should not be forced into a character class. Costumes 40 and 80 merit consideration as additional Guybrush-like candidates, not automatic group members. Costume 89 includes several comic-style sound-effect lettering graphics beyond WUMP. Static shape alternatives in ropes, clouds and panels are not evidence of actual playback; fireworks-like bursts, fire, birds, flags and fish are promising C3 candidates.

Next consolidate the three candidate registers, preserve scope and provenance, flag inconsistent/compound proposals, and obtain review of labels. Native private-fixture comparison, original color context, timing and initialization remain outstanding. No game media or production overlay changed.

## Consolidated C2 review dataset (2026-12-06)

[MI1_C2_CONSOLIDATED_REVIEW.json](MI1_C2_CONSOLIDATED_REVIEW.json) is the unified metadata-only research dataset, created in commit d04b8bba868b8a25bf61f8f88ce59390ca543f6a. It is deliberately separate from both the production v1 overlay and the experimental C1 v2 evidence graph. Each of the 120 opened costumes has one record, per-source observation provenance, a specific selection/page/tile example, sampled review counts, provisional browse hints, and explicit owner-review status. The six existing MI1 costume annotations are preserved verbatim in separate fields; no status is promoted.

The private review ZIP and source audit were reopened. SHA-256 fingerprints match, ZIP CRC passes, the 4,667 unique selection slot/status triples agree between the two indexes, and the 1,887 drawable page/tile pairs are unique and present. All 120 source candidate example locators (including supplied sample ticks and storage-room values) were compared to the private index with zero mismatches. Per-costume counts and locator tuples were cross-checked with canonical FNV32 values (3812553114 and 3560059587; not cryptographic hashes). The consolidated JSON was fetched back from GitHub and checked for unique IDs, count totals, preserved legacy annotations, group-index consistency, nonpromotion of visual claims and scope restrictions; all 13 checks passed. These are metadata integrity checks, not a new decoder or runtime validation.

| Provisional browse hint | Count |
|---|---:|
| Character / character-related | 62 |
| Creature | 11 |
| Environmental effect | 12 |
| Animated prop | 4 |
| Special-purpose sprite | 1 |
| Unclassified | 30 |

These are research browse hints, not verified whole-costume classifications. Twenty-three resources are flagged for compound/component review. Eight named group buckets are proposed: Guybrush, Meathook, Carla, Elaine, LeChuck, the Scumm Bar cook, Voodoo Lady and Stan. The sole existing verified group member is Costume 1; 26 candidate members and 14 related-asset candidates are suggested. Costumes 40 and 80 remain possible additional Guybrush variants, not assigned group members. Costume 99 is a related compound asset rather than a standalone LeChuck member; Costume 51 remains unclassified. The choice to distinguish member candidates from related assets is a conservative review decision, not an observed runtime relationship. All 119 non-anchor costumes still await owner review of the new research labels.

The 27 flagged ambient/effect/prop review priorities are a C3 queue, not a count of verified ambient animations. Begin with fire, birds, fish, flag and cannon; compare encoded cursor sequences and distinct rendered poses, preserve initialization gaps, and keep authored playback timing separate from original timing. Six unresolved directory entries, 317 non-drawable cold starts, contextual palettes, initialized variants and the native private-fixture comparison remain unresolved. C2 sampled review and consolidation are complete; formal C1/C2 acceptance and production integration are not claimed.
