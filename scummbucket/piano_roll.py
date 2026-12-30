"""Notes of a Standard MIDI File as a piano roll (pure Python; the Workbench only draws it).

Reads format 0 and 1 files, honours tempo changes, and pairs each note-on with its note-off so a
roll can show bars with lengths. Nothing here plays or renders sound.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Note:
    start: float
    end: float
    channel: int
    pitch: int
    velocity: int


@dataclass(frozen=True)
class Roll:
    notes: tuple
    duration: float

    @property
    def channels(self):
        return sorted({note.channel for note in self.notes})

    def pitch_range(self):
        if not self.notes:
            return 48, 84
        low, high = min(n.pitch for n in self.notes), max(n.pitch for n in self.notes)
        return max(0, low - 1), min(127, max(high + 1, low + 12))


def _vlq(data, cursor):
    value = 0
    while True:
        byte = data[cursor]
        cursor += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, cursor


def messages(data):
    """Every channel message of an SMF, as ``(seconds, status byte, first, second)`` in playing order.

    ``ValueError`` when ``data`` is not a readable MIDI file."""
    if data[:4] != b"MThd" or len(data) < 14:
        raise ValueError("Not a Standard MIDI File")
    count = int.from_bytes(data[10:12], "big")
    division = int.from_bytes(data[12:14], "big")
    if division & 0x8000 or division == 0:
        raise ValueError("SMPTE time division is not supported")
    cursor = 8 + int.from_bytes(data[4:8], "big")
    events, tempos = [], [(0, 500000)]
    try:
        for _ in range(count):
            if data[cursor:cursor + 4] != b"MTrk":
                break
            length = int.from_bytes(data[cursor + 4:cursor + 8], "big")
            track = data[cursor + 8:cursor + 8 + length]
            cursor += 8 + length
            tick, at, status = 0, 0, None
            while at < len(track):
                delta, at = _vlq(track, at)
                tick += delta
                byte = track[at]
                if byte == 0xFF:
                    kind = track[at + 1]
                    size, at = _vlq(track, at + 2)
                    if kind == 0x51 and size == 3:
                        tempos.append((tick, int.from_bytes(track[at:at + 3], "big")))
                    at += size
                    if kind == 0x2F:
                        break
                    continue
                if byte in (0xF0, 0xF7):
                    size, at = _vlq(track, at + 1)
                    at += size
                    continue
                if byte & 0x80:
                    status, at = byte, at + 1
                if status is None:
                    raise ValueError("MIDI data starts without a status byte")
                width = 1 if status >> 4 in (0xC, 0xD) else 2
                events.append((tick, status, track[at], track[at + 1] if width == 2 else 0))
                at += width
    except IndexError as exc:
        raise ValueError("The MIDI file is cut short") from exc
    tempos.sort(key=lambda row: row[0])

    def seconds(tick):
        total, last_tick, tempo = 0.0, 0, 500000
        for at, value in tempos:
            if at >= tick:
                break
            total += (at - last_tick) * tempo / division / 1e6
            last_tick, tempo = at, value
        return total + (tick - last_tick) * tempo / division / 1e6

    events.sort(key=lambda row: row[0])
    return [(seconds(tick), *rest) for tick, *rest in events]


def parse(data):
    """The ``Roll`` of an SMF; ``ValueError`` when ``data`` is not a readable MIDI file."""
    events = [(at, status & 15, pitch, velocity if status >> 4 == 0x9 else 0)
              for at, status, pitch, velocity in messages(data) if status >> 4 in (0x8, 0x9)]
    open_notes, notes = {}, []
    for at, channel, pitch, velocity in events:
        key = channel, pitch
        if velocity:
            if key in open_notes:  # retriggered without a note-off: close the earlier one
                started, loudness = open_notes.pop(key)
                notes.append(Note(started, at, channel, pitch, loudness))
            open_notes[key] = at, velocity
        elif key in open_notes:
            started, loudness = open_notes.pop(key)
            notes.append(Note(started, at, channel, pitch, loudness))
    end = events[-1][0] if events else 0.0
    for (channel, pitch), (started, loudness) in open_notes.items():
        notes.append(Note(started, max(end, started), channel, pitch, loudness))
    notes.sort(key=lambda note: (note.start, note.channel, note.pitch))
    return Roll(tuple(notes), max([end, *(note.end for note in notes)]))


def parse_file(path):
    with open(path, "rb") as stream:
        return parse(stream.read())
