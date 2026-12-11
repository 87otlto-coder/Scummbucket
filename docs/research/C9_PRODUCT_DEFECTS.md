# C9 product defects and evidence

The sprint starts at `7eb358e`, the verified head of draft PR #33.
The [master register](C9_PRODUCT_REGISTER.md) retains the remaining acceptance
items. The [earlier C9 checkpoint](C9_WORKBENCH_ACCEPTANCE.md) provides native
scene, relocation and coverage evidence. Those checks are distinct from the
current desktop, callback and file verification below.

| Defect | Severity | Initial evidence | Change and retest | Status |
| --- | --- | --- | --- | --- |
| C9-01. MI2 music required an external audition manifest | Blocker | Explore's hardware action immediately opened a JSON file picker | Audio Studio renders from a matching DOS folder or ZIP. Loose fixtures produced validated WAVs for Main Theme, Woodtick and cue 11. The ZIP run verified theme WAVs, with accepted Windows playback calls for AdLib, MT-32 and PC Speaker. | Fixed for tested MI2 cues. Listening remains open. |
| C9-02. Well-evidenced MI2 cues were hard to find | Major | Music category depended on existing semantic tags. Cues 154 and 101 lacked bundled names. | Scoped music names and native-hardware search work against the old catalogues. Six related cues appear in the Woodtick search with verified or suggested status as appropriate. The source variants remain separately labelled. | Fixed for the named cues. |
| C9-03. Most C2/C5 visual review was disconnected | Major | Research registers explicitly described review data outside the production overlay. | Bundled 231 review suggestions. Prior verified and suggested entries were retained. Synthetic tests confirm grouping and unchanged verification. | Fixed for published suggestions. Ambiguous records remain. |
| C9-04. Explore repeat used the longer cursor recurrence | Major | Preview loop endpoints came from the joint limb cursor period even when full sampled pixels recurred sooner. | Preview uses the shortest confirmed repeating visual section. The cursor period stays visible. Test covers 200 ms visual and 600 ms cursor recurrence. Bounded selections keep their bound. | Fixed in Explore for complete sampled periods. |
| C9-05. Font Studio required decimal glyph codes | Major | Existing dialog offered decimal slots plus an export mapping. | The same explicit Unicode map now drives custom text preview and export. MI2 Font 4 produced a transparent `Scumm` preview PNG and TTF/OTF. | Fixed for mapped glyphs. |
| C9-06. Verified loop regions could only export PNG sequences | Major | Whole-scene GIF export did not consume the Loop Inspector's selected region. | Added region GIF export. Test reopens the encoded half-open region and checks strict rejection. Reopened the strict MI1 Room 39 90–1530 ms palette excerpt with 16 frames, 1,440 ms duration and infinite repeat metadata. | Fixed for tested loop boundaries. |
| C9-07. Default costume selection may be static or incomplete | Major | Visible Workbench opened Largo at animation 1, facing 0°, as a labelled static pose. C3/C5 and M4 record additional inherited-limb limitations. | Connected five verified MI1 recipes and retained Largo recipes. Explore defaults to an initialized variant when available. All five MI1 reference counts matched on the older portable catalogue. Arbitrary initialization and direction-transition authoring remain limited. | Partial. |
| C9-08. Audio coverage varies by cue and hardware | Major | Portable sound count includes raw or unrendered resources. Theme has no Sound Blaster PCM. Woodtick 101 lacks PC Speaker and Sound Blaster variants. | Explicit per-hardware results. Cue 11 has four playable outputs, including native Sound Blaster PCM. MI1 hardware capture workflows and Woodtick's interactive suite still lack direct render controls. | Partial. |
| C9-09. Delayed forest effects and other runtime behavior are inaccessible | Major | MI1 Room 58 verified entry configurations are static. Delayed costume 114 effects come from original room scripts. | Reopened the verified static forest scene and confirmed 96 identical samples across saves. | Outstanding runtime reconstruction. |
| C9-10. Authored Woodtick object 42 displays a magenta rectangle | Major | The earlier release review and current desktop inspection reproduce the rectangle when the authored object is visible. | Rendering without the authored object 42 removes the rectangle. The curated showcase already hides it and preserves the original object state for inspection. | Use the curated showcase. Native placement or state remains unresolved. |
| C9-11. Some creative exports remain outside Workbench | Enhancement | Standalone engine tools cover extra video and audio workflows. Workbench Export supports compiled ZIP, GIF and PNG sequence. | Captured in the register. Text and audio timeline layers, general video export and the BigR desktop workflow still need product coverage. | Open. |

## Current retest

- The final Windows suite ran 366 cases with 365 passed and one skipped
  because symlink creation was unavailable. Both private originals, the
  corrected private Room 23 trace, real descumm, Pillow and FontTools were
  enabled. The first baseline invocation used a mislabeled MI1 ZIP and a raw
  palette log. The corrected invocation used the loose MI1 fixture and trace
  JSON. Earlier unsuccessful logs are retained.
- Both fresh directory and ZIP imports succeeded in separate caches. All 81 MI1 and
  110 MI2 room PNGs decoded. Reimport verified and reused both caches. The
  working originals are the files in the identified DOS game directories.
  The MI1 ZIP retest used a new private archive made from the verified loose files.
- Open, Save As, Close, Reopen and Export callbacks matched all 96 sampled
  frames for MI1 Forest 202 and all 160 for MI2 Woodtick. Forest is static
  and encoded as one held GIF frame. Woodtick produced 131 distinct samples
  and 135 GIF frames over eight seconds. Both GIFs reopened with repeat
  metadata. Strict seamless verification applies to the separate MI1 lava
  excerpt.
- The visible desktop opened an isolated portable profile and rendered
  Largo's static pose. The updated desktop profile displayed the named MI2
  theme, changed Play to Stop, and opened Audio Studio from the Inspector.
  Screenshots of those audio screens are in the private output directory.
  Callback and file-level verification cover additional
  actions. Full mouse and keyboard journeys A–J, audible listening,
  extended playback stability, and exhaustive per-selection desktop tests
  remain acceptance work.
- An old-profile copy retained an injected personal annotation through
  restoring both portable libraries and saving a mixed-game project. The
  mixed project added initialized MI1 Guybrush to MI2 Woodtick, undid and
  redid the addition, matched 160 RGBA samples after reopen, and encoded a
  148-frame repeating GIF, both with the earlier C8 source and with the
  curated Woodtick showcase. The added costume's initialization remained
  attached to its source role. All five MI1 reference recipes matched the
  C3 cursor periods, visible-pose counts and nonblank coverage. The current
  desktop timer wrapped the 1,700 ms Guybrush preview seven times in 12 seconds.
- BigR detection and export are absent from the audited branch. The adapter
  and tests remain on the separate `feature/bigr-optional-export` branch.
  Native Workbench export continued without BigR. Current branch review
  does not establish external adapter render parity.
- The local FFmpeg build encoded the curated mixed-game export as an
  eight-second H.264 MP4 at 784 × 144 with 148 frames. This is a visual-only
  external conversion check using the exported GIF. Workbench still has no
  video export entry point.
- Private evidence is under `FIXTURE/OUTPUT/C9/product-audit-20261206-180827`
  and `FIXTURE/REPORTS/C9/run-20261206-180525`. The reports contain the
  Windows logs, archive and render evidence, project frame hashes and
  callback replay. Keep original and generated media outside source control.


## Acceptance recommendation

Review the two original DOS editions in a private Windows preview using the
[quick start](../M6_WORKBENCH.md#quick-start), the curated Woodtick showcase,
and the verified MI1 lava excerpt. Keep the master register open for audible
owner validation, the remaining visible workflows, long-running resource
measurements, native behavior gaps and unsupported authoring options.

## Classification follow-up

The portable catalogue retest used the existing MI1 DOS VGA floppy and MI2
DOS VGA deliveries. These counts describe role review in those editions.

| Review filter | MI1 | MI2 |
| --- | ---: | ---: |
| Unknown costume roles | 30 | 9 |
| Unknown object roles | 938 | 1,142 |
| Unknown audio roles | 122 | 191 |
| Classified, identity unknown | 60 | 69 |
| Suggested props or components | 0 | 11 |
| Sampled audio, regardless of cue identity | 0 | 8 |

Each of the 30 MI1 unknown costumes and eight of the nine MI2 unknown
costumes has a Workbench preview. The ninth MI2 record remains in the
review queue with its ID. The two unknown-object queues include 605 and 594
records with Workbench previews. Empty or missing media remain visible for
diagnosis. The audio counts include hardware variants of unidentified cues,
and the sampled filter uses the native Sound Blaster tag independently of
cue classification.

Existing script evidence establishes object 539 as an MI1 Room 39 variant
component. The MI2 Gamblers' Club number display, pump and path now appear
under Interactive scenery. Eleven MI2 C5 costumes carry a suggested broad
prop-or-component role. Exact identities and runtime usage remain open for
those candidates. The private classification inventory contains record IDs
for reproducible follow-up. The Tk review callback checked both portable
libraries and handed an unknown audio record from the queue to Explore in
each edition.
