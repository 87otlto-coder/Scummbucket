"""Generate a non-destructive ScummVM actor trace probe source file."""

import argparse
from pathlib import Path


def instrument(source, room, actor):
    if room < 1 or actor < 1:
        raise ValueError("Room and actor must be positive")

    def insert(function, anchor, kind):
        nonlocal source
        start = source.index(f"void Actor::{function}(")
        stop = source.index("\n}\n", start)
        body = source[start:stop]
        if body.count(anchor) != 1:
            raise ValueError(f"Unsupported ScummVM layout in {function}")
        after = body.index(anchor) + len(anchor)
        fields = ", ".join(f"unsigned(_cost.curpos[{i}])" for i in range(16))
        code = (
            f'\n\t\tif (_vm->_game.version == 5 && _room == {room} && _number == {actor})\n'
            f'\t\t\twarning("SB-COST {kind} %u %u %u %u %u %u {"%u " * 15}%u",\n'
            '\t\t\t        unsigned(_room), unsigned(_number), unsigned(_costume), '
            'unsigned(_frame), unsigned(_facing), unsigned(g_system->getMillis()),\n'
            f'\t\t\t        {fields});'
        )
        source = source[:start] + body[:after] + code + body[after:] + source[stop:]

    insert("startAnimActor", "\t\t_frame = f;", "start")
    insert("animateCostume", "\n\t\t}\n", "advance")
    insert("setDirection", "\t_needRedraw = true;", "direction")
    return source


def instrument_trigger(source, entry_room, room, actor, script, animation):
    """Replace the prepared iMUSE trigger with a bounded actor fixture trigger."""
    if min(entry_room, room, actor, script) < 1 or animation < 0:
        raise ValueError("Invalid trigger identifiers")
    start = source.index("    static uint32 probeStart = 0;")
    end = source.index("\n\tscummLoop_handleSound();", start)
    trigger = f"""    static bool actorProbeStarted = false;
    if (_game.id == GID_MONKEY2 && _currentRoom == {entry_room} && !actorProbeStarted) {{
        actorProbeStarted = true;
        _actors[VAR(VAR_EGO)]->_room = {room};
        _sound->stopAllSounds();
        startScene({room}, nullptr, 0);
        _fullRedraw = true;
        if (_actors[{actor}]->_room != {room} || _actors[{actor}]->_frame != {animation})
            runScript({script}, 0, 0, nullptr);
        warning("SB-COST fixture room=%u", unsigned(_currentRoom));
    }}
"""
    return source[:start] + trigger + source[end:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--room", type=int, required=True)
    parser.add_argument("--actor", type=int, required=True)
    parser.add_argument("--entry-room", type=int)
    parser.add_argument("--script", type=int)
    parser.add_argument("--animation", type=int)
    args = parser.parse_args()
    source = args.source.read_text(encoding="utf-8")
    if args.entry_room is None and args.script is None and args.animation is None:
        result = instrument(source, args.room, args.actor)
    else:
        if None in (args.entry_room, args.script, args.animation):
            parser.error("Trigger mode requires --entry-room, --script and --animation")
        result = instrument_trigger(source, args.entry_room, args.room, args.actor,
                                    args.script, args.animation)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(result)


if __name__ == "__main__":
    main()
