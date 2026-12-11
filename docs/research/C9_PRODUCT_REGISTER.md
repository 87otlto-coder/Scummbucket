# C9 master product acceptance register

Baseline: `7eb358e`. Previous milestone evidence is recorded in the linked [C9 acceptance report](C9_WORKBENCH_ACCEPTANCE.md). Entries without a current retest remain untested. The [defect register](C9_PRODUCT_DEFECTS.md) documents confirmed product gaps and evidence limits.

## 6. Application installation, launch and update

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6.1 | Latest feature branch launches successfully. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.2 | Workbench starts through the documented command. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.3 | Required Python dependencies are installed correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.4 | Optional dependency requirements are understandable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.5 | FontTools functionality is discoverable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.6 | Audio synthesis dependencies are detectable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.7 | Windows Tcl/Tk functionality operates reliably. | M6 | Both | workbench.py | Works | Visible | Earlier callbacks | Major | Retained | Opened an isolated desktop profile and selected Largo | Desktop inspection | Partial |
| 6.8 | Missing dependencies produce actionable errors. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.9 | Previous installations can be updated safely. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.10 | Existing settings survive an update. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.11 | Existing project files remain compatible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.12 | Existing registered libraries remain compatible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.13 | Stale cache data is detected. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.14 | Updated asset classifications become available without manually deleting libraries. | C1, C2, C5 | Both | asset_library.py, curated_semantics.json | Works | Search and Inspector | Most research candidates were offline | Major | Bundled 231 suggested records | Existing catalogue and scoped overlay queries succeeded | Studio regression tests | Partial |
| 6.15 | Updating the code does not leave the owner using obsolete catalogue functionality. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 6.16 | Application version, branch and build information can be inspected. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 7. Game import and catalogue integrity

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7.17 | Import from original ZIP archives. | M6 | Both | workbench_import.py | Works | Import command exists | ZIP identity risk from mislabeled fixture | Major | Used verified MI1 files to build a new private ZIP | Both separate ZIP imports succeeded | zip-import-1.json and zip-import-2.json | Partial |
| 7.18 | Import from original game directories. | M5, M6 | Both | workbench_import.py | Works | Import entry exists | Prior import implementation | Major | Retained | Both loose editions imported and revalidated without errors at the workflow level | import-1.json and import-2.json | Partial |
| 7.19 | Import from supported individual resource files. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.20 | Register an existing portable catalogue. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.21 | Correctly identify the game and edition. | M5, M6 | Both | workbench_import.py | Works | Import entry exists | Prior import implementation | Major | Retained | Both loose editions imported and revalidated without errors at the workflow level | import-1.json and import-2.json | Partial |
| 7.22 | Detect invalid or incomplete game archives. | M6 | Both | workbench_import.py | Checked archive identity | Import error path | The fixture named mi1.zip identified as MI2 | Major | Used the original loose MI1 files for MI1 tests | Loose fixtures imported under their actual editions | Baseline log and import-1.json | Partial |
| 7.23 | Verify source archive fingerprints. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.24 | Detect changed source files. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.25 | Handle relocated original archives. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.26 | Detect missing catalogue media. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.27 | Prevent incompatible game resources from being silently combined. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.28 | Reimport or refresh an existing library safely. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.29 | Preserve user annotations during catalogue updates. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.30 | Prevent duplicate or conflicting library registrations. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.31 | Display useful import progress. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.32 | Keep the application responsive during import. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.33 | Report partial extraction and unsupported resources. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 7.34 | Ensure a cancelled or failed import does not leave a misleadingly complete catalogue. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 8. Asset intelligence and classification

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8.35 | C1 multi-axis asset intelligence model is integrated appropriately. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.36 | Existing production annotations are loaded. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.37 | MI1 C2 character candidates are available to the user. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.38 | MI1 C3 animation behavior records are available. | C3 | MI1 | workbench_playback.py | Bounded and complete analyses | Explore timing label | Full C3 register integration pending | Major | Expose current audited preview timing | Native C3 per-selection register overlay remains untested | Playback regression tests | Partial |
| 8.39 | MI1 C4 environmental relationships are available. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.40 | MI2 C5 character candidates are available. | C1, C2, C5 | Both | asset_library.py, curated_semantics.json | Works | Search and Inspector | Most research candidates were offline | Major | Bundled 231 suggested records | Existing catalogue and scoped overlay queries succeeded | Studio regression tests | Partial |
| 8.41 | MI2 C6 environmental relationships are available. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.42 | C7 audio and font classifications are available. | C7, C8 | MI2 | workbench_studio.py, workbench_assets.py | Works for sampled cues | Audio Studio and Music category | Manifest picker and unnamed cues | Major | Named cues, hardware search and render entry | Main Theme, Woodtick and cue 11 returned native outcomes | studio-validation.json and zip-audio-retest.json | Partial |
| 8.43 | Verified classifications remain distinct from suggested classifications. | C1, C2, C5 | Both | asset_library.py, curated_semantics.json | Works | Search and Inspector | Most research candidates were offline | Major | Bundled 231 suggested records | Existing catalogue and scoped overlay queries succeeded | Studio regression tests | Partial |
| 8.44 | Unclassified assets remain discoverable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.45 | Unsupported and failed resources remain discoverable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.46 | Personal annotations take appropriate precedence. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.47 | Classification updates preserve personal annotations. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.48 | Search supports classification, identity, role, game and verification status. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.49 | Character groups can contain multiple related costume resources. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.50 | Compound character costumes are clearly distinguished from standalone actors. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.51 | Environmental costumes appear in appropriate scenery categories. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.52 | Creatures, effects, props and character components are distinguishable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.53 | Room object relationships are exposed. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.54 | Animation behavior classifications are exposed. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 8.55 | Audio hardware variants are exposed. | C7, C8 | MI2 | workbench_studio.py, workbench_assets.py | Works for sampled cues | Audio Studio and Music category | Manifest picker and unnamed cues | Major | Named cues, hardware search and render entry | Main Theme, Woodtick and cue 11 returned native outcomes | studio-validation.json and zip-audio-retest.json | Partial |
| 8.56 | Fonts are classified as fonts rather than generic images. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 9. Character browser and costume organisation

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9.57 | Browse characters by meaningful names where available. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.58 | Browse suggested character families. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.59 | Expand a character group into its costume variants. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.60 | Browse all costumes independently. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.61 | Identify the source game and edition. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.62 | Show representative thumbnails. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.63 | Choose different animation selections. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.64 | Choose supported facing directions. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.65 | Identify incomplete or compound costumes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.66 | Identify static-only assets. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.67 | Show whether initialization is required. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.68 | Distinguish a verified identity from a visual suggestion. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.69 | Search by costume ID. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.70 | Search by animation label. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.71 | Search by character name and group. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.72 | Add characters or individual selections directly to a scene. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 9.73 | Display meaningful diagnostics for unavailable animations. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 10. Character animation and persistent limb state

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10.74 | Genuine repeating sequences repeat indefinitely when Repeat is enabled. | C3, C5 | Both | workbench_playback.py | Works on complete sampled tracks | Explore controls | Playback used joint cursor period | Major | Use shortest confirmed visual recurrence | Synthetic 600 ms cursor period produces 200 ms repeated visual period | test_workbench_playback.py | Partial |
| 10.75 | A short repeating action does not wait for an unrelated six-second preview window before repeating. | C3, C5 | Both | workbench_playback.py | Works on complete sampled tracks | Explore controls | Playback used joint cursor period | Major | Use shortest confirmed visual recurrence | Synthetic 600 ms cursor period produces 200 ms repeated visual period | test_workbench_playback.py | Partial |
| 10.76 | The actual visual period is used where established. | C3, C5 | Both | workbench_playback.py | Works on complete sampled tracks | Explore controls | Playback used joint cursor period | Major | Use shortest confirmed visual recurrence | Synthetic 600 ms cursor period produces 200 ms repeated visual period | test_workbench_playback.py | Partial |
| 10.77 | Cursor periods and visible frame periods remain distinguishable. | C3, C5 | Both | workbench_playback.py | Works on complete sampled tracks | Explore controls | Playback used joint cursor period | Major | Use shortest confirmed visual recurrence | Synthetic 600 ms cursor period produces 200 ms repeated visual period | test_workbench_playback.py | Partial |
| 10.78 | Intro sequences play once when appropriate. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.79 | Genuine terminal holds remain terminal holds by default. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.80 | Users can explicitly restart or repeat one-shot sequences. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.81 | Authored one-shot repetition is labelled accordingly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.82 | Static selections are clearly labelled. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.83 | Play, pause, restart and step controls work. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.84 | Scrubbing displays the correct pose. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.85 | Playback speed controls work. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.86 | Different directions render correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.87 | Mirrored sprites retain correct geometry. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.88 | Frame anchors remain stable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.89 | Transparent pixels remain transparent. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.90 | Palette handling is consistent. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.91 | Switching selections does not leave obsolete frames visible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.92 | Long periods do not freeze the application. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.93 | Preserve existing verified initialization recipes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.94 | Carry persistent limb state between authored actions. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.95 | Restore hidden or inherited limbs correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.96 | Handle direction changes independently of animation selection. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.97 | Preserve the last applicable selection for each limb. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.98 | Distinguish a raw cold-start selection from an initialized preview. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.99 | Expose initialization-dependent behavior in the browser. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.100 | Provide an appropriate initialization or action-sequence control. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 10.101 | Preserve the original raw selection for research. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 11. Background and room browsing

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 11.102 | All supported native backgrounds are accessible. | M4, M5 | Both | workbench_import.py, asset_library.py | Works | Room previews | Prior portable coverage | Major | Retained | Decoded 81 MI1 and 110 MI2 fresh-library room backgrounds | import-1.json and import-2.json | Partial |
| 11.103 | Room thumbnails load correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.104 | Room identity and resource ID are visible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.105 | Native dimensions are correct. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.106 | Original palettes are applied correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.107 | Native pixel geometry is preserved. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.108 | Integer zoom remains sharp. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.109 | Wide panoramas are fully accessible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.110 | Camera viewport and image zoom are separate. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.111 | Pan controls work. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.112 | Static and animated previews are distinguishable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.113 | Raw and assembled room configurations are distinguishable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.114 | Characters can be excluded from environmental previews. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.115 | Environmental actors can remain included. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.116 | Foreground layers remain visible where appropriate. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 11.117 | Unsupported room variants are reported accurately. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 12. Environmental animation and scenery

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 12.118 | Palette-driven background animation. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.119 | Palette-driven object animation. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.120 | Alternate image states. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.121 | Verified object-state sequences. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.122 | Environmental costumes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.123 | Ambient creatures and effects. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.124 | Script-controlled scenery where previously reconstructed. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.125 | Foreground depth masking. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.126 | Moving scenery where supported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.127 | Scrolling and panorama effects. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.128 | Independently selectable scenery components. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.129 | Alternate room configurations. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.130 | Conditional environmental behavior where evidence exists. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 12.131 | Original runtime behavior distinguished from authored previews. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 13. Object assets and depth masking

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 13.132 | All MI1 object records are accounted for. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.133 | All MI2 object records are accounted for. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.134 | Empty image records remain visible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.135 | Individual image states are selectable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.136 | State identifiers are preserved. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.137 | Native position and dimensions are available. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.138 | Object previews use the correct palette. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.139 | Transparency is preserved. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.140 | Transparent strips decode correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.141 | Depth masks are exposed separately from alpha. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.142 | Object bounds are preserved when extending beyond a room. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.143 | Clipping is correct. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.144 | Multiple depth planes remain accessible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.145 | Objects can be added independently to scenes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.146 | Object visibility can be edited. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.147 | Object state changes can be authored. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.148 | Foreground occlusion can be enabled or disabled. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.149 | Changes to scenery do not unexpectedly corrupt depth masking. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 13.150 | The depth-mask policy is clearly documented when a component is hidden. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 14. Audio Studio — critical remediation

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 14.151 | A clearly visible Audio or Music area exists. | C7, C8 | MI2 | workbench_studio.py, workbench_assets.py | Works for sampled cues | Audio Studio and Music category | Manifest picker and unnamed cues | Major | Named cues, hardware search and render entry | Main Theme, Woodtick and cue 11 returned native outcomes | studio-validation.json and zip-audio-retest.json | Partial |
| 14.152 | Music does not disappear among unclassified resources. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.153 | Sound effects can be browsed separately. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.154 | All sound resources remain available through an All Audio category. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.155 | Unknown audio resources remain discoverable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.156 | Audio can be searched by resource ID. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.157 | Audio can be searched by cue name where identified. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.158 | Audio can be filtered by supported hardware rendition. | C7, C8 | MI2 | workbench_studio.py, workbench_assets.py | Works for sampled cues | Audio Studio and Music category | Manifest picker and unnamed cues | Major | Named cues, hardware search and render entry | Main Theme, Woodtick and cue 11 returned native outcomes | studio-validation.json and zip-audio-retest.json | Partial |
| 14.159 | Audio can be filtered by playback availability. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.160 | Audio can be filtered by music, sound effect, ambience and other supported roles. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.161 | Hardware renditions are correctly identified. | C7, C8 | MI2 | workbench_studio.py, workbench_assets.py | Works for sampled cues | Audio Studio and Music category | Manifest picker and unnamed cues | Major | Named cues, hardware search and render entry | Main Theme, Woodtick and cue 11 returned native outcomes | studio-validation.json and zip-audio-retest.json | Partial |
| 14.162 | Native rendition provenance is preserved. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.163 | Supported renditions can be rendered. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.164 | Absent hardware renditions are explicitly identified. | C7, C8 | MI2 | workbench_studio.py, workbench_assets.py | Works for sampled cues | Audio Studio and Music category | Manifest picker and unnamed cues | Major | Named cues, hardware search and render entry | Main Theme, Woodtick and cue 11 returned native outcomes | studio-validation.json and zip-audio-retest.json | Partial |
| 14.165 | Missing synthesizer dependencies are explicitly identified. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.166 | Failed synthesis is reported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.167 | A user can choose the hardware rendition before playback. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.168 | Changing hardware selects the correct audio. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.169 | Cached audio is linked to the correct source fingerprint. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.170 | Incorrect General MIDI substitutions are not used. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.171 | Play. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.172 | Pause and resume where supported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.173 | Stop. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.174 | Restart. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.175 | Playback position. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.176 | Duration. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.177 | Seeking where technically supported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.178 | Volume. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.179 | Hardware selection. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.180 | Repeat. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.181 | Export. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.182 | Clear playback and rendering status. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.183 | Export supported native music resources. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.184 | Export MIDI renditions where applicable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.185 | Export authentic rendered WAV. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.186 | Export MP3 where a suitable encoder is available. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.187 | Preserve the selected hardware rendition. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.188 | Preserve provenance and cue identity. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.189 | Export individual music tracks. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.190 | Export selected audio collections. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 14.191 | Reuse established Woodtick suite and transition reconstruction capabilities. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 15. Font Studio

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 15.192 | Fonts appear in a dedicated browse category. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.193 | All 12 fonts are discoverable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.194 | Native glyph atlases load correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.195 | Individual glyphs can be inspected. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.196 | Native glyph colours are preserved. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.197 | Transparency is preserved. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.198 | Glyph offsets and advances are preserved. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.199 | Unknown character mappings remain visible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.200 | Source-code values remain accessible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.201 | Verified Unicode mappings are supported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.202 | Users can type ordinary text using supported mappings. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.203 | Users are not required to enter decimal character codes for basic text composition. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.204 | Missing mappings produce useful feedback. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.205 | Text can be rendered at native resolution. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.206 | Text can be rendered at integer scales. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.207 | Transparent text PNGs can be exported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.208 | Font atlases can be exported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.209 | Individual glyphs can be exported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.210 | TTF export works. | C7 | MI2 | font_studio.py | Works | Font Studio | Existing outline export | Major | Retained | Mapped text produced TTF and OTF | studio-validation.json | Partial |
| 15.211 | OTF export works. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.212 | Generated outlines remain distinguishable from original bitmap glyphs. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.213 | Monochrome font limitations are explicit. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 15.214 | Exported font geometry and spacing match the intended native rendering. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 16. Creative Workbench usability

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16.215 | Main areas are clearly identifiable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.216 | Explore, Create and Export are easy to discover. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.217 | Audio and Font Studio are easy to discover. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.218 | Game switching is clear. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.219 | Library switching is clear. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.220 | Asset categories are meaningful. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.221 | Search returns useful results. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.222 | Filters work as expected. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.223 | Empty categories explain why they are empty. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.224 | The selected asset remains obvious. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.225 | Important actions are not hidden behind obscure context menus. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.226 | Preview controls are consistent. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.227 | Error messages are understandable. | M6 | Both | workbench_errors.py | Prior callback evidence | Error banner and detail view | Clarity review pending | Major | Existing diagnostics retained | Error message readability remains untested | Earlier C9 acceptance report | Untested |
| 16.228 | The interface works at normal Windows display scaling. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.229 | Dialogs remain visible and usable on typical desktop resolutions. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.230 | Keyboard navigation works. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 16.231 | Frequently used actions do not require excessive clicks. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 17. Scene creation and composition

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 17.232 | Start a scene from a room. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.233 | Start a scene from an animated environment. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.234 | Start a scene from an existing compiled package. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.235 | Add a character. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.236 | Add an environmental costume. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.237 | Add an object. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.238 | Add an independently decoded image state. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.239 | Drag assets onto the canvas. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.240 | Move layers. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.241 | Reposition scenery. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.242 | Change animation selection. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.243 | Change facing direction. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.244 | Change scale. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.245 | Change visibility. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.246 | Lock layers. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.247 | Duplicate layers. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.248 | Rename layers. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.249 | Delete authored layers. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.250 | Reorder layers. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.251 | Change depth. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.252 | Configure mask occlusion. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.253 | Preserve palette fidelity. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.254 | Edit camera position. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.255 | Configure viewport dimensions. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.256 | Compose panoramic scenes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.257 | Use assets from both games in one scene where supported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.258 | Position changes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.259 | Layer additions. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.260 | Layer removals. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.261 | Visibility. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.262 | Scale. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.263 | Layer ordering. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.264 | Animation changes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.265 | Waypoint changes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.266 | Camera changes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 17.267 | Other supported editable scene properties. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 18. Timeline and authored animation

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 18.268 | Timeline playback. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.269 | Pause. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.270 | Restart. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.271 | Scrub. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.272 | Step forward and backward. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.273 | Scene duration. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.274 | Per-layer animation timing. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.275 | Layer phase offsets. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.276 | Repeat behavior. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.277 | One-shot behavior. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.278 | Independent actor animation clocks. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.279 | Waypoint positioning. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.280 | Walking animation during movement. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.281 | Idle animation during stationary periods. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.282 | Facing travel direction. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.283 | Patrol routes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.284 | Authored waits. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.285 | Camera keyframes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.286 | Palette motion. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 18.287 | Environmental animation alongside character animation. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 19. Looping and seamless exports

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 19.288 | Repeat controls operate correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.289 | Genuine loops repeat continuously. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.290 | Intro sequences are handled correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.291 | Loop start and end can be selected. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.292 | Loop duration is understandable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.293 | Loop Inspector shows useful results. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.294 | Endpoint differences are accurately reported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.295 | Camera paths can close correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.296 | Character paths can close correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.297 | Palette cycles can close correctly where possible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.298 | Combined layer periods are considered. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.299 | Suggested loop durations are valid. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.300 | Long joint periods remain bounded and clearly documented. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.301 | Strict seamless mode rejects incompatible boundaries. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.302 | Creative seamless mode identifies authored techniques. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.303 | Standard repeat does not falsely claim pixel-perfect seams. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.304 | Default intended wallpaper exports loop continuously. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.305 | GIF repeat metadata is written correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.306 | Finite repeat counts work where supported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.307 | One-shot exports can remain one-shot. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.308 | Encoded frame durations match the requested timeline. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.309 | Repeated identical frames consolidate correctly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.310 | Nonadjacent repeated frames are not incorrectly removed. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.311 | GIF playback does not acquire unintended terminal pauses. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.312 | The final frame is not duplicated unnecessarily. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 19.313 | The encoded GIF is reopened and checked. | M6, C9 | Both | scene_gif.py | Works | Export and Loop Inspector | Whole-scene GIF path only | Major | Added inspected-region GIF option | Reopened two project GIFs and a strict lava loop | project-gif-retest.json and lava-loop.json | Partial |

## 20. Project saving, reopening and portability

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20.314 | Save editable projects. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.315 | Save As. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.316 | Reopen saved projects. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.317 | Preserve all layer properties. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.318 | Preserve actor initialization. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.319 | Preserve animation choices. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.320 | Preserve asset source identities. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.321 | Preserve camera configuration. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.322 | Preserve timeline configuration. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.323 | Preserve loop settings. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.324 | Preserve component visibility. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.325 | Preserve depth masks. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.326 | Preserve audio and text references if implemented. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.327 | Preserve mixed-game asset references. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.328 | Recover unsaved projects. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.329 | Open older supported projects. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.330 | Detect missing project dependencies. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.331 | Detect changed catalogue fingerprints. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.332 | Offer a meaningful recovery path when an archive moves. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.333 | Reject invalid or incompatible source substitutions. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 20.334 | Avoid corrupting existing projects during failed saves. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 21. Export and wallpaper generation

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 21.335 | Native-resolution PNG. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.336 | Transparent individual sprite PNG. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.337 | Individual object-state PNG. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.338 | Separate layer exports. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.339 | Sprite sheets. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.340 | PNG frame sequences. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.341 | Animated GIF. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.342 | Compiled scene ZIP. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.343 | Editable scene recipe. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.344 | Provenance manifest. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.345 | Native-resolution export. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.346 | Integer nearest-neighbor scaling. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.347 | Correct aspect ratio. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.348 | Transparent edges remain clean. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.349 | Layer positions scale consistently. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.350 | Animation frames do not wobble due to inconsistent scaling. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.351 | Depth masks scale consistently. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.352 | Camera framing remains correct. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.353 | Panoramic exports preserve their intended width. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.354 | BigR can be detected when installed. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.355 | Supported export operations work. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.356 | ScummBucket remains usable without BigR. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.357 | Missing or incompatible BigR versions produce useful diagnostics. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.358 | BigR does not reinterpret source assets incorrectly. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.359 | Layer alignment remains correct. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 21.360 | Native ScummBucket export remains available. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 22. Performance, stability and error handling

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 22.361 | Large libraries remain responsive. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.362 | Switching assets remains responsive. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.363 | Searching and filtering are fast enough for ordinary use. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.364 | Long animations do not block the interface. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.365 | Playback remains reasonably smooth. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.366 | Background work does not freeze the application. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.367 | Import progress is visible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.368 | Audio rendering progress is visible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.369 | Export progress is visible. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.370 | Cancellation behaves safely. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.371 | Repeated imports do not leak excessive resources. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.372 | Repeated playback does not accumulate audio processes. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.373 | Memory use remains bounded. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.374 | Missing files do not crash the application. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.375 | Invalid assets do not crash the application. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.376 | Malformed resources produce diagnostics. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.377 | Failed exports do not produce misleading success messages. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.378 | Application shutdown is reliable. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |
| 22.379 | Projects recover after an unexpected shutdown where supported. | — | DOS VGA scope | — | — | — | — | — | — | — | — | Untested |

## 23. Comprehensive regression validation

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## 24. Required end-to-end product acceptance workflows

| ID | Requirement / expected result | Milestone | Game / edition | Implementation | Engine | UI | Initial | Severity | Remediation | Retest | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 24.380 | Workflow A — Fresh MI1 installation | M5, C3, C4 | MI1 | workbench_import.py, workbench.py | Works in sampled checks | Commands present | Prior fixture scenes | Major | Retained | Fresh library loads 81 rooms. Forest callback save and reopen matched 96 samples. Lava excerpt exported separately. | import-1.json, project-gif-retest.json, lava-loop.json | Partial |
| 24.381 | Workflow B — Fresh MI2 installation | M4, C6, C8 | MI2 | workbench_import.py, workbench.py | Works in sampled checks | Commands present | Prior fixture scenes | Major | Retained | Fresh library loads 110 rooms. Woodtick callback reopen matched 160 samples. | import-2.json and project-gif-retest.json | Partial |
| 24.382 | Workflow C — Character playback | C2, C3, C5 | Both | workbench_playback.py, workbench_costume_state.py | Five MI1 reference recipes match | Costume picker and preview | Largo default facing displayed a static pose | Major | Candidate overlay, initialized default and visual-period timing | All five MI1 recipes match reference samples; Largo visible inspection | mi1-init-retest.json and desktop inspection | Partial |
| 24.383 | Workflow D — Music playback | M2, C7 | MI2 | workbench_studio.py | Sample WAVs validated | Audio Studio | External manifest needed | Blocker | Render from matched source inside Workbench | Exported theme, Woodtick and cue 11 WAVs. Windows playback API accepted theme outputs. | studio-validation.json and zip-audio-retest.json | Partial |
| 24.384 | Workflow E — Woodtick music | M2, C7 | MI2 | workbench_studio.py | Sample WAVs validated | Audio Studio | External manifest needed | Blocker | Render from matched source inside Workbench | Exported theme, Woodtick and cue 11 WAVs. Windows playback API accepted theme outputs. | studio-validation.json and zip-audio-retest.json | Partial |
| 24.385 | Workflow F — Sound effects | M2, C7 | MI2 | workbench_studio.py | Sample WAVs validated | Audio Studio | External manifest needed | Blocker | Render from matched source inside Workbench | Exported theme, Woodtick and cue 11 WAVs. Windows playback API accepted theme outputs. | studio-validation.json and zip-audio-retest.json | Partial |
| 24.386 | Workflow G — Font composition | C7 | MI2 | workbench_studio.py, font_studio.py | Works for mapped glyphs | Font Studio | Decimal codes only | Major | Mapped text entry | Exported Scumm as transparent PNG and TTF/OTF | studio-validation.json | Partial |
| 24.387 | Workflow H — Mixed-game composition | M6, C3 | Both | workbench_editor.py, workbench_sources.py | Works for tested composition | Create and Export callbacks | Prior mixed-game project evidence | Major | Added restored MI1 variant to MI2 Woodtick | Added, undid, redid, saved, reopened with 160 matching samples and exported 148-frame GIF | mixed-profile-retest.json | Partial |
| 24.388 | Workflow I — Seamless wallpaper | M6, C9 | MI1 | workbench_loop_ui.py, workbench_loops.py | Strict region export verified | Loop Inspector | Inspected region available only as PNG frames | Major | Added looping GIF for inspected interval | Reopened 16-frame 1440 ms strict lava GIF. Mixed actor and environment strict seam remains untested. | lava-loop.json | Partial |
| 24.389 | Workflow J — Existing library upgrade | C1, C2, C5, C8 | Both | asset_library.py, workbench_assets.py | Overlay applies independently of media | Older portable catalogues open | Most costume suggestions disconnected | Major | Bundled metadata without cache migration | Copied profile retained personal annotation and mounted existing libraries; opened, saved and exported mixed scene | mixed-profile-retest.json and project-gif-retest.json | Partial |


## Inventory reconciliation

| Measure | MI1 DOS VGA floppy | MI2 DOS VGA | Evidence |
| --- | --- | --- | --- |
| Physical rooms and native backgrounds | 83 physical, 81 loaded | 110 physical, 110 loaded | C6 and fresh import reports |
| Linked costumes and declared selections | 120 and 4,667 | 162 and 7,193 | C2 and C5 |
| Audited drawable cold starts | 1,887 | 3,198 | C3 and C5. Older MI2 package count of 3,205 includes seven selections outside the audit bound. |
| Object pairs | 939 | 1,145 | Fresh import reports |
| Object imagery | 606 decoded, 333 empty; five mask failures | 1,047 stored states, 550 empty records | C6 native audit. State count differs from the number of object records. |
| Palette-cycle records | Existing C4 evidence | 127 | C6 census |
| Fonts | 4 | 8 | Fresh import reports |
| Sound inventory | 109 located; 124 catalogue records | 254 directory slots; 199 located and catalogued | C6 and fresh import reports. Directory, located and playable denominators differ. |

The fresh import receipts record eight MI1 decode failures and 317 unavailable
costume selections. The MI2 receipt records zero room/object/font/audio media
failures counted by that importer and 269 unavailable costume selections.
The older C6 counts remain the structural reference for masks, malformed
selections and bounds.
