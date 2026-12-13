"""Named cues for rendered music: sidecar JSON and WAV ``cue ``/``smpl`` chunks (pure, tested).

See ``docs/MI2_MUSIC_STITCHING_DESIGN_20261212.md`` for what each evidence label means here.

A cue sheet::

    {"schema": "scummbucket-audio-cues/1", "wav": "sound-103.wav", "wav_sha256": "...",
     "sample_rate": 48000, "frames": 1234567,
     "cues": [{"name", "kind", "frame", "seconds", "evidence", "status", "detail"}],
     "loops": [{"name", "start_frame", "end_frame", "evidence", "status"}],
     "notes": [...], "provenance": {...}}

``status`` is ``observed`` (the renderer reported it), ``decoded`` (read from the game data) or
``suggested`` (an inference). Rendered WAVs are never modified: chunks only go into new copies.
"""

from hashlib import sha256
import json
from pathlib import Path
import struct

SCHEMA = "scummbucket-audio-cues/1"
KINDS = ("start", "room_entry", "marker", "hook", "jump", "loop_start", "loop_end", "transition",
         "destination_start", "outgoing_stop", "clip")
STATUSES = ("observed", "decoded", "suggested", "authored")


def make_cue(name, kind, frame, rate, evidence, status, **detail):
    if kind not in KINDS or status not in STATUSES:
        raise ValueError(f"Unknown cue kind or status: {kind}, {status}")
    frame = int(round(frame))
    return {"name": name, "kind": kind, "frame": frame, "seconds": round(frame / rate, 6),
            "evidence": evidence, "status": status, "detail": detail}


def make_sheet(wav_name, sample_rate, frames, cues=(), loops=(), notes=(), provenance=None, wav_sha256=None):
    cues = sorted((c for c in cues if 0 <= c["frame"] <= frames), key=lambda c: (c["frame"], c["name"]))
    loops = [loop for loop in loops if 0 <= loop["start_frame"] < loop["end_frame"] <= frames]
    return {"schema": SCHEMA, "wav": wav_name, "wav_sha256": wav_sha256, "sample_rate": sample_rate,
            "frames": frames, "cues": cues, "loops": loops, "notes": list(notes), "provenance": provenance or {}}


def validate_sheet(sheet):
    if sheet.get("schema") != SCHEMA:
        raise ValueError("Expected a ScummBucket audio cue sheet")
    for cue in sheet["cues"]:
        if cue["kind"] not in KINDS or cue["status"] not in STATUSES or type(cue["frame"]) is not int:
            raise ValueError(f"Invalid cue {cue.get('name')!r}")
    for loop in sheet["loops"]:
        if not 0 <= loop["start_frame"] < loop["end_frame"] <= sheet["frames"]:
            raise ValueError("Invalid loop in cue sheet")
    return sheet


def sidecar_path(wav):
    wav = Path(wav)
    return wav.with_name(wav.name + ".cues.json")


def write_sidecar(wav, sheet):
    """Write (or refresh) ``<wav>.cues.json``; only a cue sheet is ever replaced, never other files."""
    path = sidecar_path(wav)
    if path.exists():
        try:
            if json.loads(path.read_bytes()).get("schema") != SCHEMA:
                raise ValueError(f"{path.name} exists and is not a cue sheet; it was left alone")
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name} exists and is not a cue sheet; it was left alone") from exc
    staged = path.with_name(path.name + ".partial")
    staged.write_text(json.dumps(validate_sheet(sheet), indent=2) + "\n", encoding="utf-8")
    staged.replace(path)
    return path


def read_sidecar(wav):
    path = sidecar_path(wav)
    return validate_sheet(json.loads(path.read_bytes())) if path.is_file() else None


# -- RIFF ---------------------------------------------------------------------------------------

def riff_chunks(data):
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("Not a RIFF WAVE file")
    declared = struct.unpack_from("<I", data, 4)[0] + 8
    if declared != len(data):
        raise ValueError("RIFF size disagrees with the file length")
    chunks, pos = [], 12
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError("Truncated RIFF chunk header")
        tag, size = data[pos:pos + 4], struct.unpack_from("<I", data, pos + 4)[0]
        body = data[pos + 8:pos + 8 + size]
        if len(body) != size:
            raise ValueError(f"Truncated {tag!r} chunk")
        chunks.append((tag, body))
        pos += 8 + size + (size & 1)
    return chunks


def pcm_format(chunks):
    fmt = next((body for tag, body in chunks if tag == b"fmt "), None)
    if fmt is None or len(fmt) < 16:
        raise ValueError("WAV has no fmt chunk")
    code, channels, rate, _, align, bits = struct.unpack_from("<HHIIHH", fmt)
    if code != 1:
        raise ValueError("Only plain PCM WAV files get cue chunks")
    data = next((body for tag, body in chunks if tag == b"data"), None)
    if data is None:
        raise ValueError("WAV has no data chunk")
    return {"channels": channels, "rate": rate, "bits": bits, "align": align, "frames": len(data) // align}


def _chunk(tag, body):
    return tag + struct.pack("<I", len(body)) + body + (b"\0" if len(body) & 1 else b"")


def cue_chunks(sheet, rate):
    """``cue `` + ``LIST/adtl`` labels and, when there are loops, ``smpl`` bodies."""
    points, labels = [], []
    for number, cue in enumerate(sheet["cues"], 1):
        points.append(struct.pack("<II4sIII", number, cue["frame"], b"data", 0, 0, cue["frame"]))
        text = f"{cue['name']} [{cue['status']}]".encode("ascii", "replace") + b"\0"
        labels.append(_chunk(b"labl", struct.pack("<I", number) + text))
    out = []
    if points:
        out.append(_chunk(b"cue ", struct.pack("<I", len(points)) + b"".join(points)))
        out.append(_chunk(b"LIST", b"adtl" + b"".join(labels)))
    loops = [loop for loop in sheet["loops"] if loop["status"] in ("observed", "decoded")]
    if loops:
        period = round(1_000_000_000 / rate)
        header = struct.pack("<9I", 0, 0, period, 60, 0, 0, 0, len(loops), 0)
        body = b"".join(struct.pack("<6I", n, 0, loop["start_frame"], loop["end_frame"] - 1, 0, 0)
                        for n, loop in enumerate(loops))
        out.append(_chunk(b"smpl", header + body))
    return out, len(points), len(loops)


def write_wav_with_cues(source, output, sheet):
    """Copy ``source`` to a new ``output`` with cue, label and loop chunks. Never touches ``source``.

    Existing cue/smpl/adtl chunks in the source are replaced in the copy (they would conflict)."""
    from .extraction import _write_new_verified

    data = Path(source).read_bytes()
    chunks = riff_chunks(data)
    fmt = pcm_format(chunks)
    if fmt["frames"] != sheet["frames"] or fmt["rate"] != sheet["sample_rate"]:
        raise ValueError("The cue sheet was made for a different WAV (length or sample rate differ)")
    kept = [(tag, body) for tag, body in chunks
            if tag not in (b"cue ", b"smpl") and not (tag == b"LIST" and body[:4] == b"adtl")]
    extra, cues, loops = cue_chunks(sheet, fmt["rate"])
    body = b"WAVE" + b"".join(_chunk(tag, chunk) for tag, chunk in kept) + b"".join(extra)
    if len(body) + 8 > 0xFFFFFFFF:
        raise ValueError("The WAV with cues would exceed 4 GB")
    _write_new_verified(Path(output), b"RIFF" + struct.pack("<I", len(body)) + body)
    return {"output": str(output), "cue_points": cues, "loops": loops}


def read_wav_cues(path):
    chunks = riff_chunks(Path(path).read_bytes())
    cues, labels, loops = {}, {}, []
    for tag, body in chunks:
        if tag == b"cue ":
            count = struct.unpack_from("<I", body)[0]
            for n in range(count):
                number, position, _, _, _, offset = struct.unpack_from("<II4sIII", body, 4 + 24 * n)
                cues[number] = offset
        elif tag == b"LIST" and body[:4] == b"adtl":
            pos = 4
            while pos < len(body):
                sub, size = body[pos:pos + 4], struct.unpack_from("<I", body, pos + 4)[0]
                if sub == b"labl":
                    number = struct.unpack_from("<I", body, pos + 8)[0]
                    labels[number] = body[pos + 12:pos + 8 + size].rstrip(b"\0").decode("ascii", "replace")
                pos += 8 + size + (size & 1)
        elif tag == b"smpl":
            count = struct.unpack_from("<I", body, 28)[0]
            for n in range(count):
                _, _, start, end, _, _ = struct.unpack_from("<6I", body, 36 + 24 * n)
                loops.append((start, end + 1))
    return {"cues": [(number, cues[number], labels.get(number)) for number in sorted(cues)], "loops": loops}


# -- deriving cues ------------------------------------------------------------------------------

def control_cues(events, rate, frames, *, ppqn=480, observed_jump_frames=()):
    """Decoded markers and hooks of track 0 on a straight pass from the start.

    The pass ends at the first unconditional jump (hook 0), loop event, or observed jump: after that
    straight-pass times no longer hold, so later events are counted in a note, not cued."""
    rows = sorted((e for e in events if e.get("track") == 0 and e.get("imuse")), key=lambda e: e["tick"])
    horizon, reason = None, None
    for event in rows:
        kind = event["imuse"]["type"]
        if (kind == "jump_hook" and event["imuse"]["hook_id"] == 0) or kind == "loop":
            horizon, reason = event["linear_microseconds"] / 1e6, f"{kind} at tick {event['tick']}"
            break
    if observed_jump_frames:
        first = min(observed_jump_frames) / rate
        if horizon is None or first < horizon:
            horizon, reason = first, "the first jump the renderer observed"
    cues, loops, skipped = [], [], 0
    for event in rows:
        control = event["imuse"]
        seconds = event["linear_microseconds"] / 1e6
        frame = seconds * rate
        if frame > frames:
            continue
        beyond = horizon is not None and seconds > horizon + 1e-9
        if control["type"] == "marker":
            if beyond:
                skipped += 1
                continue
            for marker in control.get("marker_ids") or [None]:
                cues.append(make_cue(f"Marker {marker} (tick {event['tick']})", "marker", frame, rate,
                                     "ARCHIVE DECODED (straight pass)", "decoded", tick=event["tick"], marker=marker))
        elif control["type"] == "jump_hook":
            hook, target = control["hook_id"], control["destination_track"]
            destination = control["destination_absolute_tick"]
            if beyond:
                skipped += 1
                continue
            unconditional = hook == 0
            cues.append(make_cue(
                f"Hook {hook} → track {target} tick {destination}" + (" (always)" if unconditional else " (if armed)"),
                "hook", frame, rate, "ARCHIVE DECODED (straight pass); hooks other than 0 need the script to arm them",
                "decoded", tick=event["tick"], hook=hook, destination_track=target, destination_tick=destination))
            if unconditional and target == 0 and destination < event["tick"]:
                start = tick_seconds(events, ppqn, destination)
                loops.append({"name": f"Hook 0 loop: tick {destination} to {event['tick']}",
                              "start_frame": round(start * rate), "end_frame": round(frame),
                              "evidence": "ARCHIVE DECODED", "status": "decoded"})
    notes = []
    if skipped:
        notes.append(f"{skipped} later markers/hooks are not cued: straight-pass times stop at {reason}.")
    return cues, loops, notes


def tick_seconds(events, ppqn, tick):
    """Seconds of ``tick`` on a straight pass of track 0, from track 0's tempo events (default 500000)."""
    changes = sorted((e["tick"], e["microseconds_per_quarter"]) for e in events
                     if e.get("track") == 0 and e.get("type") == "tempo")
    seconds, last, tempo = 0.0, 0, 500000
    for at, value in changes:
        if at >= tick:
            break
        seconds += (at - last) * tempo / ppqn / 1e6
        last, tempo = at, value
    return seconds + (tick - last) * tempo / ppqn / 1e6


def render_cues(evidence, rate, frames):
    """Observed jumps in one render (``MI2A jump`` lines kept in the render's evidence)."""
    from .audio_runtime_audit import JUMP

    cues, jumps = [], []
    for line in evidence.get("jump_events") or ():
        match = JUMP.search(line)
        if not match:
            continue
        frame, sound, from_track, to_track, source_tick, destination_tick = map(int, match.groups())
        jumps.append(frame)
        cues.append(make_cue(f"Jump: track {from_track} tick {source_tick} → track {to_track} tick {destination_tick}",
                             "jump", frame, rate, "RUNTIME OBSERVED (renderer, 128-frame resolution)", "observed",
                             sound=sound, from_track=from_track, to_track=to_track,
                             source_tick=source_tick, destination_tick=destination_tick))
    for row in evidence.get("jumps") or ():
        if isinstance(row, dict) and "frame" in row and row["frame"] not in jumps:
            jumps.append(row["frame"])
            cues.append(make_cue(f"Jump: track {row['from_track']} tick {row['source_tick']} → track "
                                 f"{row['to_track']} tick {row['destination_tick']}", "jump", row["frame"], rate,
                                 "RUNTIME OBSERVED (renderer, 128-frame resolution)", "observed", **row))
    return cues, sorted(jumps)


def observed_loops(jump_cues, events, ppqn, rate):
    """A loop for each observed track-0 backward jump; its start is the destination tick's straight-pass time."""
    loops = []
    for cue in jump_cues:
        d = cue["detail"]
        if d.get("from_track") == d.get("to_track") == 0 and d["destination_tick"] < d["source_tick"]:
            start = round(tick_seconds(events, ppqn, d["destination_tick"]) * rate)
            if start < cue["frame"]:
                loops.append({"name": f"Observed loop back to tick {d['destination_tick']}", "start_frame": start,
                              "end_frame": cue["frame"], "status": "observed",
                              "evidence": "end RUNTIME OBSERVED, start ARCHIVE DECODED"})
    return loops


def mi1_loop(points, rate):
    start, end = points
    return {"name": "Game loop (MI1 music data)", "start_frame": round(start * rate), "end_frame": round(end * rate),
            "evidence": "ARCHIVE DECODED, checked against renders", "status": "decoded"}


def room_entry_cue(rooms, rate, status="decoded"):
    names = ", ".join(str(room) for room in rooms)
    return make_cue(f"Room entry (started by room {names})" if rooms else "Start", "room_entry" if rooms else "start",
                    0, rate, "SCRIPT-STATIC ALIGNED (scripts that start this sound)" if rooms else "render start",
                    status, rooms=list(rooms))


def wav_info(path):
    chunks = riff_chunks(Path(path).read_bytes())
    fmt = pcm_format(chunks)
    return fmt, sha256(Path(path).read_bytes()).hexdigest()


def build_sheet(wav, *, evidence=None, control_events=None, ppqn=480, mi1_points=None, rooms=(), provenance=None):
    """Everything the evidence gives for one rendered WAV."""
    fmt, digest = wav_info(wav)
    rate, frames = fmt["rate"], fmt["frames"]
    cues = [room_entry_cue(rooms, rate)]
    loops, notes = [], []
    jump_cues, jump_frames = render_cues(evidence or {}, rate, frames)
    cues += jump_cues
    if control_events:
        decoded, decoded_loops, more = control_cues(control_events, rate, frames, ppqn=ppqn,
                                                    observed_jump_frames=jump_frames)
        cues += decoded
        notes += more
        observed = observed_loops(jump_cues, control_events, ppqn, rate)
        loops += observed or decoded_loops
    if mi1_points:
        loops.append(mi1_loop(mi1_points, rate))
        cues += [make_cue("Loop start", "loop_start", round(mi1_points[0] * rate), rate, "ARCHIVE DECODED", "decoded"),
                 make_cue("Loop end", "loop_end", round(mi1_points[1] * rate), rate, "ARCHIVE DECODED", "decoded")]
    if not control_events and not mi1_points and not jump_cues:
        notes.append("No markers, hooks or loops are known for this sound.")
    return make_sheet(Path(wav).name, rate, frames, cues, loops, notes, provenance, digest)


def mi2_control_events(source, sound, tag):
    """``(events, ppqn)`` of one MI2 rendition read from the original game files (ZIP or folder)."""
    from .inspector import inspect_archive
    from .music import parse_rendition, resources, sound_rendition_chunks

    archive, data = inspect_archive(source)
    if data is None:
        raise ValueError("The MI2 game files could not be read")
    row = next((r for r in resources(archive, "DSOU") if r[0] == sound and r[3] is not None), None)
    if row is None:
        raise ValueError(f"Sound {sound} is not in the game files")
    _, _, start, end, _ = row
    _, outer = sound_rendition_chunks(data, start, end)
    for found, a, b in outer:
        if found == tag.encode("ascii"):
            info, _, events = parse_rendition(data, a, b)
            if info.get("status") != "midi_parsed":
                raise ValueError(f"Sound {sound} {tag.strip()} has no MIDI events")
            return events, info["ppqn"]
    raise ValueError(f"Sound {sound} has no {tag.strip()} rendition")


RENDITION_TAGS = {"adlib": "ADL ", "mt32": "ROL ", "pcspk": "SPK "}


def native_sheet(wav, *, game, sound, hardware, evidence=None, game_source=None, mi1_points=None, rooms=(),
                 provenance=None, control_reader=None):
    """The cue sheet for one native render of a library sound.

    MI2: decoded track-0 markers and hooks of the same rendition (ADL/ROL/SPK) read from the game files,
    plus the render's observed jumps. MI1: decoded loop points (v4 music has no iMUSE hooks; its RO
    ``Ax`` markers are UNKNOWN, so none are cued). Both: a room-entry cue naming the rooms whose scripts
    start the sound."""
    events, ppqn, notes = None, 480, []
    tag = RENDITION_TAGS.get(hardware)
    if game == "monkey2" and tag and game_source:
        try:
            events, ppqn = (control_reader or mi2_control_events)(game_source, sound, tag)
        except (OSError, ValueError) as exc:
            notes.append(f"Decoded markers and hooks unavailable: {exc}")
    elif game == "monkey2":
        notes.append("Decoded markers and hooks need the original game files (import them with Import game files…).")
    else:
        notes.append("MI1 music has no iMUSE markers or hooks; only loop points and room starts are cued.")
    record = dict(provenance or {}, game=game, sound=sound, hardware=hardware)
    sheet = build_sheet(wav, evidence=evidence, control_events=events, ppqn=ppqn, mi1_points=mi1_points,
                        rooms=rooms, provenance=record)
    sheet["notes"] = notes + sheet["notes"]
    return sheet
