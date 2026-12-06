# C1 — Asset Intelligence and Classification Architecture

**Status:** Research / architecture checkpoint  
**Date:** 2026-12-05  
**Repository:** https://github.com/87otlto-coder/Scummbucket  
**Branch:** `feature/c1-asset-intelligence`  
**Parent baseline:** `d950e3b49d0b2b39e2c7fd111b1fb3dd4dd9ea33` on `feature/m6-creative-workbench`  
**Related work:** Draft PR [#32](https://github.com/87otlto-coder/Scummbucket/pull/32), intentionally left open and unmerged.

This document is the durable handoff for C1. It defines the proposed model and the MI1-first research sequence. It is not a claim that the full catalogue has been classified, and it does not authorize a mass rewrite of existing annotations.

---

## 1. Mission

Build a reliable, evidence-backed understanding of what extracted resources represent and how they work together in the original games.

ScummBucket currently identifies and exports technical resources. The next step is to make those resources meaningfully discoverable:

- identify characters, creatures, props and special-purpose sprites;
- identify object roles in the environment;
- identify animation selections and mechanisms;
- assemble relationships between assets, rooms, scripts, palettes and audio;
- distinguish a complete environment from the individual resources stored in an archive;
- make the results useful in Explore and Create.

The user specifically wants classification to investigate objects that appear to form part of room animation or scenery, rather than treating every object as an unrelated standalone asset.

**Primary research target:** The Secret of Monkey Island, original DOS VGA floppy edition.  
**Secondary application:** Monkey Island 2, original DOS VGA.

ScummBucket remains an extraction, reconstruction and creative asset toolkit. It is not a general-purpose SCUMM interpreter.

## 2. Verified repository baseline

The following was inspected directly on the M6 branch at the parent checkpoint:

- `docs/PROJECT_INSTRUCTIONS.md`
- `docs/M5_IDENTIFICATION.md`
- `docs/M5_ASSET_CLASSIFICATION.md`
- `docs/M4_ASSET_COVERAGE.md`
- `docs/M6_WORKBENCH.md`
- `scummbucket/asset_semantics.py`
- `scummbucket/asset_library.py`
- `scummbucket/asset_catalogue.py`
- `scummbucket/scene_inventory.py`
- `scummbucket/workbench_assets.py`
- `scummbucket/curated_semantics.json`
- `tests/test_asset_library.py`

### Existing implementation

1. The technical catalogue has resource kinds `room`, `object`, `costume`, `font`, `script` and `sound`.
2. Stable asset identity is scoped by game, edition and existing catalogue key: `AssetId(game, edition, key)`.
3. Object keys are room-scoped; other resource keys use their resource kind and ID.
4. The catalogue stores technical metadata, source provenance, media references and a limited set of resource relationships. It must remain the authoritative technical inventory.
5. Semantic annotations are stored separately in `scummbucket-semantic-overlay/1`. The current six values are `character`, `creature`, `animated_prop`, `environmental_effect`, `special_purpose_sprite` and `unclassified`.
6. Character groups are optional and game/edition-scoped.
7. Workbench personal annotations are persisted separately in local settings. They must not be confused with source-backed catalogue facts.
8. Explore already has semantic categories, batch classification, directional animation labels, contact-sheet review and semantic overlay import/export.

The bundled semantic overlay currently has 17 records: 5 marked verified and 12 suggested. It contains 12 character classifications, one creature, one animated prop, one special-purpose sprite and two entries which default to unclassified because no explicit classification is supplied. This is a small curated seed, not representative whole-game coverage.

### Existing evidence discipline worth preserving

`scene_inventory.py` deliberately distinguishes an object linked by matching decoded `IMHD` / `CDHD` headers from resources merely stored in the same room bundle. Multiple `IMxx` image states are recorded as animation candidates, not as observed animation. Room-local scripts and costumes stored in a room bundle are contextual storage associations, not proof that the room uses or animates them.

That distinction is essential. Do not weaken it.

### Supplied MI1 archive identity check

The uploaded `monkey.zip` was checked during this C1 session. Its SHA-256 is `8eccc094ed123c0015185bde6e2ba8b3e2d5f76ce711f1b18313c0fb0ab319b7`, matching the M5 identification report exactly. The ZIP contains 12 entries and passes its CRC check. This confirms the same MI1 DOS VGA floppy source fingerprint used by M5; it does not itself provide new classification evidence. The archive remains private and outside Git.

### MI1 semantic seed coverage

A direct count of the bundled `curated_semantics.json` shows only six MI1 costume annotations against the 120-costume MI1 inventory: costumes 1, 2, 57, 75, 89 and 101. Costume 1 is verified; the other five are suggested. The other 114 MI1 costumes have no bundled semantic entry yet. The overlay also contains nine MI2 costume entries and two MI1 sound entries.

The two MI1 sound entries identify sounds 110 and 160 as the opening-credits theme, with verified boot-script evidence, but their semantic classification remains `unclassified`. This demonstrates that the v1 classification vocabulary is too costume-centric to describe the full catalogue. An asset can have a verified descriptive identity while lacking a suitable kind-specific role.

The current Costume 57 annotation is especially important: its evidence refers to animation 3 facing 180 only. It is a suggested cannon identity, not proof that every selection in costume 57 depicts a cannon or that the original game uses it as a cannon in a particular room. The v2 model must be able to scope this claim to the reviewed selection.

Costume 89 is described as a suggested text expression based on visual review. Do not equate a text-like costume sprite with a decoded font resource. The eventual Font Studio must distinguish bitmap fonts and glyph mappings from decorative or special-purpose sprites.

### MI1 inventory baseline

The M5 identification report records 83 room records, 170 global scripts, 376 local scripts, 83 entry scripts, 83 exit scripts, 120 costumes, four font resources and 939 object-code plus 939 object-image records. The first sound scan found 90 SO resources; recognition of direct Roland RO chunks raised the located sound count to 109.

The first graphics delivery emitted 81 room backgrounds, 606 object images and 593 object masks. Five object masks could not be decoded and must remain visible as failures. These counts measure different stages and must not be collapsed into one coverage denominator.

These are inventory and delivery facts, not a completed semantic classification.

### MI2 comparison baseline

The M4 coverage report records 162 costumes opened, 1,145 object records, 595 object records with separate images and 158 objects with multiple stored image states. The 158 are multi-state candidates, not 158 proven animations.

---

## 3. Core architectural decision: classify on multiple axes

A single classification string cannot describe an asset's identity, function, behavior and context.

For example, a room object may be:
- technically an `object` resource;
- functionally structural scenery;
- drawn in the foreground;
- interactive under a verb handler;
- one component of an assembled room configuration;
- visually affected by a palette cycle.

Calling it only an `animated_prop` would lose most of that information.

C1 therefore proposes six independent layers:

1. **Technical identity** — what the archive and catalogue actually contain.
2. **Semantic identity** — what the asset represents.
3. **Functional roles** — what purpose it serves in the game or scene.
4. **Behavior and animation** — how it changes, and what evidence establishes that behavior.
5. **Relationships** — how it connects to other resources and scene configurations.
6. **Evidence and provenance** — why each claim is believed.

User annotations remain a separate seventh layer. They are useful for personal organization but cannot silently upgrade an evidence status.

## 4. Taxonomy proposal

The taxonomy is deliberately extensible. A resource may have one primary semantic identity and several simultaneous functional roles.

### 4.1 Costume semantic identity

Retain the existing six values for compatibility:

| Value | Meaning |
|---|---|
| `character` | A person or game actor represented by the costume |
| `creature` | An animal, monster or other non-human living/animated entity |
| `animated_prop` | A non-character object represented as an animated entity |
| `environmental_effect` | A visual environmental phenomenon or effect |
| `special_purpose_sprite` | A cursor, text-like sprite, UI graphic or other special-purpose image |
| `unclassified` | Insufficient evidence to assign an identity |

A COST resource is a technical container, not proof that it represents a character. The whole costume must not be classified from one attractive cel or one animation selection.

Costume identity and character-group membership are separate claims. Two visually similar costumes are not automatically the same character or variant.

### 4.2 Object and scenery roles

Roles are multi-valued. An object may be both structural and interactive, or decorative and foregrounded.

| Role | Meaning |
|---|---|
| `structural_scenery` | Architecture or geometry required to construct the environment: walls, floors, platforms, paths, bridges, cave entrances |
| `decorative_scenery` | Environmental detail that contributes to appearance but is not structural |
| `foreground_scenery` | Scenery drawn in front of actors or other layers |
| `interactive_scenery` | A room component whose state or behavior responds to an interaction |
| `inventory_item` | An object demonstrably collectible, owned or carried |
| `navigation_object` | An exit, entrance, hotspot or other navigation-related component |
| `logic_only` | A nonvisual or invisible resource used for game logic |
| `room_variant_component` | A component used in one or more alternative room configurations |
| `environmental_animation_component` | A component that participates in a room-level environmental animation |
| `occlusion_or_mask_component` | A mask or depth component used to control visual overlap |

Do not force these roles into a single mutually exclusive dropdown. Preserve the technical object resource and attach one or more evidence-backed role claims.

### 4.3 Room and location concepts

Keep these concepts distinct:

- **Physical room:** the archive/runtime room resource.
- **Logical location:** a game location that may map to a physical room.
- **Room configuration:** a verified set of objects, positions, states, masks and other components for a logical location or observed state.
- **Room component:** an asset that contributes to a particular configuration.
- **Room transition:** an observed or script-supported transition between locations.

MI1 Room 58 is an important regression example: logical locations 201, 202 and 220 share physical room 58. Do not flatten these identities into one generic room label.

### 4.4 Behavior and animation mechanisms

Behavior is independent of semantic identity and object role. Candidate values include:

- `static`
- `object_state_change`
- `frame_sequence`
- `costume_animation`
- `palette_cycle`
- `script_controlled`
- `interaction_triggered`
- `conditional_visibility`
- `randomized`
- `scrolling_or_camera_dependent`
- `one_shot`
- `looping`
- `unknown`

These are not all mutually exclusive. A pump may be interactive, script-controlled and associated with a palette effect. A room may have a palette cycle while its objects remain static.

Store timing evidence separately. Possible timing origins include source-defined, runtime-observed, inferred, authored-for-preview and unknown. An authored preview cadence must never be presented as original game timing.

**Multiple image states do not prove animation.** They may be mutually exclusive puzzle states, alternate artwork, interaction results or layout variants. An animation claim needs evidence of ordering and behavior.

### 4.5 Audio and fonts

The same architecture must eventually cover sound and fonts without forcing them into costume terminology.

Potential sound roles include music, sound effect, ambience, speech and interface feedback. Music cue identity, hardware rendition and iMUSE control behavior should remain separate.

Font resources, glyphs, glyph metrics, text mappings and text-like costume sprites must remain distinct.

The user explicitly requires eventual **installable TTF/OTF export** in Font Studio. Preserve this as a roadmap requirement. Classic DOS resources are bitmap fonts: a TTF/OTF deliverable may require embedded bitmap glyphs or a vectorization step. The implementation must retain the original glyph bitmap and metrics, label the conversion method, and never claim that an approximate outline is the original native font. Evaluate actual target-application compatibility before choosing the export method.

---

## 5. Asset granularity

Classification must support more than one level of an asset.

### Costume resources

Support claims at:
- costume resource level;
- animation selection;
- facing/direction;
- initialization variant;
- relevant limb or cel where needed to explain an incomplete pose.

A classification based on animation 3 facing 180 must not automatically classify every other selection and direction as the same semantic subject.

### Objects

Support claims at:
- room-scoped object resource;
- individual image state;
- decoded mask plane;

For formats such as MI1 v4 that expose one bitmap per OI resource, model the decoded bitmap as an `image_of` child (for example `image:bitmap`). Reserve `image_state_of` for formats with distinct, source-backed alternate image states such as a verified IMxx set.
- relationship to a room configuration;
- participation in an animation or interaction group.

### Rooms

Support claims at:
- physical room;
- logical location;
- configuration;
- individual component relationship.

### Fonts and audio

Support claims at:
- font resource and individual glyph;
- sound resource and individual hardware rendition/cue where supported.

Subresource identities should be deterministic and scoped to their parent. They must not replace or mutate existing catalogue asset keys.

---

## 6. Relationship graph

The next model must describe how resources relate without confusing archive storage with runtime use.

Proposed relationship predicates:

| Predicate | Meaning |
|---|---|
| `stored_in` | A resource is physically stored in a room or archive bundle |
| `directory_resolves_to` | A directory entry resolves to a resource at a verified source offset |
| `image_state_of` | An image state belongs to an object |
| `image_of` | A single decoded image/bitmap payload belongs to an object when the source format does not encode alternate image states |
| `code_for` | Object code belongs to an object resource |
| `component_of` | A resource is part of a verified room/configuration composition |
| `alternative_to` | Two components/configurations are mutually exclusive alternatives |
| `animation_component_of` | A resource participates in an assembled animation |
| `controlled_by` | A script contains a verified static reference or control operand |
| `triggered_by` | A runtime-observed event triggers a state or animation |
| `actor_uses_costume` | A runtime or script-supported actor/costume association |
| `member_of_character_group` | A costume or selection belongs to a character identity group |
| `affected_by_palette` | A component is affected by a particular palette mechanism |
| `occludes` / `occluded_by` | A verified depth or mask relationship |
| `logical_location_maps_to` | A logical location maps to a physical room |
| `uses_sound` / `uses_font` | A verified asset dependency |

Every relationship has its own evidence and status. Do not infer `component_of` from `stored_in`. Do not infer `triggered_by` from an opcode-shaped byte pattern. Do not infer an animation group from adjacency or matching resource IDs.

Static script evidence can establish that an instruction and its operands exist. It does not by itself establish that the branch executes in a particular playthrough.

---

## 7. Evidence model

Evidence is attached to individual claims and relationships, not merely to the asset as a whole.

### 7.1 Evidence types

| Type | What it can establish |
|---|---|
| `archive_structure` | Resource tag, ID, boundaries, directory link, chunk structure and source bytes |
| `decoded_output` | Decoder output, dimensions, palette, alpha, mask or glyph data and output hash |
| `static_disassembly` | Verified instruction boundary, opcode, operands and source offsets |
| `source_code_reference` | A documented engine mechanism in a particular source revision |
| `runtime_trace` | Observed engine state, executed script, actor/object state, palette or timing |
| `reference_render` | Comparison with an identified native capture, including pixel/mask/frame checks |
| `visual_review` | Human inspection of a preview/contact sheet; useful for suggestions, not proof of runtime role |
| `owner_observation` | A specific observation supplied by the project owner |
| `derived_inference` | A reproducible conclusion derived from identified parent evidence and a documented rule |
| `legacy_text` | A v1 evidence string preserved verbatim during migration; it is not independently normalized or upgraded proof |

### 7.2 Claim status

Use a status per claim:

- **verified** — direct, reproducible evidence establishes this specific claim.
- **inferred** — the claim follows from explicit evidence and a documented inference; it has not been directly observed.
- **suggested** — a plausible visual or heuristic candidate awaiting confirmation.
- **unverified** — no adequate evidence has been collected.
- **rejected** — retained for audit because evidence contradicts the claim.

Keep the current v1 values readable. Map v1 `verified`, `suggested` and `unverified` without silently promoting any record.

### 7.3 Evidence rules

1. A verified claim must identify supporting evidence.
2. Archive structure verifies archive facts, not semantic identity.
3. Static disassembly verifies instructions and operands, not necessarily execution or visible behavior.
4. ScummVM source code explains engine mechanisms; it does not prove a particular game resource's role.
5. Visual resemblance can suggest identity but cannot prove original usage.
6. Runtime observations must identify game, edition, archive fingerprint, engine build and relevant state/capture.
7. Reference comparisons must identify the reference and the comparison domain (pixels, palette, mask, placement, timing).
8. Inferences must identify their parent evidence and reasoning.
9. Contradictory evidence must be retained and investigated, not overwritten.
10. Missing or unsupported evidence must remain visible.

Avoid arbitrary confidence percentages. A clear status and traceable evidence are more useful than a false sense of numerical precision.

---

## 8. Provenance and identity requirements

Preserve the current scoped identity:

`(game, edition, key)`

Each source-backed evidence item should record as applicable:

- game and edition;
- original archive label and SHA-256;
- source resource tag and resource ID;
- source offset and byte length;
- source chunk hash where available;
- decoder/tool name, version and code commit;
- derived media role and SHA-256;
- script ID, instruction offset and disassembler identity;
- runtime engine build and capture ID;
- room, logical location, configuration and observed state.

Do not put original archives or copyrighted extracted media into Git. Keep full private captures, generated previews and local paths under FIXTURE. Public manifests may reference fingerprints and non-sensitive identifiers, not private media bytes.

---

## 9. Proposed v2 overlay direction

Do not change the current schema during the initial research pass. The following is a design target for a later implementation spike, not a final locked API.

Use a versioned overlay with three top-level collections:

- `assets`: scoped asset identities and claims;
- `relationships`: typed, evidence-backed edges between scoped identities;
- `evidence`: reusable evidence records.

Illustrative shape:

```json
{
  "schema": "scummbucket-asset-intelligence/2",
  "assets": [
    {
      "game": "monkey",
      "edition": "dos-vga-floppy",
      "key": "room:39",
      "claims": []
    },
    {
      "game": "monkey",
      "edition": "dos-vga-floppy",
      "key": "object:39:638",
      "display_name": "Example scenery component",
      "claims": [
        {
          "facet": "role",
          "value": "structural_scenery",
          "status": "inferred",
          "evidence_ids": ["ev-example-001"]
        }
      ]
    },
    {
      "game": "monkey",
      "edition": "dos-vga-floppy",
      "key": "room:39/config:verified-layout",
      "parent": {
        "game": "monkey",
        "edition": "dos-vga-floppy",
        "key": "room:39"
      },
      "claims": []
    }
  ],
  "relationships": [
    {
      "from": {
        "game": "monkey",
        "edition": "dos-vga-floppy",
        "key": "object:39:638"
      },
      "predicate": "component_of",
      "to": {
        "game": "monkey",
        "edition": "dos-vga-floppy",
        "key": "room:39/config:verified-layout"
      },
      "status": "verified",
      "evidence_ids": ["ev-example-002"],
      "attributes": {}
    }
  ],
  "evidence": [
    {
      "id": "ev-example-001",
      "type": "reference_render",
      "source": {"capture_id": "example-capture-a"},
      "method": "Example reference comparison",
      "observation": "Illustrative evidence for the role claim."
    },
    {
      "id": "ev-example-002",
      "type": "reference_render",
      "source": {"capture_id": "example-capture-b"},
      "method": "Example room composition comparison",
      "observation": "Illustrative evidence for the component relationship."
    }
  ]
}
```

This example is schema illustration only. It is not a claim about MI1 object 638.

Subresources such as costume animation selections, object image states and room configurations are represented as their own scoped identities with an optional `parent` identity. The parent must also be present in `assets`. Every relationship endpoint must resolve to an asset identity in the same overlay. An evidence record may include an optional `scope` identity, which must also resolve. Evidence records require a nonempty source locator, a method and an observation.

### Experimental validator spike

The isolated module `scummbucket/asset_intelligence.py` now implements the proposed v2 parser and validator. It is intentionally not wired into `AssetLibrary`, the generated catalogue or the Workbench.

The current spike validates:
- scoped asset identities and optional parent identities for subresources;
- controlled values for semantic class, object role, room role, sound role, font role, behavior, timing origin and playback mode;
- claim-level statuses and evidence references;
- typed relationship predicates, endpoint existence and evidence;
- duplicate asset, claim, evidence and relationship records;
- optional display names, descriptions and normalized tags.

The v1 migration helper preserves display names, descriptions, tags, character-group metadata and the original classification status. Existing evidence strings are copied verbatim into `legacy_text` evidence records. No status is upgraded, and legacy text is explicitly marked as not independently normalized. The migration does not invent relationships that v1 did not record.

Synthetic tests cover the schema and migration, including separate room, sound and font facets. The first Windows CI attempt exposed a test-fixture issue: a deliberately dangling relationship endpoint was also referenced by an evidence scope, so the earlier evidence-scope check correctly failed first. The fixture was corrected to isolate the intended relationship check. The corrected checkpoint passed **329 tests with 10 skips**. A further test exercises migration of the complete bundled v1 semantics file; GitHub Actions run [#498](https://github.com/87otlto-coder/Scummbucket/actions/runs/47530293496) passed **330 tests with 10 skips**. The kind-specific room, sound and font facets and their synthetic regression passed in run [#504](https://github.com/87otlto-coder/Scummbucket/actions/runs/47530702047): **331 tests passed, 10 skipped, zero failures**.

This remains a schema experiment. Do not wire it into the Workbench or migrate production overlays until the pilot and owner review establish that the facets and relationship vocabulary are useful.

### Compatibility and migration

- Keep `mi2-asset-catalogue/1` and existing stable asset keys unchanged.
- Keep `scummbucket-semantic-overlay/1` readable.
- Map v1 classification into a `semantic_class` claim; map v1 character groups into a separate `character_group` claim carrying the original group name, status and evidence. Do not convert this into a graph edge until group entities and membership semantics are explicitly modeled.
- Preserve v1 evidence strings as legacy evidence text until they are normalized. Do not discard them or treat an unstructured string as stronger proof than it contains.
- Keep Workbench personal annotations in local settings, separate from curated/source-backed claims.
- Provide deterministic validation and migration tests before the Workbench consumes v2.
- Do not rewrite the existing curated semantics file in place. Generate a new candidate overlay and compare it with the old one.

The v2 proposal should be tested against a small mixed pilot before being finalized. If it makes simple browsing or editing cumbersome, simplify it before implementation.

---

## 10.1 MI1 pilot observations

The archive-backed pilot is documented in [`docs/research/C1_MI1_PILOT.md`](research/C1_MI1_PILOT.md), with a metadata-only v2 evidence register at [`docs/research/MI1_C1_PILOT_EVIDENCE.json`](research/MI1_C1_PILOT_EVIDENCE.json). The register contains 18 scoped assets, 33 evidence records and four verified relationships. It contains no extracted game media or original archive bytes.

The supplied archive SHA-256 matches the M5 baseline and its ZIP CRC check passes. A read-only v4 directory parse reproduced 83 rooms, 170 global scripts, 109 located sounds, 120 located costumes, four fonts and 47 unresolved offsets.

| MI1 asset | Archive-backed finding | Classification decision |
|---|---|---|
| `costume:1` | 45 populated and 7 empty selection slots; prior boot-script and native Room 39 evidence retained | Existing Guybrush / `character` claim remains verified; private runtime evidence was not rerun |
| `costume:57` | 9 populated and 22 empty slots; animation 3 facing 180 contains two limb ranges, the longer with 15 cursor positions and hold-last | Cannon-like identity remains suggested; selection-level `frame_sequence` is verified from COST data |
| `costume:89` | 13 populated and 46 empty slots; animation 6 facing 180 contains three limb ranges | Text-like `special_purpose_sprite` remains suggested; it is a CO resource, not a font |
| `font:4` | Standalone `904.LFL`; 2 bpp, 15-pixel font height, 100 decoded glyphs from 256 slots | Font resource verified; specific font usage role left unassigned |
| `sound:110` / `sound:160` | Direct WA/AD hardware chunks for 110 (plus nested and malformed wrapper data); direct RO for 160 | Existing opening-credits music identities retained as verified; no playback was rerun |
| `room:39` / `object:39:539` | Matching OI/OC chunks; full verb handlers; LS 210 reaction sequence; LS 213 side-selective cleanup; scripts 200/201 call 213 with complementary selectors; script 200 draws object 539 only in randomized layout 8 at (11,13) | Storage, bitmap, code, `interactive_scenery`, `interaction_triggered`, `room_variant_component`, `randomized` and script-coded `conditional_visibility` verified statically; runtime branch and visibility remain unobserved |

The object 539 relationships are `stored_in`, `component_of`, `image_of` and `code_for`. The `component_of` edge is now supported by the explicit `drawObject(539,11,13)` instruction in Room 39 script 200's layout-8 branch; it is not inferred from archive co-storage. The bitmap child is `object:39:539/image:bitmap`, not an IMxx image state.

### MI1 v4 single-bitmap object representation

The planned multi-image-state OI case is not directly applicable to MI1 v4. ScummVM's pinned `ScummEngine_v4` source states that `GF_SMALL_HEADER` is always set. The `getObjectImage` path for that format skips the 8-byte OI header and returns the single bitmap payload; it does not select an `IMxx` image by global object state. A scan of all 83 room bundles also found no duplicate OI object IDs within a single room. For this edition, the verified model is therefore one bitmap per OI resource, with logical object-state values handled separately. Do not manufacture multi-image states for MI1 v4.

### Remaining C1 pilot gap

The full Object 539 OC handlers and Room 39 local scripts 200/201/210/213 are now statically disassembled and their binary chunks match the original archive. The earlier three raw `1B 02` candidates are confirmed instruction operands. Script 210 supplies the verb-9 reaction sequence; script 213 performs side-selective object cleanup, not animation; script 200 draws Object 539 only in randomized layout 8. The `interactive_scenery`, `interaction_triggered`, `room_variant_component`, `randomized` and script-coded `conditional_visibility` claims are therefore verified at the static-code level. The `component_of` edge is supported by the explicit layout draw instruction.

A runtime trace remains necessary **only for runtime claims** about the selected layout, live X coordinate, cleanup branch, final visible state and interaction. The bounded static follow-up in the pilot report establishes Var[181] as the preferred interaction verb ID consumed by the shared verb-coloring UI; verb 9 is Look at. Runtime verification is explicitly deferred for this static classification pilot, not reported as passed. No animation or navigation-marker claim is established. C1's architecture acceptance is still subject to review; the rest of the MI1 inventory has not been classified.

## 10. Classification workflow

Every resource follows the same review sequence:

1. **Inventory:** confirm the resource exists and record its technical identity and provenance.
2. **Decode:** inspect all available media and preserve decode failures.
3. **Enumerate variants:** inspect all relevant image states, animation selections, facings and initialization modes rather than one attractive sample.
4. **Generate candidates:** use archive structure, headers and static script references to suggest possible identities and relationships. Candidates remain unverified.
5. **Visual review:** inspect contact sheets and playback previews. Record the exact selection and direction reviewed.
6. **Script investigation:** verify instruction boundaries and operands; distinguish static references from runtime execution.
7. **Runtime validation:** capture representative native behavior where the claim depends on timing, visibility, interaction or composition.
8. **Relationship validation:** establish room membership, alternatives, layers, animation groups and dependencies independently.
9. **Classify:** record the semantic class, roles, behaviors and relationships with separate evidence and status.
10. **Audit:** check for contradictions, missing variants, unsupported media and unexplained unclassified records.

Never reduce the number of unclassified assets by guessing.

### Contact-sheet and preview requirements

A costume review must expose animation number, facing, initialization state and preview sampling. It must not hide empty or failed selections.

**The existing `costume_contact_sheet.py` is not exhaustive enough for classification.** It samples at most 12 numerically distributed animation/direction packages per costume, checks five times per package, and chooses the frame with the greatest nontransparent pixel count. This is a useful browsing aid, not a complete classification record. It can miss uncommon selections, one-shot actions, inherited-limb differences, partial poses and direction-specific evidence.

C2 must produce an exhaustive review manifest for every available costume selection and direction, including playable, empty and failed entries; initialization variants; frame/pose counts; timing provenance; and known omissions. Contact-sheet pages must show all selected entries or explicitly identify any pagination/filtering. A maximum-alpha representative frame must never stand in for the complete selection.

An object review must expose each decoded image state and mask. A multi-state object must not be labeled animated until behavior is established.

Room reviews should show raw background, verified assembled configurations and their individual components separately.

---

## 11. MI1-first implementation sequence

### C1 — Architecture and pilot

- Agree the facets, role vocabulary, evidence types and relationship rules.
- Design a v2 overlay validator and a deterministic v1 compatibility mapping.
- Build synthetic tests for duplicate identities, dangling relationships, missing evidence, contradictory claims, unsupported enum values and edition collisions.
- Completed the initial real MI1 archive pilot for a verified actor, suggested cannon-like costume, text-like costume sprite versus a real font resource, two opening-credits sound resources, and a Room 39 object with image/code/storage relationships.
- Remaining before C1 acceptance: investigate how MI1 v4 represents alternate object states and establish one assembled room configuration using script/runtime evidence. If the format does not support the planned multi-image-state case in this edition, document the verified limitation rather than inventing an equivalent.
- Do not classify the full inventory until these gaps are resolved or explicitly bounded.

### C2 — MI1 characters and costumes

The MI1 DOS VGA floppy inventory contains 120 costume resources. Inspect all available animation selections, directions and initialization variants. Identify characters, creatures, animated props, environmental effects and special-purpose sprites. Establish character groups only where evidence supports membership.

### C3 — MI1 animation identification

Classify selections individually. Determine static poses, looping sequences, one-shots, inherited-limb selections, environmental costume effects and script-triggered actions. Record source timing separately from authored preview timing.

### C4 — MI1 objects and environmental relationships

Investigate the object inventory comprehensively. Prioritize objects that participate in room construction, animation, palette effects, foreground composition, interaction and alternate configurations.

Use Rooms 39 and 58 as known reconstruction regression cases, but do not assume that their currently verified entry configurations explain every object or every runtime state.

### C5–C6 — MI2 application

Apply the validated model to MI2 characters/costumes/animations and then objects/scenery. Reuse the same taxonomy and validators. Do not fork the semantics by game.

### C7 — Audio and fonts

Classify music, sound effects, hardware renditions, cues, fonts and glyphs. Preserve the TTF/OTF requirement for Font Studio.

### C8–C9 — Workbench integration and full audit

Expose the new facets and relationships in Explore and Create. Add filters, evidence inspection, room-component browsing and relationship navigation. Produce per-game and per-edition coverage reports with explicit denominators and failure categories.

---

## 12. Acceptance criteria for C1

C1 is complete only when:

- the technical catalogue, semantic classification, behavior, relationships and personal annotations are clearly separated;
- the six existing costume classifications remain compatible;
- object roles support multiple simultaneous functions;
- asset classification can be scoped to a costume selection, object state or room configuration;
- storage association is never mistaken for runtime use;
- multiple image states are never automatically treated as animation;
- claims and relationships can each carry evidence and status;
- evidence records retain enough provenance to reproduce the finding;
- v1 semantics can be read and migrated without data loss or status promotion;
- synthetic tests cover invalid and contradictory relationships;
- the representative pilot can be classified without inventing identities;
- the MI1-first C2–C4 work can proceed without redesigning the schema.

No whole-game classification coverage claim is part of C1.

---

## 13. ScummVM research references

The following upstream source snapshot was inspected on 2026-12-05:

**ScummVM commit:** `30b11db12b7e68ee801e0a7f9ae54cd4196aae3f`

These sources explain engine mechanisms. They are not, by themselves, evidence that a particular MI1/MI2 resource performs a particular role.

- [object.cpp — object ownership, state, room drawing and draw queues](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/object.cpp)
- [actor.cpp — actor initialization, movement, walk animation and facing](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/actor.cpp)
- [costume.cpp — costume loading, directional selection, limb decoding and animation cursor advancement](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/costume.cpp)
- [resource.cpp — typed resources, directory loading and charset loading](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/resource.cpp)
- [charset.cpp — glyph lookup, dimensions, advances and classic charset drawing](https://github.com/scummvm/scummvm/blob/30b11db12b7e68ee801e0a7f9ae54cd4196aae3f/engines/scumm/charset.cpp)

Edition-specific behavior must still be checked against the DOS VGA archives and suitable runtime observations.

---

## 14. GitHub continuation instructions

If the current chat reaches its usage or context limit, continue from this document and the linked MI1 pilot report.

1. Repository: `87otlto-coder/Scummbucket`.
2. C1 branch: `feature/c1-asset-intelligence`.
3. Parent: `d950e3b49d0b2b39e2c7fd111b1fb3dd4dd9ea33`.
4. M6 baseline branch: `feature/m6-creative-workbench`.
5. C1 draft PR #33 is open and targets M6. PR #32 remains open and unmerged. Do not merge either PR without the owner's approval.
6. This branch is for C1 architecture and research. Do not modify M6 code or private game fixtures.
7. Keep original archives, extracted game media, screenshots and private captures under FIXTURE and outside Git. The committed MI1 evidence register is metadata-only: offsets, hashes, decoder observations and statuses; it contains no game media bytes.
8. Read [`docs/research/C1_MI1_PILOT.md`](research/C1_MI1_PILOT.md) and validate [`docs/research/MI1_C1_PILOT_EVIDENCE.json`](research/MI1_C1_PILOT_EVIDENCE.json) before continuing.
9. Commit and push meaningful checkpoints. Report actual commit IDs and test results.
10. Do not begin mass MI1 classification until the v4 object-state and assembled-room evidence gaps below are resolved or explicitly bounded.

**Verified source archive:** SHA-256 `8eccc094ed123c0015185bde6e2ba8b3e2d5f76ce711f1b18313c0fb0ab319b7`. The M5 fingerprint matches. Keep the supplied archive read-only and outside Git.

**Latest validated code/evidence checkpoint:** commit `bfbc8bd387afcc2440e85f444cf6ef4a3a6ec0b8`; Windows CI run [#539](https://github.com/87otlto-coder/Scummbucket/actions/runs/47565372711) passed **332 tests, 10 skipped, zero failures**. This validates the 18-asset / 33-evidence MI1 register, four verified relationships, full Object 539 / Room 39 script evidence and the updated static-code claims. The v1 production overlay and M6 implementation remain unchanged.

**C2 preparation checkpoint (2026-12-05):** A bounded independent archive/cursor audit reproduced the M5 baseline from the verified private MI1 ZIP: 199 costume directory entries (120 opened, 73 unused, 6 unresolved), 4,667 declared slots across the opened resources (1,887 drawable standalone, 2,463 empty, 317 with no drawable cels from an empty limb state). Unresolved directory IDs: 0, 10, 16, 85, 86, 106. All 120 opened costumes have at least one drawable standalone selection. The 317 no-drawable outcomes must remain distinct from decode errors; inheritance, control-only and nonvisual behavior require separate review. This audit did not render images or execute the original runtime. Its local metadata-only JSON (SHA-256 `3cb98647b0351642e6b57e4749b4762672323aaca3887cfc5b5e172429cde360`) is not committed. The original ZIP hash was unchanged.

The new native metadata-only generator `scummbucket.costume_review_manifest` and synthetic tests `tests/test_costume_review_manifest.py` were added in commits `15ccc7207b293a4bfdf67ef72176d97760f46d00` and `3579c942144e33b81c18cbf8ac4c3cbd86080749`. The generator reuses the existing archive, costume and playback implementation, preserves every declared slot, identifies cold-start no-drawable selections separately, reports cursor spans rather than unique visual frame counts, and never overwrites output. No original timing or initialization sequence is inferred. Run Windows CI and compare a native private-fixture report with the independent counts before accepting the generator as validated against MI1. Do not present the independent scan as an execution of the new repository module.

From the C1 checkout on Windows, run:
```powershell
$out = "F:\Dev\SCUMMBUCKET\FIXTURE\REPORTS\MI1-C2-CostumeReview-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
python -m scummbucket.costume_review_manifest "D:\old\monkey.zip" --output $out
```
A nonzero exit with a written report is expected while unresolved directory references remain; inspect the diagnostics. The output parent must already exist.

**C2 visual-review checkpoint:** [C2 MI1 visual review report](research/C2_MI1_VISUAL_REVIEW.md) records a private independent preview pack covering all 1,887 drawable cold-start selections across the 120 opened costumes (214 detailed sheets, five overviews, 4,893 sampled poses). The full index retains all 4,667 slots. All five overviews were visually inspected; 18 precise selection-level visual candidates were recorded without changing production semantics. The Room 7 preview palette is not necessarily the original runtime palette. Unique frame counts, initialized variants and full detailed visual review remain incomplete. No private media committed. Windows CI #545 passed on 20bd92c; native private-fixture comparison is still pending because local Git transport was unavailable in chat.

**C2 Guybrush batch:** [Candidate register](research/MI1_C2_GUYBRUSH_CANDIDATES.json) and [visual review report](research/C2_MI1_VISUAL_REVIEW.md) record 24 reviewed costumes (46 pages, 420 playable selections, 1,216 sampled poses). Costume 1 retains verified group membership; 23 additional members are suggested only. A bounded independent cel comparison across 120 costumes found exact base-cel reuse only in costume 92, animation 4 facing 180. No production semantics changed. See report for palette, sampling, and native-fixture limitations.

**C2 NPC batch:** [NPC candidate register](research/MI1_C2_NPC_CANDIDATES.json) records 38 representative comparisons with Room 7 and archive storage-room palettes, including 18 detailed sampled costume reviews (31 pages, 299 drawable selections, 809 poses). Character group suggestions remain provisional. Cumulative detailed review: 42/120 costumes, 77/214 pages, 719/1,887 drawable selections, 2,025/4,893 sampled poses. Production overlay unchanged. CI #550 passed on 549522a before this documentation batch.

**C2 sampled visual-review completion:** [Remaining costume candidate register](research/MI1_C2_REMAINING_CANDIDATES.json) completes the 20 previously partial NPC reviews and 58 remaining costumes (137 additional pages; 1,168 drawable selections and 2,868 sampled poses). Cumulative coverage is 120/120 opened costumes, 214/214 detailed pages, 1,887/1,887 drawable standalone selections and 4,893/4,893 sampled poses, using the private review pack. The index retains 2,463 empty and 317 no-drawable cold-start slots; six unresolved directory references remain. Archive and review-pack fingerprints verified; ZIP CRC and unique slot/page-tile mappings checked. Every located costume has at least a descriptive candidate, not necessarily a semantic identity. Costume 51 is ambiguous rather than a standalone character; costumes 40 and 80 may be Guybrush variants but are not grouped yet. No new media or production labels committed. This is complete sampled review, not exhaustive frame/initialization or verified identity coverage.

**C2 consolidation checkpoint (2026-12-06):** [Unified review dataset](research/MI1_C2_CONSOLIDATED_REVIEW.json) contains all 120 unique costume records with scoped visual observations, source-register provenance, example selection locators, provisional browse categories, group/related-asset suggestions, and the six original MI1 costume annotations preserved verbatim. Reopened private archive, audit and review pack; fingerprints match, CRC passes, 4,667 slot/status identities agree, all 1,887 drawable page/tile references exist and are unique, and all 120 candidate locators match. Per-costume coverage totals agree. Readback audit passed all 13 metadata integrity checks. Candidate browse categories: 62 character-related, 11 creature, 12 environmental effect, four animated prop, one special-purpose sprite, 30 unclassified. Eight named group buckets; one existing verified member, 26 suggested members and 14 related-asset candidates; two further Guybrush-like candidates remain unassigned. Twenty-three compound/component review flags. No production overlay change or verification promotion. C2 sampled review and consolidation complete; owner acceptance and native fixture comparison outstanding.

**C3 ambient batch 01 (2026-12-06):** [Selection audit](research/MI1_C3_AMBIENT_BATCH_01.json) covers all 292 declared slots of costumes 5, 31, 48, 57, 61, 65 and 113. 106 drawable cold starts: 58 static anchored visual poses, 25 repeating visual sequences, 23 changing-then-hold sequences; 180 empty, six no-drawable. Every drawable selection was evaluated across its complete intro and cursor period (413 first-span ticks total), with a second full recurrence period compared. Pose fingerprints use mapped indices, alpha and anchor-relative position, not an RGB screenshot or cropped sprite without coordinates. All 292 readback slot records matched the private audit via canonical FNV32 tuple check (2876861017, noncryptographic). Seven private preview exports contain transparent fixed-canvas PNGs and authored 120 ms/tick GIFs, using storage-room palettes rather than verified runtime color contexts. ZIP CRC, PNG dimensions/modes, frame counts and GIF durations/loop policies checked. Private pack and full pose-hash audit fingerprints are recorded; no copyrighted media committed. This is an independent adapter run, not the native implementation or observed gameplay. C2 acceptance and native fixture validation remain outstanding.

**C3 priority audit complete (2026-12-06):** [Priority summary](research/MI1_C3_PRIORITY_SUMMARY.json) records all 27 prioritized costumes, 919 declared slots: 532 empty, 85 no-drawable cold starts, 163 static anchored visual poses, 85 repeating visual sequences and 54 changing-then-hold sequences. Of the 302 drawable selections, 139 change visually. A complete independent rerun reproduced the earlier 292 slot records on all compared behavior, period, distinct-pose and blank-tick fields; all 919 baseline statuses agree. Across the priority subset, 3,648 first-span ticks and 3,139 second-period ticks were evaluated. Costumes 76 and 84 have verified byte-identical 6,203-byte resources and identical selection audit records apart from ID; storage palette rooms 29 and 14 differ. Keep both resource identities. Do not infer original runtime role from identical bytes. Batch 02 privately exports 16 representative changing selections (277 transparent aligned PNGs and 16 GIFs), bringing the total representative exports across both batches to 23. The ZIP and full independent audit fingerprints, resource hashes, export context and per-costume counts are in the priority summary. Private outputs stay outside Git.

**Native C3 implementation:** [scummbucket/costume_pose_audit.py](../scummbucket/costume_pose_audit.py) reuses the native classic COST player, preview bounds and compositor. Two sentinel backgrounds establish transparency, including visible mapped indices 0/255. Canonical anchored signatures retain placement and distinguish visual period from cursor period; bounded and decode-failed selections remain visible. Five synthetic test methods in [tests/test_costume_pose_audit.py](../tests/test_costume_pose_audit.py) cover recurrence, hold-last, empty/control-only states, exact anchored signature format, reduced visual period, bounded/failure diagnostics and directory coverage. Windows [CI #563](https://github.com/87otlto-coder/Scummbucket/actions/runs/47621823516) succeeded at 2d4183a0a0add5f735d27c33049e9dde742580c4. Native private-fixture comparison is still pending; this chat container cannot download the repository checkout. Do not substitute CI synthetic tests for private fixture verification.

**Native private-fixture validation (PowerShell):** From the C1 checkout, with the verified MI1 ZIP and private independent audit copied to FIXTURE, run the following (output parent must exist):
```powershell
$ids = 5,6,7,29,31,34,39,42,48,49,52,57,59,61,64,65,74,76,81,82,84,89,111,112,113,119,120
$argsList = foreach ($id in $ids) { '--costume'; "$id" }
$out = "F:\Dev\SCUMMBUCKET\FIXTURE\REPORTS\MI1-C3-native-priority-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
python -m scummbucket.costume_pose_audit "D:\old\monkey.zip" --output $out @argsList
if ($LASTEXITCODE -ne 0) { throw "Native audit reported incomplete or failed coverage" }
$reference = "F:\Dev\SCUMMBUCKET\FIXTURE\REPORTS\MI1_C3_priority_pose_audit.json"
python -c 'import json,sys; a,b=(json.load(open(p,encoding="utf-8")) for p in sys.argv[1:]); fields=("behavior","intro_ticks","cursor_period_ticks","visual_period_ticks","distinct_anchored_poses","blank_ticks","pose_sha256"); index=lambda d:{(r["costume"],r["slot"]):tuple(r.get(k) for k in fields) for r in d["selections"]}; x,y=index(a),index(b); bad=[k for k in x.keys()|y.keys() if x.get(k)!=y.get(k)]; print("native/reference mismatches:",len(bad),bad[:20]); sys.exit(bool(bad) or len(x)!=919 or len(y)!=919)' $out $reference
```
If a mismatch occurs, report it and investigate native versus independent behavior without silently changing the reference. The independent reference uses SHA-256 of little-endian signed x,y,w,h, followed by row-major mapped index bytes and alpha bytes; transparent indices are canonical zero. Native exact comparison includes every per-tick pose hash. The preceding batch-01 comparison was behavior/count-based, not a hash comparison.

**C3 full cold-start audit complete (2026-12-06):** [Full summary](research/MI1_C3_FULL_SUMMARY.json) records all 120 opened costumes and 4,667 declared selection slots. Counts: 2,463 empty, 317 non-drawable cold starts, 846 static, 578 repeating, 448 changing-then-hold, 15 intro-then-cycle. 1,041 visually changing selections across 109 costumes; 55 drawable selections include blank ticks. 51,970 first-span ticks and 48,311 additional recurrence ticks; no cap or decoder failures. All 919 previous priority slots and available pose hashes reproduced exactly; all 4,667 baseline statuses agree. Independent adapter accelerated with Pillow indexed/alpha paste; original archive hash unchanged. Private full audit `MI1_C3_full_pose_audit.json` SHA-256 and per-costume summary recorded; no game media committed.

**Native core private-fixture comparison:** Despite Git transport being unavailable in chat, exact relevant committed source fragments (ClassicCostume, compose, CostumePlayback, preview_canvas, audit_selection) were transferred into an isolated Python harness. All four fragment SHA-256 fingerprints were verified against GitHub; all 120 input CO chunk hashes checked against private inventory. Unoptimized core matched 4,616 slots across 119 costumes. Costume 24 exceeded the configured 200-second timeout; its longest cursor period (14,136 ticks) has only 45 distinct decoded cel tuples. Commit `b5c736b7a22c41dbb06a05642d40d33101d1da73` adds a lossless per-selection cache using immutable ordered decoded Cel tuples (including geometry, relative position, movement and slot bytes). Commit `6a7b9c01c23c6186742e3d8003cb675ab053bc28` adds a regression test. Optimized Costume 24 completed in 0.7 seconds; optimized full core matched all 4,667 selection rows, all 12 compared fields, and 51,970 pose hashes, zero mismatches in approximately 11 seconds. See summary for exact fragments and fingerprints. This is private-fixture verification of the native core, **not** end-to-end validation of native V4Archive.open, audit_archive, installed module imports or CLI; those remain pending. Do not claim Windows timing from isolated chat timings.

**C3 bounded initialization review (2026-12-06):** [Initialization summary](research/MI1_C3_INITIALIZATION_SUMMARY.json) records the fresh 4,667-slot native-core recheck (51,970 pose hashes, zero mismatches, approximately 11 seconds; CI #569 passed on bb16c425) and an additional source-record audit of all 317 nondrawable cold starts across 65 costumes. Source records: 90 clear-only, 167 cursor-range-only, 15 mixed, 20 hide-only, 13 resume-only, 12 zero-limb-mask. These describe the records, not necessarily original runtime behavior. At most two same-facing drawable initializer selections per target, prioritized animation 1,0,2,3 then numeric order and advanced to first visible tick, were compared with unchanged base continuation over 16 subsequent ticks. All tested base traces matched the full cold-start reference. 176 targets had eligible initializers; 141 did not. 331 trials / 5,296 paired ticks: 170 unchanged, 145 changed to all blank, 16 changed with visible output. Per target: 81 unchanged in tested contexts, 79 changed only to blank, 16 changed visibly, 141 without eligible base. Only one changed-visible trial had more than one distinct anchored pose. Do not count these as recovered full-character animations. Exact private report hashes and target locators are recorded in the summary.

**C3 hide/resume mechanism:** Of 15 non-drawable selections containing resume commands, four (Costume 75 slots 26/30/34/38, facing 180) have overlapping hide commands in a declared same-facing selection (slot 10). Three drawable same-facing bases, slots 6/18/22, retain active limb 2 through slot 10. All 12 constructed base/hide/resume trials restore visible limb 2 without replacing its retained cursor, and differ visibly on all 16 compared ticks. This is archive-backed command behavior exercised through the native core using authored selection sequences, not proof that the game selects this sequence. No game media, production labels, or original runtime claims changed.

**Full CLI acceptance correction:** The full archive run is expected to return a nonzero status with a written report because six directory entries remain unresolved. Do not reuse the priority-subset command's unconditional nonzero-exit rejection. For the full run, check the report exists, inspect resource diagnostics, require precisely the six known unresolved IDs (0,10,16,85,86,106), 120 opened and 73 unused entries, and no other failures or bounded selections. Compare 4,667 unique selection keys and all 12 fields recorded in the full summary, including all 51,970 pose hashes, against the independent full audit. Treat absent output, unexpected errors or duplicate keys as failures. The native CLI and full package imports on the private fixture remain untested here because Git transport is unavailable.

**C3 representative character recipes (2026-12-06):** [Recipe validation summary](research/MI1_C3_CHARACTER_RECIPE_SUMMARY.json) records five authored same-facing initializer/target recipes (costume 1 slots 6→18; 21 7→35; 25 10→18; 44 4→16; 45 4→16). Exact fingerprint-checked native core fragments were run against original CO chunks. Direct player ticks matched predicted cursors across 190 initialized first-span ticks and 190 second-period ticks, with repeating limb/cursor/hidden/selection state (not cumulative event counters), no recurrence or cold/base reference mismatches and no blank initialized ticks. All 23 distinct anchored poses were inspected. Four recipes change visually, but only three changing recipes differ from unchanged base continuation; costume 21 is a static gesture, and costume 25's 136-tick cursor period reduces to an 8-tick visual period exactly matching its base continuation. Costume 44 is a black silhouette with the archive storage-room palette; original rendering context remains unknown. Retained nonempty drawable cels are not proof of individually unoccluded limbs. These recipes are authored initialization examples, not verified gameplay sequences or new character identities. Private ZIP contains 190 fixed-canvas RGBA PNGs, five authored-cadence GIFs, comparison images and manifest; all frame sizes/modes, counts, GIF durations and CRC checked. Original archive hash unchanged; no private media or production annotations committed. Previous CI #571 passed on ffa0985.

**C3 bounded research acceptance handoff:** The 4,667-slot cold-start inventory, exact native-core comparison, bounded review of 317 nondrawable cold starts, hide/resume probes and five representative initialized recipes are complete for their documented scope. Full native CLI/package/private-fixture acceptance, formal C1/C2/C3 owner approval, original gameplay triggers/timing/palettes, six unresolved directory references and exhaustive initialization contexts remain open. Do not call this universal scene-ready animation support. Do not expand into exhaustive invented recipes merely to close the research phase.

**C4 MI1 structural baseline (2026-12-06):** [Structural baseline](research/MI1_C4_STRUCTURAL_BASELINE.json) records a complete private metadata-only audit of all 83 rooms and 939 matched OC/OI pairs (all unique room/ID keys). All 606 nonempty bitmaps decode, 333 image chunks contain only the header and object ID; these are valid empty images, not confirmed logic-only assets. Of 606 bitmaps, 510 have decoded mask planes (593 planes total), 91 have no plane and five retain mask errors (Room 28 objects 356,357,358,377; Room 80 object 842). 175 objects across 29 rooms have nonzero mask pixels; mask data is not alpha or proof of runtime occlusion. All 606 object bitmaps decode opaque in this edition's observed codecs. 81 room backgrounds and 63 background mask planes decode; Rooms 88 and 94 have zero declared height. All 939 verb tables pass bounded structural entrypoint checks, not semantic interpretation. 938 paired object IDs have initial global state 0 and one has state 1 (Room 59 object 711); do not equate initial flags with gameplay visibility.

**C4 native bitmap core cross-check:** Transferred pinned decoder fragments from archive_v4.py and object_images.py into isolated Python namespace, matching source FNV32 fingerprints (noncryptographic) and recording local SHA-256. Independently extracted inputs match the private audit's resource hashes. All 606 object indexed/alpha hashes, 81 room indexed hashes and 656 mask plane hashes match the independent decoder. Same five expected mask failures and two zero-height background geometry failures; zero unexpected discrepancies. This validates bitmap decoder functions, not the native archive reader or end-to-end CLI, nor runtime rendering. The complete private inventory and comparison file fingerprints are recorded; the per-room and per-object detail remains in the private inventory. No game media or production semantics committed.

**C4 scene-construction leads:** 557 decoded object images differ from the raw room bitmap at their stored placement; 49 are index-identical over their in-bounds pixels. Neither establishes visibility or animation. Room 58 object 643 is 104x88 at stored (312,0) in a 320x144 room: only 704 of 9,152 bitmap pixels are in bounds; keep the full asset and clip in scene context. Room 39 object 539 has stored position (0,0), versus the already verified static layout-8 draw instruction at (88,104); keep stored and configured positions separate. Four CC cycle records are present in rooms 39,48,65. Room 39 raw background contains none of 192–207, but objects 553,557,558 use that range; Room 48 raw background uses 163–164, and Room 65 raw background intersects both stored cycle ranges. These are directly decoded palette-index dependencies, not proof of when effects run. Prior verified Room 39 reference remains separate evidence. Do not claim that every stored bitmap is a visible scene component or animation.

**C4 native relationship audit:** `scummbucket/object_relationship_audit.py` (94a488c) and synthetic tests (43804ed) are committed; Windows CI #577 passed. The exact audit module and pinned native archive-reader/bitmap fragments were transferred into an isolated package and executed against the original private ZIP, including native V4Archive.open and CLI. Re-execution produced a byte-identical report (SHA-256 316b8cfd47d7a3e040d7239044f74cd97ab59315befebfc9c28010a441b7bf51), expected exit code 2 for five mask errors and two zero-height backgrounds. This validates the isolated native path, not the full installed package or Workbench. Full structural coverage: 939 object pairs, 83 rooms. Prior comparison against independent metadata found no substantive differences; five expected mask-error diagnostic strings differ. Preserve the report and original archive under FIXTURE, outside Git.

**C4 representative scene review:** [Four-room report](research/MI1_C4_FOUR_ROOM_REVIEW.json) records the private review ZIP and exact placement fingerprints. All 86 decoded object bitmaps across rooms 39,48,58,65 exported separately, 86 object masks and four background masks. All 49 placements (38 distinct objects) across existing prior observed lava layout 9/18 and forest locations 201,202,220 match the pinned source configuration tuple fingerprints, including object resource hashes; 43 placements differ from stored coordinates. Recomposition matches independently implemented Pillow and NumPy index/mask placement. Prior ScummVM capture verification is historical; no fresh engine captures. Each component_of/role claim is scoped to its configuration, not all runtime states. Hiding object 553 changes 180 indexed pixels within its bounds, preserving the original combined depth mask as in the existing Workbench visibility edit policy.

**C4 authored palette and character preview:** Native v4 palette phase mapping, independently checked against NumPy, yields 16,2,112 distinct repeating frames for assembled Room 39, raw Room 48 and raw Room 65 respectively under authored simultaneous 90 ms steps; all exported GIF RGB frames and durations verified. The separate custom lava scene reuses Guybrush costume 1 initializer slot 6→target 18 facing 180 with all 17 actor pose hashes matching C3. Authored anchor (181,130), native pose scale and room palette context; original timing, placement and walkbox validity not asserted. Fixed assembled depth mask occludes 162 opaque actor pixels each tick. 272 joint ticks (96 distinct RGB frames), 24.48-second authored loop; second period, independent composition and GIF readback all match. Private scene ZIP includes indexed actor frames and separate alpha/depth layers; it is a review pack, not a native Workbench scene file. Both ZIP hashes and manifest fingerprints recorded; no game media committed.

**C5 MI2 cold-start selection audit (2026-12-06):** [Full summary](research/MI2_C5_COLD_START_SUMMARY.json) records the verified private MI2 ZIP and archive member SHA-256 values, 110 room bundles, all 199 DCOS directory slots (162 linked/opened, 37 unused), 164 physical COST chunks, and all 7,193 declared selection slots. Counts: 3,719 empty, 257 no-drawable cold starts, 1,386 static, 938 repeating, 864 changing-then-hold, 10 intro-then-cycle, 12 decode failures and seven bounded-unexamined. 3,198 drawable, 1,812 changing, 161 costumes with drawable poses and 154 with changing sequences. The 12 failures are Costume 129's previously known truncated cel; seven long joint cursor periods exceed the 100,000-tick bound including second period. Two unlinked physical chunks in Rooms 36 and 37 are preserved by source offset and hash, not assigned invented costume IDs. Independent indexed/alpha pose audit reproduced all 4,667 MI1 reference slots and 51,970 hashes. Exact pinned native core fragments matched all 7,193 MI2 rows on 12 fields and 49,598 first-span pose hashes, no mismatches; 41,357 further recurrence ticks evaluated. Native v5 adapter added in 82c33cc, synthetic test in ff01f58, Windows CI #581 passed. Exact adapter and audit_archive executed on independently constructed inspector-shaped input, matching all 199 directory rows and 7,193 selection records. This is not a full private-fixture run of inspect_archive or installed CLI. CLI command from checkout: `python -m scummbucket.costume_pose_audit <MI2 ZIP> --output <new FIXTURE report path>`; inspect expected nonzero exit and reconcile the above diagnostics rather than silently ignoring them. Private overview ZIP contains seven sheets covering all 162 linked costumes, 161 visible representative poses and one explicit failure. All 6,724 sampled pose hashes checked. Representative max-opaque sample is navigation only; storage-room palette and cold-start poses are not necessarily original context. Nine existing MI2 costume annotations preserved verbatim, no production changes or new identities promoted. Original archive unchanged; no copyrighted media committed.

**C5 representative visual classification (2026-12-06):** [Candidate review](research/MI2_C5_CANDIDATE_REVIEW.json) records all 162 linked costumes following inspection of all seven overview sheets. Private archive/audit/overview hashes and ZIP CRC rechecked, all 161 visible representative pose locators matched the full audit; costume 129 retains explicit failure; 162 unique page/tile locations. Provisional browse categories: 121 character-related, 15 creature, 11 prop/component, six environmental effect, eight unclassified, one failed. Suggested visual families: 58 Guybrush-like, ten LeChuck-like, five Largo-like, two Elaine-like, two chef-like, three large blue-coat character, two grey creature; 55 compound/partial review flags. No new identities verified, no new production semantics. Compact metadata rows checked against private review via FNV32 246682958 (noncryptographic). Existing overlay's nine annotations preserved unchanged; only existing verified labels 16 and 76 remain verified. Carry forward historical evidence from M3/M4: costume 76 Room 9 actor 10 animation 6 facing 0 has 22 cursor ticks, 20 distinct anchored visuals, previous forced-entry trace 76 samples zero cursor mismatches, 100 ms median; costume 41 Room 12 actor 8 animation 6 facing 180 has four cursor ticks, three distinct anchored visuals, previous 67 samples zero cursor mismatches. Costume 16 Largo prior 320-snapshot persistent replay including three direction events matched, cold-start control 322 cursor mismatches; one post-turn actor draw matched 46,080 indices, cold control 368 pixels different. These are historical scoped observations, not new traces. C5 bounded technical and representative review ready for owner acceptance; exhaustive identity/context review, seven capped selections, 12 Costume 129 failures, two unlinked chunks, original palettes/timing and full installed CLI remain open. Previous CI #583 passed on 7fc1f12.

**C6 MI2 structural census begun:** [Census summary](research/MI2_C6_STRUCTURAL_CENSUS_SUMMARY.json) records 110 rooms, 1,145 unique room/object pairs, 1,145 OBIM and OBCD each, all paired, 1,047 stored IMxx states. 550 empty-image objects, 437 single-state, 158 multi-state. Every RMHD object count and IMHD image-state count matches observed records; zero structural count discrepancies. CYCL exists in all 110 rooms but only 21 have nonempty records, 127 records total including one zero engine delay. Independent bounded archive scan, no new native inspector execution or bitmap/mask decoding claim. Private report hashes and exact source locators retained, no game media committed. Multi-state or cycle records are candidates, not observed animation.

**Next concrete task (C6):** Reuse existing v5 inspector, scene_inventory and object-image decoding for a full bitmap/mask/placement/palette-intersection comparison on the MI2 fixture. Preserve known unsupported or malformed resources and compare against the new 1,047-state census. Prioritize already verified Woodtick/Room 9 and M6 Room 36 interaction/environmental cases rather than repeat deep engine research; use historical evidence with exact scope, and make a practical scene-ready sample only if needed. Then proceed to C7 audio and Font Studio; do not repeat completed M2 original hardware music research. Formal C1–C6 approval and full installed integration remain outstanding; no merge or production semantic promotion without approval.


### Known local Windows disassembly handoff

- Working tree: `F:\Dev\SCUMMBUCKET\SOURCE\ScummBucket-M5`.
- Original MI1 archive: `D:\old\monkey.zip` (read-only; fingerprint above).
- Known ScummVM Tools executable: `F:\Dev\SCUMMBUCKET\TOOLS\scummmmmm\descumm.exe`.
- Previously used invocation: `descumm -4 -o -h -i <temporary-script.bin>`.
- Use `V4Archive.open(r"D:\old\monkey.zip")` from `scummbucket.archive_v4`; select Object 539's `object_code` entry and Room 39 `room_script` entries 200, 201, 210 and 213. Slice each decrypted chunk from `archive.data[entry["source"]][entry["offset"]:entry["offset"] + entry["size"]]` into a unique temporary directory before invoking descumm.
- The five relevant binary chunks (Object 539 OC plus LS 200/201/210/213) have now been independently matched to the archive; exact offsets, lengths and SHA-256 values are in `docs/research/C1_MI1_PILOT.md` and the evidence register. The descumm executable SHA-256 is still not captured. Do not write temporary chunks or disassembly output into Git, and do not modify the original archive.
- The object-code table has entrypoint offsets 58, 65, 52 and 66 (fallback), relative to the 94-byte OC chunk. Full handler bodies are now decoded. The three earlier raw `1B 02` hits are confirmed as instruction operands in scripts 200/201. Script 210 contains the interaction response sequence; script 213 is a side-selective visibility cleanup routine, not an animation controller.

The priority is evidence quality, not the number of labels assigned.

## C6 Windows continuation checkpoint

[C6 completion and C7 handoff](research/C6_MI2_COMPLETION.md) records native Windows fixture validation at implementation commit
`c0dcba811e591da5d208457c01c72115789f7b33`. The native MI2 relationship
audit matched the independent structural totals for 110 rooms, 1,145 pairs,
1,047 decoded states and 127 cycles. It decoded 1,037 depth planes and
recorded visible palette-index overlap in 18 backgrounds and 29 object
states. The Room 64 zero-delay record remains explicit.

The checked-out MI1 and MI2 costume and relationship CLIs produced their
private reports. Representative Windows checks reused the existing Room 7,
9, 23 and 36 evidence. The private native-resolution Woodtick export and
Workbench round trip demonstrate an authored scene with independently
editable scenery, actors, palette and depth. The report scopes historical
and new validations and lists remaining evidence gaps.

Continue with C7 audio and font authoring using the original DOS hardware
renditions and existing native glyph exports. Keep media in FIXTURE.

## C7 Windows continuation checkpoint

[Audio and Font Studio](research/C7_AUDIO_FONT_STUDIO.md) records the
fixture-backed command-line workflows. Font Studio exports native glyph
media and installable-form TTF and CFF OTF, with explicit mapping and
a reversible private-use default. Native-size FreeType readback matched
2,272 glyph bitmaps and advances across both games and both formats.
Audio audition manifests link each playable WAV to its original DOS
rendition. The Windows smoke test exercised all four hardware paths.
C8 can surface the workflows in the Creative Workbench.

## C8 Windows continuation checkpoint

[Creative Workbench integration](research/C8_CREATIVE_WORKBENCH.md) records
the Windows fixture acceptance for individual room tracks, source-scoped
MI2 environmental evidence, native glyph preview and export, and hardware
auditions. The edited Woodtick project and compiled ZIP reproduced all
160 sampled RGBA frames after reopening. Continue C9 with broader evidence
and usability checks across verified scenes and relocated libraries.

## C9 Windows continuation checkpoint

[Workbench evidence and portability acceptance](research/C9_WORKBENCH_ACCEPTANCE.md)
records per-edition coverage and validates all 11,300 portable media
references across both DOS catalogues. The Workbench now links related MI2
room and object evidence in Explore, displays coverage denominators, and
can reopen an exact sibling ZIP with a relocated registered catalogue.
Windows checks reproduced the C8 Woodtick project, verified five native
MI1 maze viewports, and exercised project reopen for MI1 Room 58 and MI2
Rooms 9 and 36. The checkpoint is ready for bounded owner acceptance.


## C9 product audit continuation

Continue from the [product register](research/C9_PRODUCT_REGISTER.md) and
[defect register](research/C9_PRODUCT_DEFECTS.md). The v1 library overlay
now publishes supported C2 and C5 browsing suggestions alongside existing
verified claims. Older catalogues pick up these annotations when opened.
Catalogue bytes, scene dependency fingerprints and local annotations
remain independent of bundled semantic updates. The registers distinguish
earlier engine and reconstruction evidence from current product checks.

The current Workbench exposes standalone MI2 hardware auditions, mapped
Font Studio text, visual-period costume previews and inspected GIF loop
regions. The [Workbench guide](M6_WORKBENCH.md) describes the supported
entry points. Preserve sampled suggestions and existing verification
levels when extending coverage.
