"""Workbench music labels and previews built by ``scummbucket music-labels``.

Indexes live outside Git in the Workbench settings folder
(``music-labels/<game>-<edition>/music-labels.json``). Each index supplies a
semantic overlay (names, room context) and a playback map:

* ``music_midi_<TAG>``: DOS MIDI rendition, played through the Windows MIDI
  sequencer. Instruments are General MIDI approximations, not AdLib or MT-32. MI1 AdLib
  previews carry a ``note`` and are labelled "approximation": their OPL instruments have no
  General MIDI program at all, so only the notes are reproduced.
* ``se_<bank>_<stream>``: Special Edition recording, decoded on demand with
  vgmstream from the owner's local banks into the Workbench cache.
"""

from pathlib import Path
import re
import subprocess
import sys
import wave

from .music_labels import TAG_NAMES, load_labels

ROLE = re.compile(r"(?:music_midi_(?P<tag>[A-Z]{3})|se_(?P<bank>original|new)_(?P<stream>\d+))")
BANK_LABELS = {"original": "Special Edition · original soundtrack recording",
               "new": "Special Edition · new arrangement"}


class MusicLibrary:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.indexes = {}
        self.errors = []
        if self.folder.is_dir():
            for path in sorted(self.folder.glob("*/music-labels.json")):
                try:
                    document = load_labels(path)
                    self.indexes[(document["game"], document["edition"])] = (path.parent, document)
                except (OSError, ValueError, KeyError) as exc:
                    self.errors.append(f"{path}: {exc}")

    def overlays(self):
        return [document["overlay"] for _, document in self.indexes.values()]

    def entry(self, asset_id):
        found = self.indexes.get((asset_id.game, asset_id.edition))
        if not found or not asset_id.key.startswith("sound:"):
            return None, None, None
        folder, document = found
        return folder, document, document["sounds"].get(asset_id.key.removeprefix("sound:"))

    def options(self, asset_id):
        folder, document, entry = self.entry(asset_id)
        if not entry:
            return []
        options = []
        for row in entry.get("midi", []):
            sequences = row.get("sequences", 1)
            note = f" · sequence 1 of {sequences}" if sequences > 1 else ""
            if row.get("note"):
                note += " · approximation"
            options.append((f"DOS music · {TAG_NAMES.get(row['tag'], row['tag'])} · MIDI preview{note}",
                            f"music_midi_{row['tag']}", ".mid"))
        remaster = document.get("remaster", {})
        if remaster.get("folder") and remaster.get("vgmstream"):
            for row in entry.get("special_edition", []):
                options.append((f"{BANK_LABELS[row['bank']]} · {row['cue']}",
                                f"se_{row['bank']}_{row['stream']}", ".wav"))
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
        bank, stream = match["bank"], int(match["stream"])
        row = next((row for row in entry["special_edition"]
                    if row["bank"] == bank and row["stream"] == stream), None)
        if row is None:
            raise ValueError("This Special Edition stream is not part of the sound's cue map")
        remaster = document["remaster"]
        output = Path(cache) / "special-edition" / f"{bank}_{stream:03d}.wav"
        if not output.is_file():
            render_stream(remaster["vgmstream"], Path(remaster["folder"]) / row["bank_file"], stream, output)
        return "audio", (output, None)


def render_stream(vgmstream, bank, stream, output):
    """Decode one Special Edition bank stream to WAV with vgmstream-cli."""
    vgmstream, bank, output = Path(vgmstream), Path(bank), Path(output)
    if not vgmstream.is_file():
        raise ValueError(f"vgmstream-cli was not found at {vgmstream}")
    if not bank.is_file():
        raise ValueError(f"Special Edition bank was not found at {bank}")
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_suffix(".partial.wav")
    partial.unlink(missing_ok=True)
    result = subprocess.run([str(vgmstream), "-s", str(stream), "-o", str(partial), str(bank)],
                            capture_output=True, text=True, timeout=300,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode or not partial.is_file():
        partial.unlink(missing_ok=True)
        raise ValueError(f"vgmstream could not decode stream {stream}: {(result.stderr or result.stdout)[:300]}")
    with wave.open(str(partial), "rb") as check:
        if not check.getnframes():
            partial.unlink(missing_ok=True)
            raise ValueError(f"vgmstream produced empty audio for stream {stream}")
    partial.replace(output)
    return output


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
        self._send(f'open "{Path(path)}" type sequencer alias {self.alias}')
        self.active = True
        self._send(f"play {self.alias}")

    def stop(self):
        if self.active:
            self.active = False
            try:
                self._send(f"close {self.alias}")
            except ValueError:
                pass
