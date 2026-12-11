"""PARKED: Special Edition recordings in the Workbench (see docs/SPECIAL_EDITION_PARKED.md).

Moved out of ``workbench_music``. Used only when the "Show Special Edition media (parked)" opt-in is
on: the media dropdown then lists the cue-mapped Special Edition streams of a DOS sound, decoded on
demand with vgmstream from the owner's local banks into the Workbench cache.
"""

from pathlib import Path
import subprocess
import wave

BANK_LABELS = {"original": "Special Edition · original soundtrack recording",
               "new": "Special Edition · new arrangement"}


def options(document, entry):
    remaster = document.get("remaster", {})
    if not (remaster.get("folder") and remaster.get("vgmstream")):
        return []
    return [(f"{BANK_LABELS[row['bank']]} · {row['cue']} (parked, opt-in)", f"se_{row['bank']}_{row['stream']}", ".wav")
            for row in entry.get("special_edition", [])]


def prepare(document, entry, stream, bank, cache):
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
