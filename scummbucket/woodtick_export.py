"""Validate instrumented ScummVM runs and export the suite, themes and bridges."""
from array import array
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import wave
import zipfile

RATE = 48000
FRAME_BYTES = 4
THEMES = {
    101: "Woodtick", 111: "Carpenter", 103: "Bloody_Lip_Bar",
    104: "Wally", 110: "Laundromat", 152: "Swamp_Rot_Inn",
}
ROOMS = {7: 101, 15: 111, 9: 103, 8: 104, 14: 110, 12: 152}
ORDER = (7, 15, 7, 9, 7, 8, 7, 14, 7, 12)
CYCLE_SECONDS = {101: 99.11485, 111: 37.168, 103: 35.398,
                 104: 38.938, 110: 35.398, 152: 35.398}


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def events(directory):
    events = []
    for line in (directory / "console.log").read_text().splitlines():
        match = re.fullmatch(r"WARNING: WTR (\w+) (.*)!", line)
        if match:
            fields = dict((name, int(value)) for name, value in
                          re.findall(r"(\w+)=(\d+)", match[2]))
            events.append(dict(kind=match[1], **fields))
    if not events or events[-1]["kind"] != "complete":
        raise ValueError(f"{directory} lacks a successful completion event")
    if (directory / "woodtick.s16le").stat().st_size != events[-1]["frames"] * FRAME_BYTES:
        raise ValueError(f"{directory} trace and PCM length disagree")
    return events


def unique(rows, kind, **fields):
    matching = [row for row in rows if row["kind"] == kind and
                all(row.get(name) == value for name, value in fields.items())]
    if len(matching) != 1:
        raise ValueError(f"Expected one {kind} event for {fields}, found {len(matching)}")
    return matching[0]


def span(rows, request, end):
    return [event for event in rows if request <= event.get("frame", -1) < end]


def wraps(rows, sound):
    return [row["frame"] for row in rows if row["kind"] == "hook" and
            row["sound"] == sound and row["track"] == row["target"] == row["hook"] == 0
            and row["source_tick"] > (row["beat"] - 1) * 480 + row["tick"]]


def read_frames(directory, start, end):
    with (directory / "woodtick.s16le").open("rb") as stream:
        stream.seek(start * FRAME_BYTES)
        data = stream.read((end - start) * FRAME_BYTES)
    if len(data) != (end - start) * FRAME_BYTES:
        raise ValueError(f"Short read in {directory}")
    return data


def write_wav(path, data, fade=0, silence=0):
    samples = array("h")
    samples.frombytes(data)
    if sys.byteorder == "big":
        samples.byteswap()
    if fade:
        first = len(samples) - 2 * fade
        for frame in range(fade):
            gain = (1 + math.cos(math.pi * frame / (fade - 1))) / 2
            samples[first + 2 * frame] = round(samples[first + 2 * frame] * gain)
            samples[first + 2 * frame + 1] = round(samples[first + 2 * frame + 1] * gain)
    if silence:
        samples.extend([0] * (2 * silence))
    peak = max(-min(samples), max(samples))
    if peak < 100 or peak >= 32767:
        raise ValueError(f"Silent or clipping audio in {path.name}: {peak}")
    if not any(samples[::2]) or not any(samples[1::2]):
        raise ValueError(f"Missing stereo channel in {path.name}")
    if sys.byteorder == "big":
        samples.byteswap()
    payload = samples.tobytes()
    with wave.open(str(path), "wb") as writer:
        writer.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        writer.writeframes(payload)
    with wave.open(str(path), "rb") as reader:
        if (reader.getnchannels(), reader.getsampwidth(), reader.getframerate()) != (2, 2, RATE):
            raise ValueError(path)
        if reader.getnframes() * FRAME_BYTES != len(payload):
            raise ValueError(path)
    return dict(filename=path.name, seconds=len(samples) / (2 * RATE),
                frames=len(samples) // 2, peak=peak, clipped_samples=0,
                sha256=checksum(path))


def verify_pcm_prefix(first, second, frames):
    size = frames * FRAME_BYTES
    with (first / "woodtick.s16le").open("rb") as master, (second / "woodtick.s16le").open("rb") as solo:
        while size:
            amount = min(size, 1024 * 1024)
            if master.read(amount) != solo.read(amount):
                raise ValueError(f"PCM differs before incoming cue in {second}")
            size -= amount


def export(work, output, source_hashes, save_hash, renderer_hash):
    master, repeat = work / "final-0", work / "master-check"
    master_hash = checksum(master / "woodtick.s16le")
    if master_hash != checksum(repeat / "woodtick.s16le"):
        raise ValueError("Independent suite renders did not reproduce the same PCM")

    rows = events(master)
    if rows != events(repeat):
        raise ValueError("Independent suite traces disagree")
    requests = [row for row in rows if row["kind"] == "request"]
    if [(row["from"], row["to"]) for row in requests] != list(zip(ORDER, ORDER[1:])):
        raise ValueError("Unexpected room sequence")

    for sound, duration in CYCLE_SECONDS.items():
        loops = wraps(rows, sound)
        expected = 1 if sound == 101 else 2
        if len(loops) != expected:
            raise ValueError(f"Wrong number of loop wraps for {sound}")
        if expected == 2 and abs((loops[1] - loops[0]) / RATE - duration) > 0.06:
            raise ValueError(f"Unexpected rendered loop duration for {sound}")

    staging = work / "package"
    staging.mkdir(exist_ok=True)
    master_end = rows[-1]["end"]
    master_file = output / "Woodtick_Village_Suite_AdLib.wav"
    suite_info = write_wav(master_file, read_frames(master, 0, master_end),
                           fade=round(0.65 * RATE), silence=round(0.15 * RATE))

    clips = []
    for i, request in enumerate(requests, 1):
        limit = requests[i]["frame"] if i < len(requests) else master_end
        owner, destination = ROOMS[request["from"]], ROOMS[request["to"]]
        relevant = span(rows, request["frame"], limit)
        jump, = [row for row in relevant if row["kind"] == "jump" and
                 row["sound"] == owner and row["from_track"] != row["to_track"]]
        arrival = unique(relevant, "sequence", sound=destination)["frame"]
        marker = unique(relevant, "marker", owner=owner, marker=1, command=8, sound=destination)
        if marker["frame"] != arrival:
            raise ValueError(f"Destination was not started by marker 1 for transition {i}")
        stop = unique(relevant, "stop", sound=owner, track=jump["to_track"])["frame"]

        isolated = work / f"final-{i}"
        solo_rows = events(isolated)
        if jump not in solo_rows or marker not in solo_rows:
            raise ValueError(f"Isolated transition {i} followed a different script branch")
        unique(solo_rows, "isolated", sound=destination, frame=arrival)
        if unique(span(solo_rows, request["frame"], solo_rows[-1]["end"]),
                  "stop", sound=owner, track=jump["to_track"])["frame"] != stop:
            raise ValueError(f"Isolated transition {i} ended at a different frame")
        verify_pcm_prefix(master, isolated, arrival)

        clip_start = jump["frame"]
        clip_end = stop + RATE // 4
        wav_path = staging / f"{i:02d}_{THEMES[owner]}_to_{THEMES[destination]}.wav"
        info = write_wav(wav_path, read_frames(isolated, clip_start, clip_end),
                         fade=RATE // 25)
        clips.append(dict(change=i, from_sound=owner, to_sound=destination,
                          from_room=request["from"], to_room=request["to"],
                          transition_track=jump["to_track"], transition_source_tick=jump["source_tick"],
                          transition_destination_tick=jump["destination_tick"],
                          request_frame=request["frame"], bridge_frame=clip_start,
                          marker_1_frame=arrival, outgoing_stop_frame=stop,
                          bridge_seconds=round(clip_start / RATE, 6),
                          destination_seconds=round(arrival / RATE, 6),
                          outgoing_stop_seconds=round(stop / RATE, 6), **info))

    themes = []
    for sound, title in THEMES.items():
        directory = work / f"theme-{sound}"
        solo_rows = events(directory)
        unique(solo_rows, "sequence", frame=0, sound=sound, track=0)
        loop, = wraps(solo_rows, sound)
        if solo_rows[-1]["end"] - loop not in (0, 128):
            raise ValueError(f"Wrong end for standalone {title}")
        # Retain the opening pickup and full theme through the first authored wrap.
        path = staging / f"{sound}_{title}.wav"
        info = write_wav(path, read_frames(directory, 0, loop),
                         fade=RATE // 50, silence=RATE // 10)
        themes.append(dict(sound=sound, name=title, loop_wrap_frame=loop,
                           authored_cycle_seconds=CYCLE_SECONDS[sound], **info))

    with (staging / "transition-timeline.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(clips[0]))
        writer.writeheader()
        writer.writerows(clips)

    manifest = dict(
        renderer="ScummVM iMUSE + DOSBox OPL (AdLib), 48 kHz stereo signed 16-bit",
        original_archive_sha256=source_hashes, room7_save_sha256=save_hash,
        render_executable_sha256=renderer_hash,
        raw_pcm_sha256=master_hash, repeat_pcm_identical=True, repeat_trace_identical=True,
        seed=20261129, instrument_trace_resolution_frames=128,
        master=suite_info, authored_loop_wrap_frames={sound: wraps(rows, sound)
                                                       for sound in THEMES},
        themes=themes, bridges=clips,
    )
    (staging / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (staging / "suite-imuse-trace.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    with zipfile.ZipFile(output / "Woodtick_Themes_and_Bridges.zip", "w",
                         compression=zipfile.ZIP_DEFLATED, compresslevel=3) as bundle:
        for path in sorted(staging.iterdir()):
            folder = "bridges" if path.suffix == ".wav" and len(path.name.split("_", 1)[0]) == 2 else (
                "themes" if path.suffix == ".wav" else "evidence")
            bundle.write(path, f"{folder}/{path.name}")
    return suite_info
