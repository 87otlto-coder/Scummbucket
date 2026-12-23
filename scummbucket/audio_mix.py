"""Audio tracks in Create: placement, mixing, cue markers and blank (audio-only) scenes (pure, tested).

Placement, gain and the mix itself are AUTHORED: the game never played these files together. The
mix is a plain sum at 48 kHz 16-bit stereo, clipped to 16 bits (the number of clipped samples is
reported). Files at another rate are resampled by linear interpolation, which is stated in the
notes. Cues come from each file's ``<wav>.cues.json`` sidecar (see ``music_cues``), shifted to the
track's start, and keep their own evidence label.
"""

from array import array
from dataclasses import asdict, dataclass
from io import BytesIO
from operator import add
from pathlib import Path
import sys
import wave

from .asset_media import digest_file
from .music_cues import make_cue, make_sheet, read_sidecar, write_sidecar, write_wav_with_cues

RATE = 48000
CHANNELS = 2
MAX_GAIN = 400
BLANK_PREFIX = "blank:"
BLANK_SIZES = ((320, 200), (320, 144), (640, 400), (640, 480))


@dataclass(frozen=True)
class AudioTrack:
    name: str
    path: str
    sha256: str
    start_ms: int = 0
    gain: int = 100      # percent, AUTHORED
    muted: bool = False


def validate_track(row):
    """A project row -> ``AudioTrack`` (raises ``ValueError`` on anything malformed)."""
    if not isinstance(row, dict):
        raise ValueError("Invalid audio track in project")
    try:
        track = AudioTrack(**row)
    except TypeError as exc:
        raise ValueError("Invalid audio track in project") from exc
    if (not isinstance(track.name, str) or not isinstance(track.path, str) or not isinstance(track.sha256, str)
            or len(track.sha256) != 64 or type(track.start_ms) is not int or not 0 <= track.start_ms <= 600_000
            or type(track.gain) is not int or not 0 <= track.gain <= MAX_GAIN or type(track.muted) is not bool):
        raise ValueError(f"Invalid audio track {row.get('name')!r} in project")
    return track


def track_rows(tracks):
    return [asdict(track) for track in tracks]


def restore_tracks(rows):
    if rows is None:
        return ()
    if not isinstance(rows, list):
        raise ValueError("Invalid audio tracks in project")
    return tuple(validate_track(row) for row in rows)


def read_wav(path):
    """``(rate, frames, samples)`` with samples as interleaved 16-bit stereo; 8/16-bit mono/stereo PCM only."""
    try:
        reader = wave.open(str(path), "rb")
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"{Path(path).name} is not a plain PCM WAV ({exc})") from exc
    with reader:
        channels, width, rate, frames = (reader.getnchannels(), reader.getsampwidth(), reader.getframerate(),
                                         reader.getnframes())
        data = reader.readframes(frames)
    if channels not in (1, 2) or width not in (1, 2):
        raise ValueError(f"{Path(path).name}: only 8- or 16-bit mono or stereo PCM WAV files can be mixed")
    if width == 1:
        samples = array("h", ((value - 128) << 8 for value in data))
    else:
        samples = array("h")
        samples.frombytes(data[:len(data) - len(data) % 2])
        if sys.byteorder == "big":
            samples.byteswap()
    if channels == 1:
        stereo = array("h", bytes(4 * len(samples)))
        stereo[0::2] = samples
        stereo[1::2] = samples
        samples = stereo
    return rate, len(samples) // CHANNELS, samples


def resample(samples, rate, target=RATE):
    """Linear interpolation of interleaved stereo samples (used only when a file is not 48 kHz)."""
    if rate == target:
        return samples
    frames = len(samples) // CHANNELS
    count = frames * target // rate
    out = array("h", bytes(2 * CHANNELS * count))
    step = rate / target
    for n in range(count):
        position = n * step
        i = int(position)
        fraction = position - i
        j = min(i + 1, frames - 1)
        for c in range(CHANNELS):
            a, b = samples[i * CHANNELS + c], samples[j * CHANNELS + c]
            out[n * CHANNELS + c] = int(a + (b - a) * fraction)
    return out


def track_from_file(path, start_ms=0, name=None):
    path = Path(path).resolve()
    rate, frames, _ = read_wav(path)
    if not frames:
        raise ValueError(f"{path.name} holds no audio")
    return AudioTrack(name or path.stem, str(path), digest_file(path), int(start_ms))


def track_length_ms(path):
    rate, frames, _ = read_wav(path)
    return frames * 1000 // rate


def resolve_track(track, project_path=None):
    """The track's file at its saved path or beside the project, checked against its SHA-256."""
    saved = Path(track.path)
    candidates = [saved]
    if project_path is not None:
        candidates.append(Path(project_path).resolve().parent / saved.name)
    changed = []
    for candidate in dict.fromkeys(candidates):
        if candidate.is_file():
            if digest_file(candidate) == track.sha256:
                return candidate.resolve()
            changed.append(str(candidate))
    if changed:
        raise ValueError(f"Audio track {track.name!r} changed at {', '.join(changed)} (its fingerprint differs). "
                         f"Place the original {saved.name} beside the project.")
    raise FileNotFoundError(f"Audio track {track.name!r} is missing at {saved}. Place {saved.name} beside the project.")


def window_frames(start_ms, end_ms, rate=RATE):
    if end_ms <= start_ms:
        raise ValueError("The audio window must end after it starts")
    return round((end_ms - start_ms) * rate / 1000)


def mix(entries, start_ms, end_ms, *, rate=RATE, read=read_wav):
    """Sum ``entries`` (``(AudioTrack, path)``) over the scene window. Returns ``(pcm, clipped, notes)``."""
    length = window_frames(start_ms, end_ms, rate)
    accumulator = array("i", bytes(4 * length * CHANNELS))
    notes = []
    for track, path in entries:
        if track.muted or track.gain == 0:
            continue
        source_rate, _, samples = read(path)
        if source_rate != rate:
            samples = resample(samples, source_rate, rate)
            notes.append(f"{track.name}: resampled from {source_rate} Hz to {rate} Hz (linear interpolation)")
        offset = round((track.start_ms - start_ms) * rate / 1000)
        first = max(0, -offset)
        begin = max(0, offset)
        count = min(len(samples) // CHANNELS - first, length - begin)
        if count <= 0:
            continue
        piece = samples[first * CHANNELS:(first + count) * CHANNELS]
        if track.gain != 100:
            piece = array("i", (value * track.gain // 100 for value in piece))
        target = slice(begin * CHANNELS, (begin + count) * CHANNELS)
        accumulator[target] = array("i", map(add, accumulator[target], piece))
    clipped = sum(1 for value in accumulator if value > 32767 or value < -32768)
    pcm = array("h", (32767 if v > 32767 else -32768 if v < -32768 else v for v in accumulator)) if clipped else \
        array("h", accumulator)
    if clipped:
        notes.append(f"{clipped} samples clipped in the sum; lower a track's gain")
    return pcm, clipped, notes


def track_cues(entries, start_ms, end_ms, *, rate=RATE, sidecar=read_sidecar):
    """A start cue for each audible track (AUTHORED) and its sidecar cues, shifted into the window."""
    length = window_frames(start_ms, end_ms, rate)
    cues, loops = [], []
    for track, path in entries:
        if track.muted:
            continue
        offset = (track.start_ms - start_ms) * rate / 1000
        if 0 <= offset <= length:
            cues.append(make_cue(f"{track.name}: track start", "start", offset, rate, "AUTHORED placement",
                                 "authored", track=track.name))
        try:
            sheet = sidecar(path)
        except (OSError, ValueError):
            sheet = None
        if not sheet:
            continue
        scale = rate / sheet["sample_rate"]
        for cue in sheet["cues"]:
            frame = offset + cue["frame"] * scale
            if 0 <= frame <= length:
                cues.append(make_cue(f"{track.name}: {cue['name']}", cue["kind"], frame, rate, cue["evidence"],
                                     cue["status"], track=track.name, **cue.get("detail", {})))
        for loop in sheet["loops"]:
            a, b = offset + loop["start_frame"] * scale, offset + loop["end_frame"] * scale
            if 0 <= a < b <= length:
                loops.append(dict(loop, name=f"{track.name}: {loop['name']}", start_frame=round(a), end_frame=round(b)))
    return cues, loops


def marker_times(entries, *, sidecar=read_sidecar):
    """``[(track name, start ms, end ms or None, [(cue ms, status), ...])]`` for drawing the timeline."""
    rows = []
    for track, path in entries:
        cues, end = [], None
        try:
            sheet = sidecar(path) if path else None
        except (OSError, ValueError):
            sheet = None
        if sheet:
            rate = sheet["sample_rate"]
            end = track.start_ms + sheet["frames"] * 1000 // rate
            cues = [(track.start_ms + cue["frame"] * 1000 // rate, cue["status"]) for cue in sheet["cues"]]
        rows.append((track.name, track.start_ms, end, cues))
    return rows


def pcm_wav(pcm, rate=RATE):
    data = array("h", pcm)
    if sys.byteorder == "big":
        data.byteswap()
    buffer = BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setparams((CHANNELS, 2, rate, 0, "NONE", "not compressed"))
        writer.writeframes(data.tobytes())
    return buffer.getvalue()


def track_source(path, sidecar=read_sidecar):
    """``{"source": …}`` when the cue sheet beside the file says where the sound comes from, else empty."""
    try:
        sheet = sidecar(path)
    except (OSError, ValueError):
        return {}
    return {"source": sheet["provenance"]} if sheet and sheet.get("provenance") else {}


def write_mix(output, entries, start_ms, end_ms, *, rate=RATE, provenance=None):
    """Write the mixed WAV (new file only) with cue chunks and a ``.cues.json`` sidecar."""
    from .extraction import _write_new_verified

    output = Path(output)
    if output.exists():
        raise FileExistsError(f"{output} already exists; choose a new name")
    pcm, clipped, notes = mix(entries, start_ms, end_ms, rate=rate)
    cues, loops = track_cues(entries, start_ms, end_ms, rate=rate)
    staged = output.with_name(output.name + ".partial.wav")
    if staged.exists():
        raise FileExistsError(f"{staged} is left from an earlier export; remove it or choose a new name")
    _write_new_verified(staged, pcm_wav(pcm, rate))
    try:
        record = dict(provenance or {}, window_ms=[start_ms, end_ms],
                      tracks=[dict(asdict(track), resolved=str(path), **track_source(path)) for track, path in entries],
                      mix="plain sum, 16-bit clip, AUTHORED placement and gain")
        sheet = make_sheet(output.name, rate, len(pcm) // CHANNELS, cues, loops,
                           ["Track placement and gain are AUTHORED."] + notes, record, None)
        write_wav_with_cues(staged, output, sheet)
        sheet["wav_sha256"] = digest_file(output)
        write_sidecar(output, sheet)
    finally:
        staged.unlink(missing_ok=True)  # our own staging file, never a user file
    return {"output": str(output), "frames": len(pcm) // CHANNELS, "cues": len(sheet["cues"]), "clipped": clipped,
            "notes": notes}


def is_blank(asset):
    return asset.key.startswith(BLANK_PREFIX)


def blank_key(width, height):
    if (width, height) not in BLANK_SIZES:
        raise ValueError(f"Blank scenes are {', '.join(f'{w}×{h}' for w, h in BLANK_SIZES)}")
    return f"{BLANK_PREFIX}{width}x{height}"


def blank_scene(key, duration_ms=8000):
    """A black, empty stage for audio-only (or text-only) projects. Nothing in it comes from a game."""
    from PIL import Image

    from .compiled_scene import Scene

    if not key.startswith(BLANK_PREFIX):
        raise ValueError("Not a blank scene key")
    try:
        width, height = map(int, key[len(BLANK_PREFIX):].split("x"))
    except ValueError as exc:
        raise ValueError(f"Invalid blank scene {key!r}") from exc
    blank_key(width, height)
    return Scene(Image.new("RGBA", (width, height), (0, 0, 0, 255)), (0, 0), (width, height), duration_ms, (),
                 source={"blank": [width, height], "evidence": "AUTHORED (blank stage)"})
