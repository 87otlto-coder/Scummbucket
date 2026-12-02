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


def instrument_text_plane(source):
    anchor = '            out.writeString("DATA\\n");'
    end = '            _system->unlockScreen();'
    if source.count(anchor) != 1 or source.count(end) != 1:
        raise ValueError("Expected a prepared indexed capture writer")
    source = source.replace(anchor, """            if (_textSurfaceMultiplier != 1 || _textSurface.w != 320 ||
                    _textSurface.h < 200 || _textSurface.format.bytesPerPixel != 1)
                error("Expected 320x200 indexed text plane");
            out.writeString(Common::String::format("text_plane 320 200 %u\\n",
                unsigned(CHARSET_MASK_TRANSPARENCY)));
""" + anchor)
    return source.replace(end, end + """
            for (int y = 0; y < 200; ++y)
                out.write(_textSurface.getBasePtr(0, y), 320);""")


def instrument_cursor_control(source):
    anchor = "\t\tdrawMouse();"
    if source.count(anchor) != 1:
        raise ValueError("Expected one SDL software cursor draw")
    return source.replace(anchor, """        static const bool hideCaptureCursor =
            Common::FSNode(Common::Path("no-cursor.enabled")).exists();
        if (!hideCaptureCursor)
            drawMouse();""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--text-plane", action="store_true", help="Patch the capture writer in scumm.cpp")
    modes.add_argument("--cursor-control", action="store_true", help="Patch the SDL cursor draw for A/B captures")
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as stream:
        patch = instrument
        if args.text_plane:
            patch = instrument_text_plane
        elif args.cursor_control:
            patch = instrument_cursor_control
        stream.write(patch(args.source.read_text(encoding="utf-8")))
