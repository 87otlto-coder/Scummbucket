"""Validate observed sequencer jumps and fixed-length capture boundaries."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import wave

from .extraction import _write_new_verified
from .mi2_audio_render import DRIVERS


JUMP = re.compile(r"MI2A jump frame=(\d+) sound=(\d+) from_track=(\d+) "
                  r"to_track=(\d+) source_tick=(\d+) destination_tick=(\d+)\b")
STOP = re.compile(r"MI2A stop frame=(\d+) sound=(\d+) reason=([a-z_]+)\b")


def observed_boundaries(log, sound, frames):
    jumps = []
    returns = []
    previous = None
    stop = None
    for line in log.splitlines():
        if "MI2A stop" in line:
            match = STOP.search(line)
            if match is None:
                raise ValueError("Malformed renderer stop event")
            frame, observed_sound = map(int, match.groups()[:2])
            if observed_sound == sound:
                if stop is not None or not 0 <= frame < frames or (previous and frame < previous["frame"]):
                    raise ValueError("Stop frame is repeated, out of range or out of order")
                stop = {"frame": frame, "reason": match[3]}
            continue
        if "MI2A jump" not in line:
            continue
        match = JUMP.search(line)
        if not match:
            raise ValueError("Malformed renderer jump event")
        frame, observed_sound, from_track, to_track, source_tick, destination_tick = map(int, match.groups())
        if observed_sound != sound:
            continue
        if stop is not None or not 0 <= frame < frames or (previous is not None and frame < previous["frame"]):
            raise ValueError("Jump frame is out of range or out of order")
        row = {"frame": frame, "from_track": from_track, "to_track": to_track,
               "source_tick": source_tick, "destination_tick": destination_tick}
        jumps.append(row)
        if (previous and previous["frame"] < frame and from_track == to_track == previous["to_track"]
                and destination_tick == previous["destination_tick"] < source_tick):
            returns.append({"entry_frame": previous["frame"], "return_frame": frame,
                            "elapsed_frames": frame - previous["frame"],
                            "track": to_track, "entry_tick": destination_tick, "return_from_tick": source_tick})
        previous = row
    return {"jumps": jumps, "loop_traversals": returns,
            "capture_end": "fixed_frame_budget", "observed_stop": stop,
            "natural_end_verified": stop is not None and stop["reason"] == "end_of_track"}


def verify_native_log(log, sound, frames, driver, tag, room=None):
    if type(sound) is not int or sound <= 0 or type(frames) is not int or frames <= 0:
        raise ValueError("Expected a single-sound fixed-budget capture")
    starts = re.findall(r"MI2A start room=(\d+) requested_sound=(\d+)\b", log)
    ends = re.findall(r"MI2A complete frames=(\d+)\b", log)
    renditions = re.findall(r"MI2A rendition sound=(\d+) tag=([0-9a-fA-F]{8})\b", log)
    _, expected_tag = DRIVERS[driver]
    if (len(starts) != 1 or starts[0][1] != str(sound)
            or (room is not None and starts[0][0] != str(room)) or ends != [str(frames)]
            or renditions != [(str(sound), expected_tag.encode().hex())]
            or tag != expected_tag):
        raise ValueError("Capture start, finish or hardware trace disagrees with manifest")
    return expected_tag


def audit_trace_capture(manifest, log):
    sound, frames, driver = manifest["sound"], manifest["capture_frames"], manifest["hardware"]
    tag = verify_native_log(log, sound, frames, driver, manifest["rendition_tag"])
    signal = re.findall(r"MI2A signal_end frame_exclusive=(\d+) block_frames=(\d+)\b", log)
    if len(signal) != 1:
        raise ValueError("Expected one recorded mixer signal boundary")
    end, block = map(int, signal[0])
    if (not 0 < end <= frames or block != 128 or manifest["sample_rate"] != 48000
            or manifest["mixer_block_frames"] != block or manifest["last_nonzero_pcm_frame"] != end - 1
            or manifest["trailing_zero_pcm_frames"] != frames - end):
        raise ValueError("Trace mixer telemetry differs from capture manifest")
    boundaries = observed_boundaries(log, sound, frames)
    stop = boundaries["observed_stop"]
    if any(manifest[key] != value for key, value in boundaries.items()):
        raise ValueError("Trace playback boundaries differ from capture manifest")
    return {"sound": sound, "hardware": driver, "rendition_tag": tag, "sample_rate": 48000,
            "capture_frames": frames, "mixer_block_frames": block, **boundaries,
            "last_nonzero_pcm_frame": end - 1, "trailing_zero_pcm_frames": frames - end,
            "signal_span_frames_from_stop_block": max(0, end - stop["frame"]) if stop else None,
            "signal_evidence": "mixer_telemetry"}


def audit_capture(directory):
    manifest = json.loads((directory / "manifest.json").read_bytes())
    log = (directory / "console.log").read_text(encoding="utf-8", errors="replace")
    if manifest.get("mode") == "trace-only":
        return audit_trace_capture(manifest, log)
    sound, frames, driver = manifest["requested_sound"], manifest["frames"], manifest["hardware"]
    expected_tag = verify_native_log(log, sound, frames, driver,
                                     manifest["rendition_tag"], manifest["engine_room"])
    wav_path = (directory / manifest["wav"]).resolve()
    if not wav_path.is_relative_to(directory.resolve()):
        raise ValueError("WAV path escapes capture directory")
    with wave.open(str(wav_path), "rb") as wav:
        channels, width, rate = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
        if (channels, width, rate, wav.getnframes()) != (
                manifest["channels"], manifest["sample_width_bytes"], manifest["sample_rate"], frames):
            raise ValueError("WAV geometry differs from capture manifest")
        if width != 2 or wav.getcomptype() != "NONE":
            raise ValueError("Expected signed 16-bit PCM from the native mixer")
        digest = sha256()
        last_signal_frame = None
        for index in range(0, frames, 65536):
            count = min(65536, frames - index)
            block = wav.readframes(count)
            if len(block) != count * channels * width:
                raise ValueError("Capture WAV is truncated")
            digest.update(block)
            signal_bytes = len(block.rstrip(b"\0"))
            if signal_bytes:
                last_signal_frame = index + (signal_bytes - 1) // (channels * width)
    if digest.hexdigest() != manifest["pcm_sha256"]:
        raise ValueError("Capture PCM hash differs from manifest")
    boundaries = observed_boundaries(log, sound, frames)
    if last_signal_frame is None:
        raise ValueError("Capture WAV is digitally silent")
    silent_frames = frames - last_signal_frame - 1
    stop = boundaries["observed_stop"]
    tail = None
    if stop is not None:
        tail = {"captured_frames_from_stop": frames - stop["frame"],
                "signal_span_frames_from_stop": max(0, last_signal_frame - stop["frame"] + 1),
                "decayed_to_digital_silence_within_capture": silent_frames > 0}
    return {"sound": sound, "hardware": driver, "rendition_tag": expected_tag, "sample_rate": rate,
            "capture_frames": frames, "pcm_sha256": digest.hexdigest(), **boundaries,
            "last_nonzero_pcm_frame": last_signal_frame, "trailing_zero_pcm_frames": silent_frames,
            "pcm_tail_from_stop": tail}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = {"schema": "mi2-audio-runtime-boundaries/1",
                  "captures": [audit_capture(path) for path in args.capture]}
        _write_new_verified(args.output, (json.dumps(result, indent=2) + "\n").encode())
    except (KeyError, OSError, ValueError, wave.Error) as exc:
        parser.exit(2, f"Audio runtime audit failed: {exc}\n")
    print(f"Validated {len(result['captures'])} captures")


if __name__ == "__main__":
    main()
