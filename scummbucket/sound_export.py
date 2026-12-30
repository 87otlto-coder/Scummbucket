"""One sound of the library as a WAV, FLAC, OGG or MP3 file, without a Create scene (no Tk here).

The source is a WAV the library already checked (native render, decoded sample) or a soundfont
render. As WAV it is copied byte for byte; as FLAC, OGG or MP3 it goes through the external ffmpeg
(``audio_encode``). A piece the game loops can be written as one seamless pass instead
(``native_audio.loop_wav``). Every export writes new files only, with ``<file>.provenance.json``
beside it.
"""

from pathlib import Path
import re
import shutil
import tempfile

from . import __version__, audio_encode
from .asset_media import digest_file, publish_file
from .extraction import _write_new_verified
from .music_cues import read_sidecar, sidecar_path, write_sidecar
from .native_audio import loop_wav
from .scene_export import json_bytes, missing_ffmpeg_message

EVIDENCE = {"adlib": "RUNTIME OBSERVED", "mt32": "RUNTIME OBSERVED", "pcspk": "RUNTIME OBSERVED",
            "soundblaster": "ARCHIVE DECODED", "dmx": "ARCHIVE DECODED"}
LOOP_EVIDENCE = "loop points ENGINE-SOURCE BACKED; 40 ms cross-fade at the join SYNTHETIC"
MP3_LOOP_NOTE = ("MP3 adds silence at the start and end, so it will not loop seamlessly; "
                 "use FLAC, OGG or WAV for loops.")


def evidence_label(role):
    """The project's evidence label for one audio role of a sound."""
    if role.startswith(("music_sf_", "music_opl_")):
        return "SYNTHETIC"
    if role.startswith("audio_"):
        return EVIDENCE.get(role.removeprefix("audio_").partition("_")[0], "UNKNOWN")
    return "UNKNOWN"


def file_stem(name, version, *, loop=False):
    """A readable file name (without suffix) that Windows accepts."""
    text = f"{name} - {version}" + (" - loop" if loop else "")
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", text.replace(" · ", " - "))
    return re.sub(r"\s+", " ", text)[:120].strip(" .-") or "sound"


def provenance_path(output):
    output = Path(output)
    return output.with_name(output.name + ".provenance.json")


def export_sound(source, output, fmt, *, loop=None, quality=None, ffmpeg=None, rate="48000", channels="2",
                 provenance=None, **encoder):
    """Write ``source`` (a checked WAV, only read) to the new file ``output``.

    ``loop`` is ``(start s, end s)`` to write one seamless pass of a piece the game loops. ``rate``
    and ``channels`` apply to FLAC, OGG and MP3; a WAV keeps the source's own. Returns a result dict."""
    if fmt not in audio_encode.FORMATS:
        raise ValueError(f"Unknown audio format {fmt!r}")
    source, output = Path(source), Path(output)
    beside = [provenance_path(output)] + ([sidecar_path(output)] if loop is None else [])
    for path in (output, *beside):
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"{path} already exists; choose a new name")
    if fmt != "wav" and (ffmpeg is None or not Path(ffmpeg).is_file()):
        raise ValueError(missing_ffmpeg_message("MP3, OGG and FLAC export"))
    record = dict(provenance or {}, tool=f"ScummBucket {__version__}", source_wav_sha256=digest_file(source),
                  format=fmt, loop=None)
    work = Path(tempfile.mkdtemp(prefix="scummbucket-sound-"))
    try:
        wav = source
        if loop is not None:
            wav = work / "loop.wav"
            seconds = loop_wav(source, *loop, wav)
            record["loop"] = {"start_seconds": loop[0], "end_seconds": loop[1], "length_seconds": seconds,
                              "evidence": LOOP_EVIDENCE}
        if fmt == "wav":
            with wav.open("rb") as stream:
                publish_file(output, stream, digest_file(wav))
            sheet = read_sidecar(wav)
            if sheet:
                write_sidecar(output, dict(sheet, wav=output.name))
            message = "one seamless loop" if loop is not None else "WAV, unchanged"
        else:
            result = audio_encode.encode_file(wav, output, fmt, quality=quality, ffmpeg=ffmpeg, rate=rate,
                                              channels=channels, **encoder)
            record.update(quality=quality or audio_encode.FORMATS[fmt]["quality"]["default"],
                          rate=rate, channels=channels, encoder=str(ffmpeg))
            message = ("one seamless loop, " if loop is not None else "") + audio_encode.FORMATS[fmt]["title"]
            if result["chapters"]:
                message += f" with {result['chapters']} chapters from the cue points"
            if loop is not None and fmt == "mp3":
                message += f". {MP3_LOOP_NOTE}"
    finally:
        shutil.rmtree(work, ignore_errors=True)  # our own temporary folder
    record.update(file=output.name, sha256=digest_file(output))
    _write_new_verified(provenance_path(output), json_bytes(record))
    return {"output": str(output), "format": fmt, "provenance": str(provenance_path(output)), "message": message}
