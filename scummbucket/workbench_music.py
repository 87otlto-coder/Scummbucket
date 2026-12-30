"""Workbench music labels and previews built by ``scummbucket music-labels``.

Indexes live outside Git in the Workbench settings folder
(``music-labels/<game>-<edition>/music-labels.json``). By default each index is read through
``music_labels.game_file_view``: names and descriptions come from the game files only.

* ``music_midi_<TAG>``: DOS MIDI rendition, played through the Windows MIDI sequencer. It is a
  General MIDI approximation, not the game's instruments: AdLib FM patches have no General MIDI
  program at all, and MT-32 timbres are mapped to General MIDI ones. When a native render exists the
  Workbench hides it unless "Show approximate MIDI previews" is on.
* ``se_<bank>_<stream>``: PARKED Special Edition recordings (``special_edition_music``), offered only
  with the Special Edition opt-in (docs/SPECIAL_EDITION_PARKED.md).
"""

from hashlib import sha256
from pathlib import Path
import re
import sys
import tempfile

from .music_labels import TAG_NAMES, game_file_view, load_labels

ROLE = re.compile(r"(?:music_midi_(?P<tag>[A-Z]{3})|se_(?P<bank>original|new)_(?P<stream>\d+))")
MCI_PATH = 127
GM_APPROXIMATION = "General MIDI approximation (not the game's instruments)"


class MusicLibrary:
    def __init__(self, folder, *, special_edition=False):
        self.folder = Path(folder)
        self.special_edition = special_edition
        self.indexes = {}
        self.stored = {}
        self.errors = []
        if self.folder.is_dir():
            for path in sorted(self.folder.glob("*/music-labels.json")):
                try:
                    stored = load_labels(path)
                    document = stored if special_edition else game_file_view(stored)
                    self.stored[(stored["game"], stored["edition"])] = stored
                    self.indexes[(document["game"], document["edition"])] = (path.parent, document)
                except (OSError, ValueError, KeyError) as exc:
                    self.errors.append(f"{path}: {exc}")

    def add_catalogue(self, path, document):
        """Take the MIDI files that a library carries itself (Doom music): ``metadata.midi`` rows, files in its ``midi`` folder."""
        sounds = {str(asset["metadata"]["id"]): {"midi": asset["metadata"]["midi"]} for asset in document["assets"]
                  if asset["kind"] == "sound" and asset["metadata"].get("midi")}
        if sounds:
            self.indexes[document["game"], document["edition"]] = (Path(path).resolve().parent, {
                "sounds": sounds, "overlay": {"schema": "scummbucket-semantic-overlay/1", "assets": []}})

    def overlays(self):
        return [document["overlay"] for _, document in self.indexes.values()]

    def entry(self, asset_id):
        found = self.indexes.get((asset_id.game, asset_id.edition))
        if not found or not asset_id.key.startswith("sound:"):
            return None, None, None
        folder, document = found
        return folder, document, document["sounds"].get(asset_id.key.removeprefix("sound:"))

    def options(self, asset_id, *, include_midi=True, include_special_edition=False):
        folder, document, entry = self.entry(asset_id)
        if not entry:
            return []
        options = []
        if include_midi:
            for row in entry.get("midi", []):
                sequences = row.get("sequences", 1)
                note = f" · sequence 1 of {sequences}" if sequences > 1 else ""
                options.append((f"{GM_APPROXIMATION} · {TAG_NAMES.get(row['tag'], row['tag'])} notes{note}",
                                f"music_midi_{row['tag']}", ".mid"))
        if include_special_edition and self.special_edition:
            from .special_edition_music import options as special_edition_options

            options.extend(special_edition_options(document, entry))
        return options

    @staticmethod
    def handles(role):
        return bool(ROLE.fullmatch(role or ""))

    def prepare(self, asset_id, role, cache):
        match = ROLE.fullmatch(role)
        folder, document, entry = self.entry(asset_id)
        if not match or not entry:
            raise ValueError("No music label index covers this sound")
        if match["tag"]:
            row = next((row for row in entry["midi"] if row["tag"] == match["tag"]), None)
            if row is None:
                raise ValueError(f"No {match['tag']} MIDI rendition for {asset_id.key}")
            path = folder / "midi" / row["file"]
            if not path.is_file():
                raise ValueError(f"MIDI preview is missing: {path}. Build the music labels again.")
            return "midi", (path, float(row["duration_seconds"]), row)
        if not self.special_edition:
            raise ValueError("Special Edition playback is parked. Turn on the Special Edition opt-in to use it.")
        from .special_edition_music import prepare

        return prepare(document, entry, int(match["stream"]), match["bank"], cache)


def short_copy(path, folder=None):
    """``path``, or a copy of the file under a short name when the path is too long for the Windows MIDI player.

    MCI answers "Cannot find the specified file" for a path of more than 127 characters, and a library's own MIDI files, in two folders
    named after fingerprints, are longer than that."""
    path = Path(path)
    if len(str(path)) <= MCI_PATH:
        return path
    data = path.read_bytes()
    folder = Path(folder or Path(tempfile.gettempdir()) / "ScummBucket-midi")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{sha256(data).hexdigest()[:16]}{path.suffix}"
    if not target.is_file() or target.read_bytes() != data:
        target.write_bytes(data)
    return target


class MidiPlayer:
    """Play a MIDI file through the Windows MCI sequencer."""

    alias = "scummbucketmidi"

    def __init__(self):
        self.active = False

    def _send(self, command):
        if sys.platform != "win32":
            raise ValueError("MIDI previews need Windows")
        import ctypes

        buffer = ctypes.create_unicode_buffer(256)
        code = ctypes.windll.winmm.mciSendStringW(command, buffer, 255, 0)
        if code:
            error = ctypes.create_unicode_buffer(256)
            ctypes.windll.winmm.mciGetErrorStringW(code, error, 255)
            raise ValueError(f"Windows MIDI playback failed: {error.value or code}")
        return buffer.value

    def play(self, path):
        self.stop()
        path = short_copy(path)
        self._send(f'open "{path}" type sequencer alias {self.alias}')
        self.active = True
        self._send(f"play {self.alias}")

    def stop(self):
        if self.active:
            self.active = False
            try:
                self._send(f"close {self.alias}")
            except ValueError:
                pass
