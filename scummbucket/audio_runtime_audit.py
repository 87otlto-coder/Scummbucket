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


def observed_boundaries(log, sound, frames):
    jumps = []
    returns = []
    previous = None
    for line in log.splitlines():
        if "MI2A jump" not in line:
            continue
        match = JUMP.search(line)
        if not match:
            raise ValueError("Malformed renderer jump event")
        frame, observed_sound, from_track, to_track, source_tick, destination_tick = map(int, match.groups())
        if observed_sound != sound:
            continue
        if not 0 <= frame < frames or (previous is not None and frame < previous["frame"]):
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
            "capture_end": "fixed_frame_budget", "natural_end_verified": False}


def audit_capture(directory):
    manifest = json.loads((directory / "manifest.json").read_bytes())
    sound, frames = manifest["requested_sound"], manifest["frames"]
    if type(sound) is not int or sound <= 0 or type(frames) is not int or frames <= 0:
        raise ValueError("Expected a single-sound fixed-budget capture")
    log = (directory / "console.log").read_text(encoding="utf-8", errors="replace")
    starts = re.findall(r"MI2A start room=(\d+) requested_sound=(\d+)\b", log)
    ends = re.findall(r"MI2A complete frames=(\d+)\b", log)
    renditions = re.findall(r"MI2A rendition sound=(\d+) tag=([0-9a-fA-F]{8})\b", log)
    driver = manifest["hardware"]
    _, expected_tag = DRIVERS[driver]
    if (starts != [(str(manifest["engine_room"]), str(sound))] or ends != [str(frames)]
            or renditions != [(str(sound), expected_tag.encode().hex())]
            or manifest["rendition_tag"] != expected_tag):
        raise ValueError("Capture start, finish or hardware trace disagrees with manifest")
    wav_path = (directory / manifest["wav"]).resolve()
    if not wav_path.is_relative_to(directory.resolve()):
        raise ValueError("WAV path escapes capture directory")
    with wave.open(str(wav_path), "rb") as wav:
        channels, width, rate = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
        if (channels, width, rate, wav.getnframes()) != (
                manifest["channels"], manifest["sample_width_bytes"], manifest["sample_rate"], frames):
            raise ValueError("WAV geometry differs from capture manifest")
        digest = sha256()
        for index in range(0, frames, 65536):
            count = min(65536, frames - index)
            block = wav.readframes(count)
            if len(block) != count * channels * width:
                raise ValueError("Capture WAV is truncated")
            digest.update(block)
    if digest.hexdigest() != manifest["pcm_sha256"]:
        raise ValueError("Capture PCM hash differs from manifest")
    boundaries = observed_boundaries(log, sound, frames)
    return {"sound": sound, "hardware": driver, "rendition_tag": expected_tag, "sample_rate": rate,
            "capture_frames": frames, "pcm_sha256": digest.hexdigest(), **boundaries}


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
