# C9 product defects and evidence

The sprint starts at `7eb358e`, the verified head of draft PR #33.
The [master register](C9_PRODUCT_REGISTER.md) retains the remaining acceptance
items. The [earlier C9 checkpoint](C9_WORKBENCH_ACCEPTANCE.md) provides native
scene, relocation and coverage evidence. Those checks are distinct from the
current desktop, callback and file verification below.

| Defect | Severity | Initial evidence | Change and retest | Status |
| --- | --- | --- | --- | --- |
| C9-01. MI2 music required an external audition manifest | Blocker | Explore's hardware action immediately opened a JSON file picker | Audio Studio renders from a matching DOS folder or ZIP. Loose fixtures produced validated WAVs for Main Theme, Woodtick and cue 11. The ZIP run verified theme WAVs, with accepted Windows playback calls for AdLib, MT-32 and PC Speaker. | Fixed for tested MI2 cues. Listening remains open. |
| C9-02. Well-evidenced MI2 cues were hard to find | Major | Music category depended on existing semantic tags. Cues 154 and 101 lacked bundled names. | Scoped music names and native-hardware search work against the old MI2 catalogue. The source variants remain separately labelled. | Fixed for the named cues. |
| C9-03. Most C2/C5 visual review was disconnected | Major | Research registers explicitly described review data outside the production overlay. | Bundled 231 review suggestions. Prior verified and suggested entries were retained. Synthetic tests confirm grouping and unchanged verification. | Fixed for published suggestions. Ambiguous records remain. |
| C9-04. Explore repeat used the longer cursor recurrence | Major | Preview loop endpoints came from the joint limb cursor period even when full sampled pixels recurred sooner. | Preview uses the shortest confirmed repeating visual section. The cursor period stays visible. Test covers 200 ms visual and 600 ms cursor recurrence. Bounded selections keep their bound. | Fixed in Explore for complete sampled periods. |
| C9-05. Font Studio required decimal glyph codes | Major | Existing dialog offered decimal slots plus an export mapping. | The same explicit Unicode map now drives custom text preview and export. MI2 Font 4 produced a transparent `Scumm` preview PNG and TTF/OTF. | Fixed for mapped glyphs. |
| C9-06. Verified loop regions could only export PNG sequences | Major | Whole-scene GIF export did not consume the Loop Inspector's selected region. | Added region GIF export. Test reopens the encoded half-open region and checks strict rejection. Reopened the strict MI1 Room 39 90–1530 ms palette excerpt with 16 frames, 1,440 ms duration and infinite repeat metadata. | Fixed for tested loop boundaries. |
| C9-07. Default costume selection may be static or incomplete | Major | Visible Workbench opened Largo at animation 1, facing 0°, as a labelled static pose. C3/C5 and M4 record additional inherited-limb limitations. | Existing initialized choices remain available when supported. Arbitrary initialization and direction-transition authoring require additional work. | Partial. |
| C9-08. Audio coverage varies by cue and hardware | Major | Portable sound count includes raw or unrendered resources. Theme has no Sound Blaster PCM. Woodtick 101 lacks PC Speaker and Sound Blaster variants. | Explicit per-hardware results. Cue 11 has four playable outputs, including native Sound Blaster PCM. MI1 hardware capture workflows and Woodtick's interactive suite still lack direct render controls. | Partial. |
| C9-09. Delayed forest effects and other runtime behavior are inaccessible | Major | MI1 Room 58 verified entry configurations are static. Delayed costume 114 effects come from original room scripts. | Reopened the verified static forest scene and confirmed 96 identical samples across saves. | Outstanding runtime reconstruction. |
| C9-10. Some creative exports remain outside Workbench | Enhancement | Standalone engine tools cover extra video and audio workflows. Workbench Export supports compiled ZIP, GIF and PNG sequence. | Captured in the register. Text and audio timeline layers, general video export and the BigR desktop workflow still need product coverage. | Open. |

## Current retest

- The final Windows suite ran 364 cases with 363 passed and one skipped
  because symlink creation was unavailable. Both private originals, the
  corrected private Room 23 trace, real descumm, Pillow and FontTools were
  enabled. The first baseline invocation used a mislabeled MI1 ZIP and a raw
  palette log. The corrected invocation used the loose MI1 fixture and trace
  JSON. Earlier unsuccessful logs are retained.
- Both fresh directory imports succeeded in separate caches. All 81 MI1 and
  110 MI2 room PNGs decoded. Reimport verified and reused both caches. The
  working originals are the files in the identified DOS game directories.
  The loose MI1 directory is the reliable MI1 fixture for these checks.
- Open, Save As, Close, Reopen and Export callbacks matched all 96 sampled
  frames for MI1 Forest 202 and all 160 for MI2 Woodtick. Forest is static
  and encoded as one held GIF frame. Woodtick produced 131 distinct samples
  and 135 GIF frames over eight seconds. Both GIFs reopened with repeat
  metadata. Strict seamless verification applies to the separate MI1 lava
  excerpt.
- The visible desktop opened an isolated portable profile and rendered
  Largo's static pose. Callback and file-level verification cover additional
  actions. Full mouse and keyboard journeys A–J, audible listening,
  extended playback stability, and exhaustive per-selection desktop tests
  remain acceptance work.
- Private evidence is under `FIXTURE/OUTPUT/C9/product-audit-20261206-180827`
  and `FIXTURE/REPORTS/C9/run-20261206-180525`. The reports contain the
  Windows logs, archive and render evidence, project frame hashes and
  callback replay. Keep original and generated media outside source control.
