"""Add ordered viewport restore records to a prepared indexed capture build."""

import argparse
from pathlib import Path


def instrument(source):
    def insert(signature, anchor, code):
        nonlocal source
        first = source.index(signature)
        last = source.index("\n}", first)
        body = source[first:last]
        if body.count(anchor) != 1:
            raise ValueError(f"Unsupported ScummVM layout in {signature}")
        source = source[:first] + body.replace(anchor, code + anchor) + source[last:]

    insert("void Gdi::resetBackground(", "\t\tif (_vm->isLightOn()) {", """
        extern Common::String sbCrossRoomDraws;
        sbCrossRoomDraws += Common::String::format("restore %d %d %d %d %d %d\\n",
            vs->xstart, strip * 8, top, 8, bottom - top, _vm->isLightOn() ? -1 : 0);
""")
    insert("void ScummEngine::restoreBackground(", "\tif (vs->hasTwoBuffers && _currentRoom != 0 && isLightOn()) {", """
    if (vs->number == kMainVirtScreen) {
        extern Common::String sbCrossRoomDraws;
        sbCrossRoomDraws += Common::String::format("restore %d %d %d %d %d %d\\n",
            vs->xstart, rect.left, rect.top, width, height,
            vs->hasTwoBuffers && _currentRoom != 0 && isLightOn() ? -1 : int(backColor));
    }
""")
    return source


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(instrument(args.source.read_text(encoding="utf-8")))
