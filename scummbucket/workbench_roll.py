"""Piano-roll drawing for the Explore preview canvas (Tk drawing only; notes come from ``piano_roll``)."""

import re

CHANNEL_COLOURS = ("#f0b36d", "#6dc3f0", "#9be07a", "#e07a9b", "#c39bf0", "#f0e06d", "#6df0c8", "#f08a6d",
                   "#8aa3f0", "#d4f06d", "#f06d9b", "#6df09b", "#b0b0b0", "#f0c8c8", "#a0d0d0", "#d0a0d0")
BLACK_KEYS = {1, 3, 6, 8, 10}
HARDWARE_TAGS = {"adlib": "ADL", "mt32": "ROL", "pcspk": "SPK"}
ROLES = (re.compile(r"music_midi_(?P<tag>[A-Z]{3})"), re.compile(r"music_(?:sf_[0-9a-f]{8}|opl)_(?P<tag>[A-Z]{3})"),
         re.compile(r"audio_(?P<hardware>adlib|mt32|pcspk)(?:_.*)?"))


def tag_for(role):
    """The MIDI rendition tag (ADL, ROL, SPK, ...) whose notes belong to a preview role, else ``None``."""
    for pattern in ROLES:
        match = pattern.fullmatch(role or "")
        if match:
            return match.groupdict().get("tag") or HARDWARE_TAGS[match["hardware"]]
    return None


def time_step(duration, width):
    for step in (0.5, 1, 2, 5, 10, 15, 30, 60, 120):
        if duration / step <= max(2, width / 70):
            return step
    return 300


def draw(canvas, roll, width, height, marks=None):
    """Draw the roll; returns the geometry ``move_playhead`` needs, or ``None`` if there is no room."""
    canvas.delete("roll")
    if width < 120 or height < 80:
        return None
    left, top, bottom, right = 44, 10, height - 20, width - 10
    duration = max(roll.duration, 0.5)
    low, high = roll.pitch_range()
    rows = high - low + 1
    scale = (right - left) / duration
    row = (bottom - top) / rows
    canvas.create_rectangle(left, top, right, bottom, fill="#16171d", outline="", tags="roll")
    for pitch in range(low, high + 1):
        y = bottom - (pitch - low + 1) * row
        if pitch % 12 in BLACK_KEYS:
            canvas.create_rectangle(left, y, right, y + row, fill="#1d1f27", outline="", tags="roll")
        if pitch % 12 == 0:
            canvas.create_line(left, y + row, right, y + row, fill="#2c2f3a", tags="roll")
            canvas.create_text(left - 5, y + row / 2, text=f"C{pitch // 12 - 1}", anchor="e", fill="#8b8f9e",
                               font=("Segoe UI", 8), tags="roll")
    step = time_step(duration, right - left)
    seconds = 0.0
    while seconds <= duration + 1e-9:
        x = left + seconds * scale
        canvas.create_line(x, top, x, bottom, fill="#2c2f3a", tags="roll")
        canvas.create_text(x, bottom + 3, text=f"{seconds:g} s", anchor="n", fill="#8b8f9e",
                           font=("Segoe UI", 8), tags="roll")
        seconds += step
    for note in roll.notes:
        x0 = left + note.start * scale
        x1 = max(x0 + 1.5, left + note.end * scale)
        y = bottom - (note.pitch - low + 1) * row
        canvas.create_rectangle(x0, y + 0.5, x1, y + max(2, row - 0.5), outline="",
                                fill=CHANNEL_COLOURS[note.channel % 16], tags="roll")
    for start, end in marks or ():
        for at, label in ((start, "loop start"), (end, "loop end")):
            x = left + at * scale
            canvas.create_line(x, top, x, bottom, fill="#ff6b6b", dash=(4, 3), tags="roll")
            canvas.create_text(x + 3, top + 2, text=label, anchor="nw", fill="#ff9a9a",
                               font=("Segoe UI", 8), tags="roll")
    canvas.create_line(left, top, left, bottom, fill="#ffffff", width=2, tags=("roll", "roll-head"))
    return {"left": left, "top": top, "bottom": bottom, "scale": scale}


def move_playhead(canvas, geometry, seconds):
    if geometry:
        x = geometry["left"] + max(0.0, seconds) * geometry["scale"]
        canvas.coords("roll-head", x, geometry["top"], x, geometry["bottom"])
