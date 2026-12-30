"""Doom's MUS music as standard MIDI (written from the published format, docs/DOOM_WAD.md; no engine code).

The notes, their timing and the controllers are the file's own. The instruments are not: MIDI names General MIDI programs, while the
game plays them with the instrument bank in the WAD on the sound card that was set up.
"""

from collections import namedtuple
import struct

from .doom_wad import WadError

TICKS_PER_SECOND = 140
DIVISION = 70               # 70 ticks a quarter note at 120 quarter notes a minute is exactly 140 ticks a second
PERCUSSION = 15
FIRST_VOLUME = 127          # AUTHORED: the format gives no volume for a note that comes before any volume on its channel
CONTROLLERS = {1: 0, 2: 1, 3: 7, 4: 10, 5: 11, 6: 91, 7: 93, 8: 64, 9: 67}
SYSTEM = {10: 120, 11: 123, 12: 126, 13: 127, 14: 121}

Song = namedtuple("Song", "tag midi seconds notes skipped")


def _channel(number):
    """MIDI keeps percussion on its tenth channel; MUS keeps it on the sixteenth."""
    return 9 if number == PERCUSSION else number + (number >= 9)


def _length(value):
    parts = [value & 0x7F]
    while value := value >> 7:
        parts.append(value & 0x7F | 0x80)
    return bytes(reversed(parts))


def convert_mus(data):
    """A ``Song`` with the same events as a one-track MIDI file."""
    if data[:4] != b"MUS\x1a" or len(data) < 16:
        raise WadError("not MUS music")
    _, at = struct.unpack_from("<HH", data, 4)
    if at < 16:
        raise WadError("the music starts inside its own header")
    volumes, track, wait, total = [FIRST_VOLUME] * 16, bytearray(b"\0\xff\x51\x03\x07\xa1\x20"), 0, 0
    notes = skipped = 0

    def take():
        nonlocal at
        if at >= len(data):
            raise WadError("the music has no end event")
        at += 1
        return data[at - 1]

    def value():
        byte = take()
        if byte > 127:
            raise WadError(f"music byte {at - 1} is out of range ({byte})")
        return byte

    def put(*event):
        nonlocal wait
        track.extend(_length(wait) + bytes(event))
        wait = 0

    while True:
        head = take()
        kind, number = head >> 4 & 7, head & 15
        channel = _channel(number)
        if kind == 0:
            put(0x80 | channel, value(), 64)
        elif kind == 1:
            note = take()
            if note & 0x80:
                volumes[number] = value()
            put(0x90 | channel, note & 0x7F, volumes[number])
            notes += 1
        elif kind == 2:
            bend = take() * 64          # 128 is no bend; MIDI's usual range is the same one tone each way
            put(0xE0 | channel, bend & 0x7F, bend >> 7)
        elif kind == 3:
            code = value()
            if code in SYSTEM:
                put(0xB0 | channel, SYSTEM[code], 0)
            else:
                skipped += 1
        elif kind == 4:
            controller, setting = value(), value()
            if controller == 0:
                put(0xC0 | channel, setting)
            elif controller in CONTROLLERS:
                put(0xB0 | channel, CONTROLLERS[controller], setting)
            else:
                skipped += 1
        elif kind == 6:
            break
        elif kind == 7:
            take()
            skipped += 1
        # Kind 5 marks the end of a measure and plays nothing.
        if head & 0x80:
            pause = 0
            while True:
                byte = take()
                pause = pause << 7 | byte & 0x7F
                if byte < 128:
                    break
                if pause >= 1 << 21:
                    raise WadError("a pause in the music is not plausible")
            wait += pause
            total += pause
            if wait >= 1 << 28:
                raise WadError("a pause in the music is not plausible")
    put(0xFF, 0x2F, 0)
    return Song("MUS", b"MThd" + struct.pack(">IHHH", 6, 0, 1, DIVISION) + b"MTrk" + struct.pack(">I", len(track)) + track,
                total / TICKS_PER_SECOND, notes, skipped)


def decode_music(data):
    """MUS as MIDI, or a MIDI file that the WAD holds as it is."""
    if data[:4] == b"MThd":
        from . import piano_roll

        try:
            roll = piano_roll.parse(data)
        except (ValueError, IndexError, struct.error) as exc:
            raise WadError(f"damaged MIDI file: {exc}") from exc
        return Song("MID", bytes(data), roll.duration, len(roll.notes), 0)
    return convert_mus(data)
