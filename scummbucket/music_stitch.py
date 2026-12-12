"""Stitched MI2 room sequences from rendered themes and bridges (pure apart from file I/O; tested).

The evidence and its limits are in ``docs/MI2_MUSIC_STITCHING_DESIGN_20261212.md``. In short: the
Woodtick village handoffs were rendered by the external Woodtick backend (``render-music --preset
woodtick``), which leaves six theme WAVs and nine bridge WAVs with a manifest of observed frames.
A stitched sequence for a chosen path reuses those renders:

* each room's theme plays from its entry for at least the chosen dwell (AUTHORED);
* the outgoing theme is cut where its track 0 reaches the bridge's own source tick (the point at
  which the game released that very transition; RUNTIME OBSERVED in the preset);
* the bridge plays from there. It is the game's own mix of the transition track and the start of the
  destination (marker 1 starts it; RUNTIME OBSERVED), so the handoff itself is not a sum of stems;
* the destination theme takes over where the bridge render ends, at the same position counted from
  marker 1, with a 40 ms crossfade over the bridge's faded tail (AUTHORED splice; the two renders
  come from separate synthesizer runs, so voices may differ slightly);
* a theme longer than one pass repeats from its decoded loop point (ARCHIVE DECODED loop; the splice
  is AUTHORED, made 20 ms before the wrap because the theme WAVs fade there).

Pairs without a rendered bridge are refused unless ``allow_suggested`` is set, in which case the
standalone renders are joined at the next decoded marker 0 with a 50 ms fade (SUGGESTED).
"""

from array import array
from hashlib import sha256
from operator import add
import json
from pathlib import Path
import sys
import wave
import zipfile

from .music_cues import make_cue, make_sheet, tick_seconds

RATE = 48000
CHANNELS = 2
THEME_FADE = RATE // 50          # woodtick_export fades the last 20 ms of each theme before the wrap
BRIDGE_FADE = RATE // 25         # ... and the last 40 ms of each bridge
SUGGESTED_FADE = RATE // 20      # 50 ms, AUTHORED
END_FADE = RATE                  # 1 s fade at the end of the sequence, AUTHORED
JOB_SCHEMA = "scummbucket-stitch-job/1"


def read_pcm(path):
    with wave.open(str(path), "rb") as reader:
        if (reader.getnchannels(), reader.getsampwidth(), reader.getframerate()) != (CHANNELS, 2, RATE):
            raise ValueError(f"{Path(path).name} must be 48 kHz 16-bit stereo")
        samples = array("h")
        samples.frombytes(reader.readframes(reader.getnframes()))
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


def write_pcm(path, samples):
    from .extraction import _write_new_verified
    from io import BytesIO

    data = array("h", samples)
    if sys.byteorder == "big":
        data.byteswap()
    buffer = BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setparams((CHANNELS, 2, RATE, 0, "NONE", "not compressed"))
        writer.writeframes(data.tobytes())
    return _write_new_verified(Path(path), buffer.getvalue())


class Preset:
    """The Woodtick preset deliverables: ``manifest.json`` plus ``Woodtick_Themes_and_Bridges.zip``."""

    def __init__(self, folder):
        self.folder = Path(folder)
        manifest = self.folder / "manifest.json"
        bundle = self.folder / "Woodtick_Themes_and_Bridges.zip"
        if not manifest.is_file() or not bundle.is_file():
            raise ValueError(f"{self.folder} is not a Woodtick preset output (manifest.json and "
                             "Woodtick_Themes_and_Bridges.zip expected)")
        self.manifest = json.loads(manifest.read_bytes())
        self.bundle = bundle
        self.themes = {row["sound"]: row for row in self.manifest["themes"]}
        self.bridges = {(row["from_room"], row["to_room"]): row for row in self.manifest["bridges"]}
        self.rooms = {}
        for row in self.manifest["bridges"]:
            self.rooms[row["from_room"]] = row["from_sound"]
            self.rooms[row["to_room"]] = row["to_sound"]

    def extract(self, name, folder, digest):
        """Copy one WAV out of the bundle into ``folder`` (checked against the manifest hash)."""
        target = Path(folder) / name
        if target.is_file() and sha256(target.read_bytes()).hexdigest() == digest:
            return target
        with zipfile.ZipFile(self.bundle) as archive:
            member = next((m for m in archive.namelist() if m.endswith("/" + name)), None)
            if member is None:
                raise ValueError(f"{name} is missing from {self.bundle.name}")
            data = archive.read(member)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"{name} in {self.bundle.name} differs from its manifest hash")
        staged = target.with_name(target.name + ".partial")
        staged.write_bytes(data)
        staged.replace(target)
        return target


def parse_path(text):
    """``"7, 9, 7"`` or ``"7 9:103 7"`` -> ``[(room, sound or None), ...]``."""
    steps = []
    for part in text.replace(",", " ").split():
        room, _, sound = part.partition(":")
        try:
            steps.append((int(room), int(sound) if sound else None))
        except ValueError as exc:
            raise ValueError("Rooms must be numbers, optionally room:sound (for example 7, 9, 7)") from exc
    if len(steps) < 2:
        raise ValueError("Give at least two rooms")
    return steps


def plan(steps, preset, *, allow_suggested=False, standalone=None):
    """One row per room and per change, saying which rule applies and which renders it needs."""
    rooms = []
    for room, sound in steps:
        known = preset.rooms.get(room) if preset else None
        if sound is None:
            sound = known
        if sound is None:
            raise ValueError(f"Room {room} has no known music in the rendered village tour; write it as "
                             f"{room}:sound (the sound the room's scripts start)")
        rooms.append({"room": room, "sound": sound, "evidence": "RUNTIME OBSERVED (preset)" if known == sound
                      else "given by you (AUTHORED)"})
    changes = []
    for a, b in zip(rooms, rooms[1:]):
        bridge = preset.bridges.get((a["room"], b["room"])) if preset else None
        if bridge and bridge["from_sound"] == a["sound"] and bridge["to_sound"] == b["sound"]:
            changes.append({"rule": "rendered-bridge", "bridge": bridge})
        elif allow_suggested:
            if standalone is None:
                raise ValueError("Suggested joins need the standalone native renders of both sounds")
            changes.append({"rule": "suggested-marker-cut"})
        else:
            available = ", ".join(f"{x}→{y}" for x, y in sorted(preset.bridges)) if preset else "none"
            raise ValueError(f"No rendered transition for room {a['room']} → {b['room']}. Rendered: {available}. "
                             "Tick 'Allow suggested joins' to join them at a marker instead (SUGGESTED).")
    return rooms, changes


class Theme:
    """A theme render that can be read for any length (repeating from its decoded loop point)."""

    def __init__(self, samples, wrap_frame, loop_start_frame, *, faded_tail=THEME_FADE):
        self.samples = samples
        self.wrap = wrap_frame
        self.loop_start = loop_start_frame
        self.splice = wrap_frame - faded_tail      # last frame before the faded tail
        self.restart = loop_start_frame - faded_tail
        if not 0 < self.restart < self.splice <= len(samples) // CHANNELS:
            raise ValueError("Theme loop points do not fit the render")
        self.cycle = self.splice - self.restart

    def frames(self, count):
        """``count`` frames from the start, repeating the loop; also the frames where the loop wrapped."""
        out = array("h", self.samples[:min(count, self.splice) * CHANNELS])
        wraps = []
        while len(out) // CHANNELS < count:
            wraps.append(len(out) // CHANNELS)
            take = min(self.cycle, count - len(out) // CHANNELS)
            out.extend(self.samples[self.restart * CHANNELS:(self.restart + take) * CHANNELS])
        return out, wraps

    def occurrences(self, frame_in_pass, after):
        """Frames (from the theme's start) where the first-pass position ``frame_in_pass`` recurs at or after ``after``."""
        if frame_in_pass >= after:
            return frame_in_pass
        if frame_in_pass < self.restart:
            return None
        k = -(-(after - frame_in_pass) // self.cycle)
        return frame_in_pass + k * self.cycle


def mix_into(target, source, offset):
    """Add ``source`` into ``target`` at frame ``offset`` (int32 accumulator); grows the target."""
    start = offset * CHANNELS
    need = start + len(source)
    if len(target) < need:
        target.extend(array("i", bytes(4 * (need - len(target)))))
    target[start:need] = array("i", map(add, target[start:need], source))


def fade_in(samples, mute, frames):
    """Silence the first ``mute`` frames, then ramp up over ``frames``."""
    total = len(samples) // CHANNELS
    for n in range(min(mute + frames, total)):
        gain = 0.0 if n < mute else (n - mute) / frames
        for c in range(CHANNELS):
            samples[n * CHANNELS + c] = int(samples[n * CHANNELS + c] * gain)


def fade_out(samples, frames):
    total = len(samples) // CHANNELS
    for n in range(min(frames, total)):
        gain = n / frames
        at = (total - 1 - n) * CHANNELS
        for c in range(CHANNELS):
            samples[at + c] = int(samples[at + c] * gain)


def clamp(accumulator):
    clipped = sum(1 for value in accumulator if value > 32767 or value < -32768)
    if not clipped:
        return array("h", accumulator), 0
    return array("h", (32767 if v > 32767 else -32768 if v < -32768 else v for v in accumulator)), clipped


def assemble(rooms, changes, themes, bridges, *, dwell_seconds, last_seconds, ticks_to_frames,
             standalone_markers=None, progress=None):
    """Mix the sequence. ``themes[sound]`` is a ``Theme``; ``bridges[(a, b)]`` the bridge samples;
    ``ticks_to_frames(sound, tick)`` the straight-pass frame of a track-0 tick."""
    mix = array("i")
    cues = []
    entry = 0
    dwell = round(dwell_seconds * RATE)
    handover = 0  # frames of this room's theme already supplied by the previous bridge render
    for index, room in enumerate(rooms):
        theme = themes[room["sound"]]
        cues.append(make_cue(f"Room {room['room']} entry (sound {room['sound']})", "room_entry", entry, RATE,
                             room["evidence"], "observed" if index and changes[index - 1]["rule"] == "rendered-bridge"
                             else "authored", room=room["room"], sound=room["sound"]))
        if index == len(rooms) - 1:
            length = round(last_seconds * RATE)
            samples, wraps = theme.frames(length)
            fade_in(samples, handover, BRIDGE_FADE if handover else 0)
            fade_out(samples, min(END_FADE, length))
            mix_into(mix, samples, entry)
            cues += [make_cue("Loop repeat (decoded loop point, AUTHORED splice)", "loop_start", entry + w, RATE,
                              "ARCHIVE DECODED loop", "decoded") for w in wraps]
            cues.append(make_cue("End (1 s fade, AUTHORED)", "clip", entry + length, RATE, "AUTHORED", "authored"))
            break
        change = changes[index]
        nxt = rooms[index + 1]
        if change["rule"] == "rendered-bridge":
            bridge = change["bridge"]
            position = ticks_to_frames(room["sound"], bridge["transition_source_tick"])
            jump = theme.occurrences(position, max(dwell, handover + BRIDGE_FADE))
            if jump is None:
                raise ValueError(f"Sound {room['sound']} never returns to tick {bridge['transition_source_tick']}")
            samples, wraps = theme.frames(jump)
            fade_in(samples, handover, BRIDGE_FADE if handover else 0)
            mix_into(mix, samples, entry)
            stem = bridges[(room["room"], nxt["room"])]
            mix_into(mix, stem, entry + jump)
            arrival = entry + jump + bridge["marker_1_frame"] - bridge["bridge_frame"]
            stop = entry + jump + bridge["outgoing_stop_frame"] - bridge["bridge_frame"]
            cues += [make_cue("Loop repeat (decoded loop point, AUTHORED splice)", "loop_start", entry + w, RATE,
                              "ARCHIVE DECODED loop", "decoded") for w in wraps]
            cues.append(make_cue(f"Transition {room['room']}→{nxt['room']} (track {bridge['transition_track']}, "
                                 f"from tick {bridge['transition_source_tick']})", "transition", entry + jump, RATE,
                                 "RUNTIME OBSERVED (Woodtick preset render)", "observed",
                                 track=bridge["transition_track"], source_tick=bridge["transition_source_tick"]))
            cues.append(make_cue(f"Outgoing sound {room['sound']} stops", "outgoing_stop", stop, RATE,
                                 "RUNTIME OBSERVED (Woodtick preset render)", "observed"))
            bridge_end = entry + jump + len(stem) // CHANNELS
            handover = max(0, bridge_end - BRIDGE_FADE - arrival)
            cues.append(make_cue(f"Room {nxt['room']} theme takes over from the bridge (40 ms crossfade, AUTHORED)",
                                 "clip", arrival + handover, RATE, "AUTHORED splice", "authored"))
            entry = arrival
        else:
            markers = standalone_markers(room["sound"])
            cut = next((frame for frame in markers if frame >= dwell), None)
            if cut is None:
                raise ValueError(f"Sound {room['sound']} has no decoded marker 0 after the dwell to join at")
            samples, wraps = theme.frames(cut + SUGGESTED_FADE)
            fade_in(samples, handover, BRIDGE_FADE if handover else 0)
            fade_out(samples, SUGGESTED_FADE)
            mix_into(mix, samples, entry)
            cues.append(make_cue(f"Suggested join {room['room']}→{nxt['room']} at a marker 0 (50 ms fade)",
                                 "transition", entry + cut, RATE, "SUGGESTED (no rendered transition)", "suggested"))
            entry = entry + cut
            handover = 0
        if progress:
            progress(index + 1, len(rooms))
    pcm, clipped = clamp(mix)
    return pcm, cues, clipped


def sound_timing(game_source, sound, tag="ADL "):
    """Track-0 tempo map, hook-0 loop and marker-0 ticks of one MI2 sound, from the game files."""
    from .music_cues import mi2_control_events

    events, ppqn = mi2_control_events(game_source, sound, tag)
    rows = sorted((e for e in events if e.get("track") == 0), key=lambda e: e["tick"])
    hook0 = next((e for e in rows if e.get("imuse", {}).get("type") == "jump_hook"
                  and e["imuse"]["hook_id"] == 0 and e["imuse"]["destination_track"] == 0), None)
    return {"ppqn": ppqn,
            "tempo": [(e["tick"], e["microseconds_per_quarter"]) for e in rows if e.get("type") == "tempo"],
            "loop_start_tick": hook0["imuse"]["destination_absolute_tick"] if hook0 else None,
            "loop_end_tick": hook0["tick"] if hook0 else None,
            "marker0_ticks": sorted({e["tick"] for e in rows if e.get("imuse", {}).get("type") == "marker"
                                     and 0 in e["imuse"].get("marker_ids", [])}),
            "has_ticks": len(rows)}


def run_job(job_folder, steps_text, *, preset_folder, game_source, dwell_seconds=20.0, last_seconds=30.0,
            allow_suggested=False, standalone=None, progress=None, cancelled=None):
    """Resumable: each step writes its result in ``job_folder`` and is skipped when it is already there.

    ``standalone(sound)`` returns the path of a standalone native AdLib render (for suggested joins)."""
    from .music_cues import write_sidecar, write_wav_with_cues

    folder = Path(job_folder)
    folder.mkdir(parents=True, exist_ok=True)
    state_path = folder / "job.json"
    state = json.loads(state_path.read_bytes()) if state_path.is_file() else {
        "schema": JOB_SCHEMA, "path": steps_text, "dwell_seconds": dwell_seconds, "last_seconds": last_seconds,
        "allow_suggested": allow_suggested, "done": []}
    if (state["path"], state["dwell_seconds"], state["last_seconds"], state["allow_suggested"]) != (
            steps_text, dwell_seconds, last_seconds, allow_suggested):
        raise ValueError(f"{folder} holds a different stitched sequence; choose a new folder")

    def save():
        staged = state_path.with_name("job.json.partial")
        staged.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        staged.replace(state_path)

    def step(name, fraction):
        if cancelled and cancelled():
            raise ValueError("Stopped. Run the stitched sequence again with the same folder to resume.")
        if progress:
            progress(name, fraction)

    preset = Preset(preset_folder)
    rooms, changes = plan(parse_path(steps_text), preset, allow_suggested=allow_suggested, standalone=standalone)
    sounds = sorted({room["sound"] for room in rooms})
    stems = folder / "stems"
    stems.mkdir(exist_ok=True)

    step("Extracting rendered themes and bridges", 0.05)
    files = {}
    for sound in sounds:
        theme = preset.themes.get(sound)
        if theme:
            files[("theme", sound)] = preset.extract(theme["filename"], stems, theme["sha256"])
        elif standalone:
            files[("theme", sound)] = Path(standalone(sound))
        else:
            raise ValueError(f"Sound {sound} has no rendered theme")
    for change, (a, b) in zip(changes, zip(rooms, rooms[1:])):
        if change["rule"] == "rendered-bridge":
            bridge = change["bridge"]
            files[("bridge", a["room"], b["room"])] = preset.extract(bridge["filename"], stems, bridge["sha256"])
    if "extract" not in state["done"]:
        state["done"].append("extract")
        save()

    step("Reading markers and loop points from the game files", 0.2)
    timing_path = folder / "timing.json"
    if timing_path.is_file():
        timing = {int(k): v for k, v in json.loads(timing_path.read_bytes()).items()}
    else:
        timing = {}
        for n, sound in enumerate(sounds):
            step(f"Reading sound {sound} from the game files", 0.2 + 0.2 * n / max(1, len(sounds)))
            timing[sound] = sound_timing(game_source, sound)
        staged = timing_path.with_name("timing.json.partial")
        staged.write_text(json.dumps(timing, indent=2) + "\n", encoding="utf-8")
        staged.replace(timing_path)
        state["done"].append("timing")
        save()

    def frames_of(sound, tick):
        row = timing[sound]
        events = [{"track": 0, "type": "tempo", "tick": t, "microseconds_per_quarter": v} for t, v in row["tempo"]]
        return round(tick_seconds(events, row["ppqn"], tick) * RATE)

    if "assemble" in state["done"] and state.get("result") and Path(state["result"]["wav"]).is_file():
        step("Done (already assembled in this folder)", 1.0)
        return state["result"]

    step("Mixing the sequence", 0.45)
    themes = {}
    for sound in sounds:
        samples = read_pcm(files[("theme", sound)])
        row = timing[sound]
        if row["loop_start_tick"] is None:
            raise ValueError(f"Sound {sound} has no decoded loop (hook 0); it cannot be held for the dwell")
        wrap = preset.themes[sound]["loop_wrap_frame"] if sound in preset.themes else frames_of(sound, row["loop_end_tick"])
        faded = THEME_FADE if sound in preset.themes else 0
        themes[sound] = Theme(samples, wrap, frames_of(sound, row["loop_start_tick"]), faded_tail=faded)
    bridges = {key[1:]: read_pcm(path) for key, path in files.items() if key[0] == "bridge"}
    markers = (lambda sound: [frames_of(sound, tick) for tick in timing[sound]["marker0_ticks"]])
    pcm, cues, clipped = assemble(rooms, changes, themes, bridges, dwell_seconds=dwell_seconds,
                                  last_seconds=last_seconds, ticks_to_frames=frames_of,
                                  standalone_markers=markers,
                                  progress=lambda done, total: step("Mixing the sequence", 0.45 + 0.4 * done / total))
    step("Writing the WAV and its cues", 0.9)
    base = "stitched-" + "-".join(str(room["room"]) for room in rooms)
    name, attempt = base, 1
    while (folder / f"{name}.wav").exists() or (folder / f"{name}.with-cues.wav").exists():
        attempt += 1  # an interrupted earlier attempt left a file: keep it, never overwrite
        name = f"{base}-{attempt}"
    wav = folder / f"{name}.wav"
    write_pcm(wav, pcm)
    notes = ["Dwell times and the end fade are AUTHORED. Each handoff is the bridge render itself (the game's "
             "own mix); the destination theme takes over after it with a 40 ms AUTHORED crossfade.",
             "The cut is placed where the game would release this very transition (the bridge's own source "
             "tick); the game itself would use the first marker after you walk through the door."]
    if clipped:
        notes.append(f"{clipped} samples clipped when the stems were added")
    provenance = {"preset_manifest_sha256": sha256((preset.folder / "manifest.json").read_bytes()).hexdigest(),
                  "renderer": preset.manifest.get("renderer"),
                  "render_executable_sha256": preset.manifest.get("render_executable_sha256"),
                  "original_archive_sha256": preset.manifest.get("original_archive_sha256"),
                  "rooms": rooms, "rules": [c["rule"] for c in changes],
                  "dwell_seconds": dwell_seconds, "last_seconds": last_seconds}
    from .music_cues import wav_info
    _, digest = wav_info(wav)
    sheet = make_sheet(wav.name, RATE, len(pcm) // CHANNELS, cues, [], notes, provenance, digest)
    write_sidecar(wav, sheet)
    with_cues = folder / f"{name}.with-cues.wav"
    write_wav_with_cues(wav, with_cues, sheet)
    result = {"wav": str(wav), "with_cues": str(with_cues), "cues": len(sheet["cues"]), "clipped": clipped,
              "seconds": round(len(pcm) / CHANNELS / RATE, 3), "rooms": [r["room"] for r in rooms]}
    state["done"].append("assemble")
    state["result"] = result
    save()
    step("Done", 1.0)
    return result
