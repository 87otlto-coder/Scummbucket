"""Mixed audio as WAV, FLAC, OGG (Vorbis) or MP3 (pure command building; encoding runs an external ffmpeg).

WAV is written by ``audio_mix.write_mix`` (with ``cue ``/``smpl`` chunks). The other formats are
encoded from that WAV by the ffmpeg the user points to (the same one MP4 export uses); ffmpeg is
never bundled. Cue points also go into the file as chapters through an ffmpeg metadata file: ID3v2
``CHAP`` frames in MP3, ``CHAPTERnnn``/``CHAPTERnnnNAME`` Vorbis comments in OGG and FLAC. A ``.cues.json`` sidecar is
always written beside the file. Source WAVs are only read.
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PREFERENCE_KEY = "mixed_audio_export"
FORMATS = {
    "wav": {"title": "WAV (cue and loop chunks)", "suffix": ".wav"},
    "flac": {"title": "FLAC (lossless)", "suffix": ".flac", "codec": "flac", "muxer": "flac", "chapters": "vorbis",
             "quality": {"name": "Compression level", "choices": [str(n) for n in range(0, 13)], "default": "5"}},
    "ogg": {"title": "OGG Vorbis", "suffix": ".ogg", "codec": "libvorbis", "muxer": "ogg", "chapters": "vorbis",
            "quality": {"name": "Quality (0–10)", "choices": [str(n) for n in range(0, 11)], "default": "6"}},
    "mp3": {"title": "MP3", "suffix": ".mp3", "codec": "libmp3lame", "muxer": "mp3", "chapters": "id3",
            "quality": {"name": "Quality", "choices": ["VBR V0", "VBR V2", "VBR V4", "320 kbps", "256 kbps",
                                                       "192 kbps", "128 kbps"], "default": "VBR V2"}},
}
RATES = ("48000", "44100")
CHANNEL_CHOICES = ("2", "1")


def defaults():
    return {"format": "wav", "quality": {name: row["quality"]["default"] for name, row in FORMATS.items()
                                          if "quality" in row}, "rate": "48000", "channels": "2"}


def load(preferences_data):
    """The last export choices (missing or malformed values fall back to the defaults)."""
    state = defaults()
    raw = preferences_data.get(PREFERENCE_KEY) if isinstance(preferences_data, dict) else None
    if not isinstance(raw, dict):
        return state
    if raw.get("format") in FORMATS:
        state["format"] = raw["format"]
    if isinstance(raw.get("quality"), dict):
        for name, value in raw["quality"].items():
            if name in state["quality"] and value in FORMATS[name]["quality"]["choices"]:
                state["quality"][name] = value
    if raw.get("rate") in RATES:
        state["rate"] = raw["rate"]
    if raw.get("channels") in CHANNEL_CHOICES:
        state["channels"] = raw["channels"]
    return state


def save(preferences_data, state):
    return dict(preferences_data, **{PREFERENCE_KEY: load({PREFERENCE_KEY: state})})


def quality_args(fmt, quality):
    if fmt == "flac":
        return ["-compression_level", str(int(quality))]
    if fmt == "ogg":
        return ["-q:a", str(int(quality))]
    if fmt == "mp3":
        if quality.startswith("VBR V"):
            return ["-q:a", quality[5:]]
        return ["-b:a", quality.split()[0] + "k"]
    raise ValueError(f"No ffmpeg quality for {fmt}")


def encode_command(ffmpeg, source, metadata, output, fmt, quality, *, rate="48000", channels="2"):
    """The exact ffmpeg call that encodes ``source`` (WAV) with chapters from ``metadata`` into ``output``."""
    row = FORMATS[fmt]
    if "codec" not in row:
        raise ValueError("WAV is written directly, without ffmpeg")
    command = [str(ffmpeg), "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
               "-i", str(source)]
    if metadata is not None:
        command += ["-f", "ffmetadata", "-i", str(metadata), "-map_metadata", "1", "-map_chapters", "1"]
        if fmt == "ogg":
            command += ["-map_metadata:s:a:0", "1"]  # Vorbis keeps its comments on the stream
    command += ["-map", "0:a", "-c:a", row["codec"], *quality_args(fmt, quality),
                "-ar", str(rate), "-ac", str(channels)]
    if fmt == "mp3":
        command += ["-id3v2_version", "3", "-write_xing", "1"]
    command += ["-f", row["muxer"], str(output)]
    return command


def _escape(text):
    for char in ("\\", "=", ";", "#", "\n"):
        text = text.replace(char, "\\" + char)
    return text


def vorbis_time(frame, rate):
    ms = round(frame * 1000 / rate)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def chapters_metadata(sheet, title=None, style="id3"):
    """FFMETADATA1 text: one chapter per distinct cue time (cues at the same time share a title).

    ``style="id3"`` writes ``[CHAPTER]`` sections (ffmpeg turns them into MP3 ``CHAP`` frames).
    ``style="vorbis"`` writes ``CHAPTERnnn`` / ``CHAPTERnnnNAME`` comments, the Vorbis-comment chapter
    convention, because ffmpeg's FLAC and OGG muxers do not write ``[CHAPTER]`` sections (checked
    with ffmpeg 6.1)."""
    rate, frames = sheet["sample_rate"], sheet["frames"]
    starts = {}
    for cue in sheet["cues"]:
        if 0 <= cue["frame"] < frames:
            starts.setdefault(cue["frame"], []).append(f"{cue['name']} [{cue['status']}]")
    lines = [";FFMETADATA1"]
    if title:
        lines.append(f"title={_escape(title)}")
    lines.append(f"comment={_escape('Cue points from ScummBucket; each keeps its evidence status')}")
    times = sorted(starts)
    if style == "vorbis":
        for index, start in enumerate(times):
            lines += [f"CHAPTER{index:03d}={vorbis_time(start, rate)}",
                      f"CHAPTER{index:03d}NAME={_escape(' / '.join(starts[start]))}"]
        return "\n".join(lines) + "\n", len(times)
    for index, start in enumerate(times):
        end = times[index + 1] if index + 1 < len(times) else frames
        lines += ["", "[CHAPTER]", f"TIMEBASE=1/{rate}", f"START={start}", f"END={max(end, start + 1)}",
                  f"title={_escape(' / '.join(starts[start]))}"]
    return "\n".join(lines) + "\n", len(times)


def has_seamless_loop(sheet):
    return any(loop.get("status") in ("observed", "decoded") for loop in sheet.get("loops", ()))


def loop_note(sheet, fmt):
    """One short note when an MP3 would break a loop (encoder padding); the export is not blocked."""
    if fmt == "mp3" and has_seamless_loop(sheet):
        return ("This mix has a game loop. MP3 adds silence at the start and end, so it will not loop "
                "seamlessly; use FLAC, OGG or WAV for loops.")
    return None


def _publish(partial, output):
    try:
        if os.name == "nt":
            partial.rename(output)
        else:
            os.link(partial, output)
    finally:
        partial.unlink(missing_ok=True)


def encode_file(source, output, fmt, *, quality=None, ffmpeg=None, rate="48000", channels="2", run=subprocess.run):
    """Encode an existing WAV (and its ``.cues.json``, if any) as FLAC, OGG or MP3 into a new ``output``.

    The source WAV and its sidecar are only read. Returns a result dict."""
    from .music_cues import read_sidecar, write_sidecar
    from .scene_export import missing_ffmpeg_message

    if fmt not in FORMATS or fmt == "wav":
        raise ValueError(f"Choose FLAC, OGG or MP3 (not {fmt!r})")
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"{output} already exists; choose a new name")
    if ffmpeg is None or not Path(ffmpeg).is_file():
        raise ValueError(missing_ffmpeg_message("MP3, OGG and FLAC export"))
    quality = quality or FORMATS[fmt]["quality"]["default"]
    sheet = read_sidecar(source)
    work = Path(tempfile.mkdtemp(prefix="scummbucket-audio-"))
    partial = output.with_name(output.stem + ".partial" + output.suffix)
    chapters = 0
    try:
        metadata = None
        if sheet:
            text, chapters = chapters_metadata(sheet, title=output.stem, style=FORMATS[fmt]["chapters"])
            if chapters:
                metadata = work / "chapters.txt"
                metadata.write_text(text, encoding="utf-8")
        partial.unlink(missing_ok=True)
        command = encode_command(ffmpeg, source, metadata, partial, fmt, quality, rate=rate, channels=channels)
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        try:
            done = run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                       creationflags=flags)
        except OSError as exc:
            raise ValueError(f"Cannot start ffmpeg ({ffmpeg}): {exc}") from exc
        if done.returncode != 0 or not partial.is_file() or partial.stat().st_size == 0:
            partial.unlink(missing_ok=True)
            detail = (done.stderr or b"").decode("utf-8", "replace").strip().splitlines()
            raise ValueError(f"ffmpeg could not encode the {fmt.upper()}" + (f": {detail[-1]}" if detail else "."))
        _publish(partial, output)
    finally:
        shutil.rmtree(work, ignore_errors=True)  # our own temporary folder
    note = None
    if sheet:
        sheet = dict(sheet, wav=output.name, wav_sha256=None,
                     notes=sheet["notes"] + [f"Encoded as {FORMATS[fmt]['title']} ({quality}) by ffmpeg; cue frames "
                                             f"count {sheet['sample_rate']} Hz samples before encoding."],
                     provenance=dict(sheet["provenance"], encoded_from=Path(source).name, encoder=str(ffmpeg),
                                     format=fmt, quality=quality, rate=rate, channels=channels))
        write_sidecar(output, sheet)
        note = loop_note(sheet, fmt)
    kind = "ID3 chapters" if FORMATS[fmt]["chapters"] == "id3" else "chapter comments (CHAPTERnnn)"
    message = f"{FORMATS[fmt]['title']} with {chapters} {kind} from the cue points"
    return {"output": str(output), "format": fmt, "chapters": chapters, "cues": len(sheet["cues"]) if sheet else 0,
            "sidecar": str(output) + ".cues.json" if sheet else None,
            "message": message + (f". {note}" if note else ""), "command": command}


def export_mixed_audio(output, entries, start_ms, end_ms, fmt, *, quality=None, ffmpeg=None, rate="48000",
                       channels="2", provenance=None, run=subprocess.run):
    """Write the mix as ``fmt`` (new file only) with a ``.cues.json`` beside it. Returns a result dict."""
    from . import audio_mix
    from .scene_export import missing_ffmpeg_message

    if fmt not in FORMATS:
        raise ValueError(f"Unknown audio format {fmt!r}")
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"{output} already exists; choose a new name")
    record = dict(provenance or {}, format=fmt)
    if fmt == "wav":
        if (rate, channels) != ("48000", "2"):
            raise ValueError("WAV keeps the mix's 48 kHz stereo; choose FLAC to change the rate or channels")
        result = audio_mix.write_mix(output, entries, start_ms, end_ms, provenance=record)
        return dict(result, format="wav", chapters=0, sidecar=str(output) + ".cues.json",
                    message=f"WAV with {result['cues']} cue points in its cue chunk")
    if ffmpeg is None or not Path(ffmpeg).is_file():
        raise ValueError(missing_ffmpeg_message("MP3, OGG and FLAC export"))
    work = Path(tempfile.mkdtemp(prefix="scummbucket-mix-"))
    try:
        wav = work / f"{output.stem}.wav"
        mixed = audio_mix.write_mix(wav, entries, start_ms, end_ms, provenance=record)
        result = encode_file(wav, output, fmt, quality=quality, ffmpeg=ffmpeg, rate=rate, channels=channels, run=run)
    finally:
        shutil.rmtree(work, ignore_errors=True)  # our own temporary folder
    return dict(result, frames=mixed["frames"], clipped=mixed["clipped"])
