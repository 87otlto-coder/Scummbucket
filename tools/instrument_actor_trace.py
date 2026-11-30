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
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--room", type=int, required=True)
    parser.add_argument("--actor", type=int, required=True)
    args = parser.parse_args()
    result = instrument(args.source.read_text(encoding="utf-8"), args.room, args.actor)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(result)


if __name__ == "__main__":
    main()
