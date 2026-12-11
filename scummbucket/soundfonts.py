"""Custom SoundFont previews: re-voice a sound's MIDI notes with a ``.sf2`` of the owner's choice.

The game's AdLib and PC speaker data are FM and square-wave note data, so a SoundFont can only give
the *notes* new instruments; it does not reproduce the chip. Rendering is done by an external
program, FluidSynth (LGPL, official Windows builds on https://github.com/FluidSynth/fluidsynth/releases),
run as ``fluidsynth -ni -F out.wav song.mid``-style command lines. No synthesizer code lives in this
project. Each render is cached by the SoundFont, the MIDI file and the settings.

Preferences: ``soundfonts`` (list of ``{path, name}``) and ``fluidsynth_path``.
"""

from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import sys

from .music_labels import TAG_NAMES

FONTS_KEY = "soundfonts"
RENDERER_KEY = "fluidsynth_path"
SAMPLE_RATE = 48000
GAIN = 0.6
ROLE = re.compile(r"music_sf_(?P<id>[0-9a-f]{8})_(?P<tag>[A-Z]{3})")


def font_id(path):
    return sha256(str(Path(path)).casefold().encode()).hexdigest()[:8]


def check_soundfont(path):
    """Display name of a readable SoundFont 2 file; ``ValueError`` otherwise."""
    path = Path(path)
    try:
        with path.open("rb") as stream:
            head = stream.read(12)
    except OSError as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc
    if head[:4] != b"RIFF" or head[8:12] != b"sfbk":
        raise ValueError(f"{path.name} is not a SoundFont 2 (.sf2) file")
    return path.stem


def registered(preferences):
    """Registered SoundFonts whose files still exist: ``[{id, name, path}]``."""
    rows = []
    for row in preferences.data.get(FONTS_KEY, []):
        path = Path(row.get("path", ""))
        if path.is_file():
            rows.append({"id": font_id(path), "name": row.get("name") or path.stem, "path": str(path)})
    return rows


def add_font(data, path):
    """``data`` (a preferences dict) with the SoundFont added; the name is the file name."""
    name = check_soundfont(path)
    path = str(Path(path))
    fonts = [row for row in data.get(FONTS_KEY, []) if font_id(row["path"]) != font_id(path)]
    return dict(data, **{FONTS_KEY: [*fonts, {"path": path, "name": name}]})


def remove_font(data, identifier):
    return dict(data, **{FONTS_KEY: [row for row in data.get(FONTS_KEY, []) if font_id(row["path"]) != identifier]})


def find_renderer(preferences):
    """The FluidSynth executable: the saved path, else one on PATH, else ``None``."""
    saved = preferences.data.get(RENDERER_KEY)
    if saved and Path(saved).is_file():
        return Path(saved)
    found = shutil.which("fluidsynth")
    return Path(found) if found else None


def handles(role):
    return bool(ROLE.fullmatch(role or ""))


def options(preferences, midi_rows):
    """Role-dropdown entries: every registered SoundFont for every MIDI rendition of the sound."""
    if find_renderer(preferences) is None:
        return []
    rows = []
    for font in registered(preferences):
        for row in midi_rows:
            tag = row["tag"]
            rows.append((f"Soundfont · {font['name']} · {TAG_NAMES.get(tag, tag)} notes",
                         f"music_sf_{font['id']}_{tag}", ".wav"))
    return rows


def note(preferences, role):
    match = ROLE.fullmatch(role)
    font = next((row for row in registered(preferences) if match and row["id"] == match["id"]), None)
    tag = TAG_NAMES.get(match["tag"], match["tag"]) if match else "MIDI"
    return (f"Soundfont render ({font['name'] if font else 'unknown'}) of the {tag} notes · "
            "new instruments for the game's notes, not the game's own sound")


def command(renderer, soundfont, midi, output):
    return [str(renderer), "-ni", "-q", "-g", str(GAIN), "-r", str(SAMPLE_RATE), "-T", "wav",
            "-F", str(output), str(soundfont), str(midi)]


def render(renderer, soundfont, midi, output, *, run=subprocess.run, timeout=300):
    """Render ``midi`` with ``soundfont`` to ``output`` (WAV) through FluidSynth."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_suffix(".partial.wav")
    partial.unlink(missing_ok=True)
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        result = run(command(renderer, soundfont, midi, partial), capture_output=True, text=True,
                     timeout=timeout, creationflags=flags)
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"FluidSynth did not finish within {timeout} s") from exc
    except OSError as exc:
        raise ValueError(f"Cannot start FluidSynth ({renderer}): {exc}") from exc
    produced = partial.is_file() and partial.stat().st_size > 44
    if result.returncode != 0 or not produced:
        partial.unlink(missing_ok=True)
        detail = (result.stderr or result.stdout or "").strip().splitlines()
        raise ValueError("FluidSynth could not render this sound" + (f": {detail[-1]}" if detail else "."))
    partial.replace(output)
    return output


def prepare(preferences, music, asset_id, role, cache):
    """Render the selected sound's MIDI notes with the selected SoundFont; ``(wav path, None)``."""
    match = ROLE.fullmatch(role)
    font = next((row for row in registered(preferences) if row["id"] == match["id"]), None)
    if font is None:
        raise ValueError("That SoundFont is no longer registered or its file is missing")
    renderer = find_renderer(preferences)
    if renderer is None:
        raise ValueError("FluidSynth was not found. Tools → Soundfonts… lets you choose fluidsynth.exe")
    folder, _, entry = music.entry(asset_id)
    row = next((row for row in (entry or {}).get("midi", []) if row["tag"] == match["tag"]), None)
    if row is None:
        raise ValueError(f"No {match['tag']} MIDI rendition for {asset_id.key}")
    midi = folder / "midi" / row["file"]
    if not midi.is_file():
        raise ValueError(f"MIDI file is missing: {midi}. Build the music labels again.")
    stat = Path(font["path"]).stat()
    key = sha256(b"|".join([font["id"].encode(), str(stat.st_size).encode(), str(stat.st_mtime_ns).encode(),
                            sha256(midi.read_bytes()).digest(), str((SAMPLE_RATE, GAIN)).encode()])).hexdigest()[:24]
    target = Path(cache) / f"{key}.wav"
    if not target.is_file():
        render(renderer, font["path"], midi, target)
    return target, None
