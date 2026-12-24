# Custom SoundFonts and the piano roll

## SoundFonts
Tools → Soundfonts… opens a side panel. Register one or more `.sf2` files and choose `fluidsynth.exe`.
Every sound that has a MIDI version (the music-labels output) then lists
`Soundfont · <name> · <AdLib | Roland MT-32 | PC speaker> notes` in its preview list.

* A SoundFont re-voices the **notes**. The game's AdLib and PC speaker sound is FM and square-wave
  data, so this is an alternative rendition, never the chip.
* Rendering is done by FluidSynth (LGPL, https://github.com/FluidSynth/fluidsynth/releases), run as an
  external program: `fluidsynth -ni -q -g 0.6 -r 48000 -T wav -F out.wav font.sf2 song.mid`.
  No synthesizer code is part of ScummBucket, and no game audio or SoundFont is stored in the repo.
* Renders are cached under `%LOCALAPPDATA%\ScummBucket\soundfont-renders\`, keyed by the SoundFont
  (path, size, modified time), the MIDI file and the settings.
* "Export audio…" on a soundfont preview saves the render as WAV, FLAC, OGG or MP3.

## Piano roll
For a sound with a MIDI version, the preview area shows its notes (one colour per channel) with a
playhead that follows playback and loop markers where the game loops (MI1 music). The notes come from
the MIDI conversion of the game data; timing against a native chip capture can differ slightly.
Sounds without a MIDI version show no roll.
