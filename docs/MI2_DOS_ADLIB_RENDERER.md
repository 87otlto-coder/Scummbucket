# MI2 DOS AdLib audio renderer

The headless renderer accepts a sound resource ID or a room ID with a ScummVM save. Both paths use ScummVM’s iMUSE engine and DOSBox OPL emulation. Job selection is data passed to the backend and does not require rebuilding it for a different room or sound.

## Render from a sound ID

Use this when you know the resource you want. The engine starts it from its initial state. A save is optional in this mode.

```powershell
Set-Location 'F:\Dev\SCUMMBUCKET\SOURCE\ScummBucket-Music'
$root = 'F:\Dev\SCUMMBUCKET'
$game = "$root\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA"
$engine = "$root\TOOLS\ScummVM-MI2-Audio\scummvm-mi2-audio-v2.exe"
$runtime = 'C:\msys64\ucrt64\bin'
$out = "$root\FIXTURE\OUTPUT\MI2-Sound108-$([guid]::NewGuid().ToString('N'))"
python -m scummbucket.mi2_audio_render $game $engine $out --sound 108 --seconds 45 --runtime-bin $runtime
```

The P1 music inventory supplies sound IDs and rendition tags. Use an ADL rendition for a musical export. DSOU’s room field identifies the archive container, and a different room's script may start that resource.

## Render audio from a saved room

Make a ScummVM save after the room’s music has started. Pass that save and the room number. Replace the example values for another room.

```powershell
$save = "$root\FIXTURE\CAPTURES\MI2-iMUSE-AdLib-20261128\saves\monkey2.s01"
$out = "$root\FIXTURE\OUTPUT\MI2-Room007-$([guid]::NewGuid().ToString('N'))"
python -m scummbucket.mi2_audio_render $game $engine $out --room 7 --save $save --seconds 45 --runtime-bin $runtime
```

The tool copies the save to the job directory, confirms the actual room before rendering, and records the initial active sound IDs. The resulting stereo signed 16-bit WAV runs at 48 kHz. The manifest records hashes, frame count, peak, clipping count, and sample-indexed iMUSE jumps. Output directories must be new.

Saved-room mode advances the restored audio engine with gameplay scripts paused during the render. Room scripts that change music after an interaction or cutscene require a different save state or a gameplay capture. Standalone mode renders the selected resource's internal music behavior. Doorway scripts and cross-room arrangement remain separate, including the existing Woodtick suite preset. A fixed-duration WAV does not imply that the cue looped. Inspect the jump events and sequence evidence to identify loops.

## Build on Windows

Use the existing prepared ScummVM SDL2 trace tree and its MinGW UCRT64 compiler. The build patches temporary copies of the necessary source files.

```powershell
python tools\build_mi2_audio_renderer.py "$root\TOOLS\ScummVM-MI2-iMUSE-Trace-20261128" $engine --compiler-dir $runtime
```

## Extract and render each hardware arrangement

Use a hardware-enabled build and request every native rendition of a sound ID:

```powershell
$engine = "$root\TOOLS\ScummVM-MI2-Audio\scummvm-mi2-audio-hardware-v3.exe"
$out = "$root\FIXTURE\OUTPUT\MI2-Sound108-Hardware-$([guid]::NewGuid().ToString('N'))"
python -m scummbucket.mi2_audio_render $game $engine $out --sound 108 --all-hardware --seconds 92 --runtime-bin $runtime
```

The command preserves the original SOUN resource and rendition chunks. It also exports MIDI and event metadata where supported. AdLib, MT-32 and PC Speaker run through their corresponding ScummVM drivers. Sound Blaster sample blocks use the native PCM decoder. The per-driver manifests confirm the actual loaded tags. The top-level hardware report records absent tags and failures.

For MT-32, provide MT32_CONTROL.ROM and MT32_PCM.ROM via --rom-dir or in the game folder. The renderer records their hashes. ROMs are local inputs and never included in exports. Keep the selected MT-32 search paths free of CM-32L ROM pairs.

Campfire room 5 starts sound 108 in its entry code. The sound is stored in room 4 and contains ADL and ROL chunks. SPK and SBL chunks are absent. The default cue playback includes an authored loop; the scene-dependent alternate ending is available in the extracted resources.
