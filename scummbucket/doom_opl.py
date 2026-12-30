"""Plays Doom's music with the AdLib instruments that the WAD holds (``GENMIDI``), on a small model of the AdLib chip.

The instruments are ARCHIVE DECODED: they are the registers the game gives to the chip. The sound is a SYNTHETIC reproduction. The chip
model is our own, written from what is publicly known about the Yamaha YM3812 (docs/DOOM_WAD.md). It is not cycle exact. How the game's sound
library shares nine voices and turns volumes and notes into registers was read in Chocolate Doom's source and is written here in our own
way, ENGINE-SOURCE BACKED; no code or table is copied from it. Pure Python, no Tk.
"""

from array import array
from collections import defaultdict, namedtuple
from functools import lru_cache
from math import ceil, log2, pi, sin
from operator import add
import struct

from .doom_wad import WadError
from .piano_roll import messages

RATE = 49716                # the chip's own sample rate
VOICES = 9
HEADER = b"#OPL_II#"
MELODIC, DRUMS, FIRST_DRUM = 128, 47, 35
FIXED_NOTE, SECOND_VOICE = 1, 4
LOUDEST = 120               # the game's music slider at its end; louder channels are held to it
SILENT = 511                # the chip's attenuation runs from 0 to 511 in steps of 3/16 dB
MAX_SECONDS = 1800
VERSION = 1                 # raise it when the sound changes, so that saved renders are made again

Operator = namedtuple("Operator", "tremolo vibrato holds scales_rate multiple attack decay sustain release waveform key_scale level")
Voice = namedtuple("Voice", "modulator carrier feedback additive offset")
Instrument = namedtuple("Instrument", "name fixed double tuning note voices")


def _operator(raw):
    flags, attack, sustain, waveform, scale, level = raw
    multiple = flags & 15
    return Operator(bool(flags & 0x80), bool(flags & 0x40), bool(flags & 0x20), bool(flags & 0x10), multiple, attack >> 4, attack & 15,
                    sustain >> 4, sustain & 15, waveform & 3, scale >> 6, level & 63)


def decode_instruments(data):
    """The 175 instruments of a ``GENMIDI`` lump: 128 melodic ones, then the drums for notes 35 to 81."""
    count = MELODIC + DRUMS
    if data[:8] != HEADER:
        raise WadError("not an AdLib instrument bank")
    if len(data) < 8 + 36 * count:
        raise WadError("the AdLib instrument bank is cut short")
    found = []
    for number in range(count):
        flags, tuning, note = struct.unpack_from("<HBB", data, 8 + 36 * number)
        voices = []
        for part in (0, 1):
            at = 12 + 36 * number + 16 * part
            feedback = data[at + 6]
            voices.append(Voice(_operator(data[at:at + 6]), _operator(data[at + 7:at + 13]), feedback >> 1 & 7, bool(feedback & 1),
                                struct.unpack_from("<h", data, at + 14)[0]))
        name = data[8 + 36 * count + 32 * number:][:32].partition(b"\0")[0].decode("latin-1").strip()
        found.append(Instrument(name, bool(flags & FIXED_NOTE), bool(flags & SECOND_VOICE), tuning, note, tuple(voices)))
    return found


def loudness(volume):
    """The sound library's volume curve, 0 to 127. Our own formula; its largest error against the curve in DOOM2.EXE 1.9 is 1 of 127."""
    return round(1.5 * volume if volume < 26 else 127 + 38 * log2(volume / 127))


def pitch(note, bend, tuning=0):
    """The chip's ``(frequency number, block)`` for a note; ``bend`` and ``tuning`` in 1/32 semitone."""
    while note < 0:
        note += 12
    while note > 95:
        note -= 12
    scaled = 880 * 2 ** ((note - 69 + (bend + tuning) / 32) / 12) * 2 ** 20 / RATE      # one octave up: the instruments halve it
    block = 0
    while scaled >= 1023.5 and block < 7:
        scaled, block = scaled / 2, block + 1
    return min(1023, round(scaled)), block


Note = namedtuple("Note", "start instrument part pitches levels off end")   # times in samples; the last three relative to the start


def _split(instrument, part, volume, channel_volume):
    """The two attenuation levels (modulator, carrier) for a note at this volume."""
    voice = instrument.voices[part]
    carrier = 63 - (loudness(volume) * 2 * (loudness(min(LOUDEST, channel_volume)) + 1) >> 9)
    level = voice.modulator.level
    return (max(level, carrier) if voice.additive and level != 63 else level), carrier


def sequence(midi, instruments):
    """Share the nine voices among the notes as the game's sound library does. Returns ``Note`` rows."""
    class Channel:
        def __init__(self, order):
            self.order, self.program, self.volume, self.bend = order, 0, 100, 0

    # The library orders the channels as MUS does, with the drums last.
    channels = {number: Channel(15 if number == 9 else number - (number > 9)) for number in range(16)}
    free, busy, done = list(range(VOICES)), [], []

    class Playing:
        pass

    last = {}

    def release(voice, at):
        voice.off = at
        busy.remove(voice)
        free.append(voice.slot)

    def tune(voice):
        instrument, channel = voice.instrument, voice.channel
        note = instrument.note if instrument.fixed else voice.key_note + instrument.voices[voice.part].offset
        return pitch(note, channel.bend, instrument.tuning // 2 - 64 if voice.part else 0)

    def start(channel, instrument, part, note, key, volume, at):
        if not free:
            return
        voice = Playing()
        voice.slot, voice.channel, voice.instrument, voice.part = free.pop(0), channel, instrument, part
        voice.key, voice.key_note, voice.volume, voice.at, voice.off = key, note, volume, at, None
        if voice.slot in last:
            last[voice.slot].cut = at
        last[voice.slot] = voice
        voice.cut = None
        voice.pitches = [(at, tune(voice))]
        voice.levels = [(at, _split(instrument, part, volume, channel.volume))]
        busy.append(voice)
        done.append(voice)

    end = 0
    for seconds, status, first, second in messages(midi):
        if seconds > MAX_SECONDS:
            raise WadError(f"music longer than {MAX_SECONDS // 60} minutes is not played")
        at, kind, channel = round(seconds * RATE), status >> 4, channels[status & 15]
        end = max(end, at)
        if kind == 9 and second:
            if channel.order == 15:
                if not FIRST_DRUM <= first < FIRST_DRUM + DRUMS:
                    continue
                instrument, note = instruments[MELODIC + first - FIRST_DRUM], 60
            else:
                instrument, note = instruments[channel.program], first
            if not free:
                # Second voices go first, then the channel that comes last.
                chosen = busy[0]
                for voice in busy:
                    if voice.part or voice.channel.order >= chosen.channel.order:
                        chosen = voice
                release(chosen, at)
            for part in range(1 + instrument.double):
                start(channel, instrument, part, note, first, second, at)
        elif kind in (8, 9):
            for voice in [voice for voice in busy if voice.channel is channel and voice.key == first]:
                release(voice, at)
        elif kind == 0xB and first == 7:
            channel.volume = second
            for voice in last.values():
                # A released note keeps its channel only until then, so its volume stays.
                if voice in busy and voice.channel is channel:
                    voice.levels.append((at, _split(voice.instrument, voice.part, voice.volume, second)))
        elif kind == 0xB and first == 123:
            for voice in [voice for voice in busy if voice.channel is channel]:
                release(voice, at)
        elif kind == 0xC:
            channel.program = first
        elif kind == 0xE:
            channel.bend = second - 64
            moved = [voice for voice in busy if voice.channel is channel]
            for voice in moved:
                voice.pitches.append((at, tune(voice)))
            busy[:] = [voice for voice in busy if voice.channel is not channel] + moved
    rows = []
    for voice in done:
        off = voice.off if voice.off is not None else end
        rows.append(Note(voice.at, voice.instrument, voice.part, tuple((at - voice.at, value) for at, value in voice.pitches),
                         tuple((at - voice.at, value) for at, value in voice.levels), off - voice.at,
                         None if voice.cut is None else voice.cut - voice.at))
    return rows, end


@lru_cache(maxsize=None)
def _row(waveform, attenuation):
    """One cycle of a waveform in 1,024 steps at an attenuation, as the chip's whole numbers."""
    if attenuation >= SILENT:
        return (0,) * 1024
    peak = 4084 * 2 ** (-attenuation / 32)
    cycle = []
    for step in range(1024):
        height = sin((step + 0.5) * pi / 512)
        if waveform == 1:
            height = max(0, height)
        elif waveform == 2:
            height = abs(height)
        elif waveform == 3:
            height = abs(height) if not step & 256 else 0
        cycle.append(int(peak * height))
    return tuple(cycle)


def _key_scale(setting, number, block):
    """Attenuation for higher notes: none, 3, 1.5 or 6 dB an octave."""
    high = number >> 6
    base = (4 * ceil(32 + 8 * log2(high)) if high else 0) - 32 * (8 - block)
    return max(0, base) >> (8, 1, 2, 0)[setting]


def _envelope(operator, number, block, off, limit):
    """``[(sample, attenuation)]`` of one operator from key on; ends at ``limit`` or at silence."""
    scale = block << 1 | number >> 8 & 1        # the sound library sets the chip's keyboard split to the lower bit
    scale = scale if operator.scales_rate else scale >> 2

    def interval(rate):
        """Samples between single steps, or None when the envelope stands still."""
        if not rate:
            return None
        rate = min(63, 4 * rate + scale)
        return 2 ** (13 - (rate >> 2)) / (1 + (rate & 3) / 4)

    points, at, level = [], 0.0, SILENT
    hold = 496 if operator.sustain == 15 else 16 * operator.sustain
    if operator.attack and min(63, 4 * operator.attack + scale) >= 60:
        level = 0
    points.append((0, level))
    phase = "decay" if not level else "attack"
    while at < limit:
        if at >= off and phase != "release":
            phase, at = "release", float(off)
        if phase == "decay" and level >= hold:
            phase = "sustain"
        if phase == "sustain" and operator.holds:
            step = None
        else:
            step = interval({"attack": operator.attack, "decay": operator.decay}.get(phase, operator.release))
        following = at + step if step else float(limit)
        if phase != "release" and following > off:
            if off >= limit:
                break
            at = float(off)
            continue
        if not step:
            break
        at = following
        if phase == "attack":
            level -= (level >> 3) + 1
            if level <= 0:
                level, phase = 0, "decay"
        else:
            level += 1
        if int(at) != points[-1][0]:
            points.append((int(at), level))
        else:
            points[-1] = points[-1][0], level
        if level >= SILENT:
            break
    return points


def render_note(note, limit):
    """The samples of one note, at most ``limit``."""
    voice = note.instrument.voices[note.part]
    if note.end is not None:
        limit = min(limit, note.end)
    if limit <= 0:
        return array("i")
    number, block = note.pitches[0][1]
    first, second = (_envelope(operator, number, block, note.off, limit) for operator in (voice.modulator, voice.carrier))
    if second[-1][1] >= SILENT and (not voice.additive or first[-1][1] >= SILENT):
        limit = min(limit, max(second[-1][0], first[-1][0] if voice.additive else 0) + 1)
    changes = defaultdict(list)
    for kind, rows in (("a", first), ("b", second), ("pitch", note.pitches), ("levels", note.levels)):
        for at, value in rows:
            if at < limit:
                changes[at].append((kind, value))
    if voice.modulator.vibrato or voice.carrier.vibrato or voice.modulator.tremolo or voice.carrier.tremolo:
        for at in range(0, limit, 1024):
            changes[at].append(("wobble", at // 1024))
    times = sorted(changes)
    state = {"a": SILENT, "b": SILENT, "wobble": 0}
    output, p1, p2, f1, f2 = array("i"), 0, 0, 0, 0
    shift = 9 - voice.feedback
    put = output.append
    for place, at in enumerate(times):
        for kind, value in changes[at]:
            state[kind] = value
        stop = times[place + 1] if place + 1 < len(times) else limit
        (number, block), levels = state["pitch"], state["levels"]
        rows, steps = [], []
        for operator, level, envelope in zip((voice.modulator, voice.carrier), levels, (state["a"], state["b"])):
            swing = abs(state["wobble"] % 13 - 6) if operator.tremolo else 0           # about 3.7 Hz, 1 dB
            rows.append(_row(operator.waveform, min(SILENT, envelope + 4 * level + _key_scale(operator.key_scale, number, block) + swing)))
            turned = number
            if operator.vibrato:                                                        # about 6 Hz, 7 cents
                depth = number >> 8
                turned += (0, depth >> 1, depth, depth >> 1, 0, -(depth >> 1), -depth, -(depth >> 1))[state["wobble"] % 8]
            multiple = operator.multiple
            multiple = {0: 0.5, 11: 10, 13: 12, 14: 15}.get(multiple, multiple)
            steps.append(int((turned << block) * multiple) >> 1)
        one, two = rows
        s1, s2 = steps
        if voice.additive:
            for _ in range(stop - at):
                f1, f2 = f2, one[(p1 >> 9) + (f1 + f2 >> shift) & 1023] if voice.feedback else one[p1 >> 9 & 1023]
                put(f2 + two[p2 >> 9 & 1023])
                p1 += s1
                p2 += s2
        elif voice.feedback:
            for _ in range(stop - at):
                f1, f2 = f2, one[(p1 >> 9) + (f1 + f2 >> shift) & 1023]
                put(two[(p2 >> 9) + f2 & 1023])
                p1 += s1
                p2 += s2
        else:
            for _ in range(stop - at):
                put(two[(p2 >> 9) + one[p1 >> 9 & 1023] & 1023])
                p1 += s1
                p2 += s2
    return output


def render(midi, bank, report=lambda fraction: None):
    """The whole song once as 16-bit mono samples at ``RATE``, with the last notes ringing out for up to two seconds."""
    instruments = decode_instruments(bank)
    notes, end = sequence(midi, instruments)
    total = end + 2 * RATE
    mixed, saved = array("i", bytes(4 * total)), {}
    for count, note in enumerate(notes):
        if count % 20 == 0:
            report(count / len(notes))
        key = note[1:]
        if key not in saved or note.start + len(saved[key]) > total:
            saved[key] = render_note(note, total - note.start)
        samples = saved[key]
        stop = note.start + len(samples)
        mixed[note.start:stop] = array("i", map(add, mixed[note.start:stop], samples))
    while total > end and not mixed[total - 1]:
        total -= 1
    return array("h", (max(-32768, min(32767, value)) for value in mixed[:total]))
