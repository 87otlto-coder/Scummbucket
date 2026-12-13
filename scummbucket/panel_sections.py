"""Which sections of Create's side panel are open (pure; tested).

Sections fold open or shut. With the accordion setting on (the default) opening one closes the
others, so the section in use is visible without scrolling. Picture scenes and audio-only scenes
remember their open sections separately. Everything is stored in the Workbench preferences under
``PREFERENCE_KEY``; missing or malformed values fall back to the defaults, and a preferences file
without the key is never rewritten just by reading it.
"""

PREFERENCE_KEY = "create_sections"
SECTIONS = ("layer", "camera", "audio")
TITLES = {"layer": "Layer properties", "camera": "Camera", "audio": "Audio tracks"}
KINDS = ("picture", "audio")
DEFAULT_OPEN = {"picture": ("layer",), "audio": ("audio",)}


def defaults():
    return {"accordion": True, "open": {kind: list(DEFAULT_OPEN[kind]) for kind in KINDS}}


def _clean_open(value, kind, accordion):
    if not isinstance(value, list):
        return list(DEFAULT_OPEN[kind])
    names = [name for name in SECTIONS if name in value]
    if accordion and len(names) > 1:
        names = names[:1]
    return names


def load(preferences_data):
    """The section state from preferences data (never modifies ``preferences_data``)."""
    state = defaults()
    raw = preferences_data.get(PREFERENCE_KEY) if isinstance(preferences_data, dict) else None
    if not isinstance(raw, dict):
        return state
    if type(raw.get("accordion")) is bool:
        state["accordion"] = raw["accordion"]
    opened = raw.get("open") if isinstance(raw.get("open"), dict) else {}
    for kind in KINDS:
        if kind in opened:
            state["open"][kind] = _clean_open(opened[kind], kind, state["accordion"])
    return state


def save(preferences_data, state):
    """New preferences data holding ``state`` (other keys untouched)."""
    clean = {"accordion": bool(state["accordion"]),
             "open": {kind: [name for name in SECTIONS if name in state["open"].get(kind, ())] for kind in KINDS}}
    return dict(preferences_data, **{PREFERENCE_KEY: clean})


def scene_kind(is_blank):
    return "audio" if is_blank else "picture"


def toggle(opened, section, accordion):
    """Open ``section`` (closing the others when ``accordion``) or close it if it is open."""
    if section not in SECTIONS:
        raise ValueError(f"Unknown section {section!r}")
    if section in opened:
        return [name for name in opened if name != section]
    return [section] if accordion else [name for name in SECTIONS if name in opened or name == section]


def ensure_open(opened, section, accordion):
    """Open ``section`` if it is shut (used when a command needs it, such as Add WAV…)."""
    return list(opened) if section in opened else toggle(opened, section, accordion)


def set_accordion(opened, accordion, keep=None):
    """Turning the accordion on keeps one open section: ``keep`` if open, else the first open."""
    if not accordion or len(opened) <= 1:
        return list(opened)
    return [keep if keep in opened else next(name for name in SECTIONS if name in opened)]


def update(state, kind, opened=None, accordion=None):
    """A copy of ``state`` with the open list of ``kind`` and/or the accordion flag replaced."""
    new = {"accordion": state["accordion"] if accordion is None else accordion,
           "open": {k: list(v) for k, v in state["open"].items()}}
    if opened is not None:
        new["open"][kind] = [name for name in SECTIONS if name in opened]
    if accordion:
        for other in KINDS:
            new["open"][other] = set_accordion(new["open"][other], True,
                                               keep=new["open"][kind][0] if other == kind and new["open"][kind] else None)
    return new


def header_text(section, is_open):
    return ("▾ " if is_open else "▸ ") + TITLES[section]
