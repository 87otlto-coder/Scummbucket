# Render DOS AdLib music

ScummBucket's optional `render-music` command renders the verified Monkey Island 2 DOS VGA Woodtick preset. It uses ScummVM for the original global music script, iMUSE sequencing and DOSBox OPL synthesis. Use `scummbucket music` for native resource inventory and byte-exact exports.

## Windows setup

The backend builder expects the prepared SDL2 ScummVM probe tree from the existing MI2 live iMUSE verification, with the compiled archives, platform objects, and `imuse-probe/1.o`, `2.o`, and `5.o`. Supply the same MinGW UCRT64 compiler and SDL2 runtime used for that tree. Build the backend separately from the Python package.

```powershell
$project = 'F:\Dev\SCUMMBUCKET'
$runtime = 'C:\msys64\ucrt64\bin'
$probe = "$project\TOOLS\ScummVM-MI2-iMUSE-Trace-20261128"
$save = "$project\FIXTURE\CAPTURES\MI2-iMUSE-AdLib-Full-20261128\saves\monkey2.s01"
$game = "$project\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA"
$renderer = "$PWD\local-tools\scummvm-woodtick.exe"
$output = Join-Path $PWD "exports\Woodtick-$([guid]::NewGuid())"
python tools/build_woodtick_renderer.py $probe $renderer --compiler-dir $runtime
python -m scummbucket render-music $game --preset woodtick --renderer $renderer --save $save --runtime-bin $runtime --output-dir $output
```

The paths in the example are configurable. The preset validates the archive pair and room-7 save against the fingerprints in the Python module before launching ScummVM. Other game revisions, arbitrary saves, other rooms and Roland playback require separate validation. The game archives and save are private inputs. The probe and its source remain a separate ScummVM build.

## Output and verification

- The master is a continuous 48 kHz, 16-bit stereo WAV. It features one full Woodtick cycle, two cycles of each interior theme and nine script-driven transitions. Return timing and the terminal fade are arrangement choices.
- The accompanying ZIP includes six separately synthesized theme WAVs, nine separately synthesized outgoing bridge stems, a transition timeline and the engine trace. For each stem, the incoming player is suppressed at its marker. The stem preserves the outgoing part that overlaps the incoming theme in the master.
- The manifest records source and renderer checksums, loop-wrap frames, actual branch tracks, the master checksum and validation results. The command checks two independent master renders for identical PCM and traces, verifies solo bridge PCM through the handoff block and checks output level, width, channel count and clipping. Frame numbers in the trace have 128-frame resolution.
- Each invocation requires a fresh output directory. On failure, the command retains diagnostics and a failure report. Private PCM intermediates are removed after validation. Allow roughly 1.2 GB of working space for the full preset.
- Listening review is a separate acceptance step. Results apply to this Windows preset and its pinned inputs.
