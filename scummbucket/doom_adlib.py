"""Doom music in the Workbench with the game's own AdLib instruments: the option, the saved render and its label (no Tk).

The sound itself is made by ``doom_opl``. A library that was imported from a WAD keeps the WAD's instrument bank beside its music; each song
names it in ``metadata.adlib_bank``. A render takes up to a minute, so it is made when it is asked for and kept in the Workbench's own
folder, outside Git."""

from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
import wave

from . import doom_opl

ROLE = re.compile(r"music_opl_(?P<tag>[A-Z]{3})")
LABEL = "AdLib · the game's own instruments"
NOTE = "AdLib instruments from the WAD (ARCHIVE DECODED), played by ScummBucket's own chip model (SYNTHETIC)"


class Stopped(ValueError):
    """The render was not wanted any more."""


def handles(role):
    return bool(ROLE.fullmatch(role or ""))


def options(record):
    """Role-dropdown entries for a song whose library holds the game's instruments."""
    metadata = record.get("metadata") or {}
    return [(LABEL, f"music_opl_{row['tag']}", ".wav") for row in metadata.get("midi", ())] if metadata.get("adlib_bank") else []


def _checked(path, digest):
    payload = Path(path).read_bytes()
    if sha256(payload).hexdigest() != digest:
        raise ValueError(f"{path} differs from the recorded import")
    return payload


def prepare(record, music, asset_id, role, cache, report=lambda fraction: None):
    """``(wav path, None)`` for a song, rendered once. ``report`` may raise ``Stopped`` to give up."""
    tag, bank = ROLE.fullmatch(role)["tag"], record["metadata"]["adlib_bank"]
    folder, _, entry = music.entry(asset_id)
    row = next((row for row in (entry or {}).get("midi", []) if row["tag"] == tag), None)
    if row is None:
        raise ValueError(f"No {tag} notes for {asset_id.key}")
    midi = (folder / "midi" / row["file"]).read_bytes()
    instruments = _checked(folder / bank["file"], bank["sha256"])
    key = sha256(b"|".join([str(doom_opl.VERSION).encode(), sha256(midi).digest(), sha256(instruments).digest()])).hexdigest()[:24]
    target = Path(cache) / f"{key}.wav"
    if not target.is_file():
        samples = doom_opl.render(midi, instruments, report)
        if sys.byteorder == "big":
            samples.byteswap()
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, suffix=".partial", delete=False) as stream:
            partial = Path(stream.name)
        try:
            with wave.open(str(partial), "wb") as output:
                output.setnchannels(1)
                output.setsampwidth(2)
                output.setframerate(doom_opl.RATE)
                output.writeframes(samples.tobytes())
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)
    return target, None
