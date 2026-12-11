# M4 private export commands

Run in PowerShell with Python and Pillow installed. Keep the original archive,
ROMs and generated media under FIXTURE or the local tools directory.

```powershell
$root = 'F:\Dev\SCUMMBUCKET'
Set-Location "$root\SOURCE\ScummBucket-M4"
$game = "$root\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA"
$output = "$root\FIXTURE\OUTPUT"
$graphics = "$output\M4-graphics-delivery"
python -B -m scummbucket batch $game --output-dir $graphics
# After interruption, repeat with --resume and the same arguments.
```

The batch writes media under the room, object and font folders. The reported
batch JSON under `reports` contains counts and failures. A successful run
writes `portable/catalogue.json`. Reconcile totals against 110 room layers,
108 room masks, 1,047 object states, 929 object masks and eight fonts, and
distinguish fully transparent room layers from visible backgrounds. Font
exports include atlases, maps and applicable individual glyphs. Inventory
art can refer to an object state in another room. The preview command below
links those source states to their pickup evidence and thumbnails.

## Authored Woodtick panorama

From the M4 worktree, run this single PowerShell command with the existing
local catalogue. Use a fresh delivery directory when reproducing a completed
run.

```powershell
python -B -m scummbucket.scene_delivery 'F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA' recipes/m4-woodtick.json 'F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\M4-existing-media-catalogue-with-costumes-20261204.json' 'F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\M4-Woodtick-reproduction'
```

The recipe places Largo and four costumes stored in Room 7 across the
784 × 144 panorama. It uses the room's palette cycles and a sequence of
Largo's initializing selection followed by inherited-limb selections.
Timings, placement and scale are authored. The result contains the recipe,
compiled scene, eight PNG stills, a looping GIF, a self-contained ZIP and
a catalogue media manifest named `media.json`. Edit the recipe for a
different composition. To inspect available animation and facing pairs,
run `python -B -m scummbucket scene inspect-costume $game --costume 16`.

## Standalone costume library

The batch writes one transparent playback ZIP per usable direction.
Each ZIP stores the source COST and compact limb cursors. It does not
pre-render the joint animation period. A content-addressed run reuses
identical ZIPs and records empty or failed selections individually.
Choose a room palette explicitly. The preview uses that room's CLUT
and the costume's original color slots. The preview timing is an
authored setting, and the report records the full cursor period.

```powershell
$costumes = "$output\M4-costume-delivery"
python -B -m scummbucket.costume_batch $game --output-dir $costumes --palette-room 7
# To test a single costume before the full batch:
python -B -m scummbucket.costume_batch $game --output-dir "$output\M4-costume-16" --palette-room 7 --costume 16
```

Open the `costume-batch-*.json` report named by the command to find
playable ZIP paths and failure reasons. ZIPs run through `scene validate`,
`scene render` and `scene gif`. Add the corresponding
`costume-media-*.json` manifest to the portable catalogue pack command.
The command exits with status 2 when any selection fails while retaining
successful packages and their catalogue links.

If an animation depends on inherited limbs, pass an initializer file
using `--initializers`. The file is an array of selection overrides.
For example, this starts Largo's facing-180 animation 4 after selecting
animation 1 and advancing four ticks. Treat example timing as a preview
choice and check the actual rendered silhouette.

```json
[
  {"costume": 16, "animation": 4, "facing": 180,
   "steps": [{"animation": 1, "ticks": 4}]}
]
```

The 3,205 identified drawable selections are a reconciliation target.
The batch does not infer initializers for every animation or repair the
accepted Costume 129 truncated-cel exception.

```powershell
python -B -m scummbucket scene inspect-costume $game --costume 16
```

## Native audio batch

Use the bounded-wrapper renderer that produced the capture-budget evidence.
For MT-32, supply the local ROM pair in the game folder or pass `--rom-dir`.
This command consumes the established 100 budgets before attempting the
remaining 24-second default paths. Omit `--default-seconds 24` to run the
budget phase alone. Repeat with the same output directory to resume.

```powershell
$base = "$root\FIXTURE\REPORTS\M4-costume-catalogue-ed61f55d4a5f4337aa11c96313e3ee42.json"
$renderer = "$root\TOOLS\ScummVM-MI2-Audio\scummvm-mi2-audio-bounded-wrapper-v2.exe"
$checklist = "$root\FIXTURE\REPORTS\M4-audio-control-flow-captures-20261202.json"
$audio = "$output\M4-audio-delivery"
python -B -m scummbucket.audio_batch $game $renderer $base $checklist $audio --existing $output --runtime-bin 'C:\msys64\ucrt64\bin' --default-seconds 24 --workers 6
```

Inspect `report.json` for every job and `media.json` for verified WAVs
and playback-boundary evidence. Capture attempts have separate directories.
A complete track has an observed natural end and digital silence after the
signal. A loop has a measured return to the same musical position.
Remaining audible captures are bounded default-path previews. For contextual
playback, use an appropriate save with the existing renderer and package the
capture with `scummbucket.audio_media`. Keep hardware samples on the
separate Sound Blaster PCM path. The batch exits 2 when any rendition fails
and retains successful media.

## Catalogue and previews

Use the existing metadata-rich catalogue as the base. It preserves the
cross-room script evidence used to associate inventory candidates with
object images. The preview export checks the original graphics hashes.

```powershell
$graphicsManifest = Get-ChildItem $graphics -Filter 'graphics-media-*.json' | Select-Object -First 1 -ExpandProperty FullName
$previews = "$output\M4-asset-previews"
python -B -m scummbucket.asset_previews $base $graphicsManifest $previews
$previewManifest = Get-ChildItem $previews -Filter 'previews-*.json' | Select-Object -First 1 -ExpandProperty FullName
$costumeManifest = "$output\M4-costume-delivery\costume-media-c935d1f324bca7938de8c332568adb486e3d42db00ebca7494d537526c4f0515.json"
$bloodyLip = "$output\M4-Bloody-Lip-accepted-package"
python -B -m scummbucket scene media-manifest "$output\M3-Room9-Crowd-Heads-5bd4521e-4d17-4522-a9b6-8fef5dba2ac7\scene.json" --catalogue $base --output-dir $bloodyLip
$portable = "$output\M4-portable-delivery"
python -B -m scummbucket.asset_media pack $base $graphicsManifest $previewManifest $costumeManifest "$output\M4-Woodtick-final\media.json" "$bloodyLip\media.json" "$output\M4-accepted-media-20261204.json" "$audio\media.json" --output $portable
python -B -m scummbucket.asset_media validate "$portable\catalogue.json"
python -B -m scummbucket.asset_media inventory "$portable\catalogue.json"
```

The accepted-media manifest preserves the earlier 17 WAVs, their evidence,
and the original Bloody Lip review GIF. It is stored with the private
exports. Use the reproduction directory in the pack command if you ran the Woodtick
reproduction above. The packer deduplicates identical files by SHA-256.
For a revised set of manifests choose a fresh package directory. Existing
manifest inputs remain usable. Inventory thumbnails represent the selected
source-room state and carry pickup evidence. The 33 static candidates
and eight earlier runtime observations represent different evidence.

```powershell
$env:SCUMMBUCKET_MI2_ARCHIVE = "$root\FIXTURE\mi2.zip"
python -B -m unittest discover -s tests
```
