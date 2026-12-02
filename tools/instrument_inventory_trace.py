"""Add metadata-only v5 inventory pickup and verb display traces."""

import argparse
from pathlib import Path


def insert(source, function, anchor, addition):
    start = source.index(function)
    end = source.index("\n}", start)
    body = source[start:end]
    if body.count(anchor) != 1:
        raise ValueError(f"Unsupported ScummVM layout in {function}")
    return source[:start] + body.replace(anchor, anchor + addition) + source[end:]


def pickup(source):
    function = "void ScummEngine_v5::o5_pickupObject()"
    source = insert(source, function, "\t\troom = _roomResource;", """
    const int priorOwner = getOwner(obj);""")
    return insert(source, function, "\tputOwner(obj, VAR(VAR_EGO));", """
    warning("SB-INVENTORY pickup object=%d room=%d prior_owner=%d owner=%d ego=%d",
            obj, room, priorOwner, getOwner(obj), VAR(VAR_EGO));""")


def verbs(source):
    namespace = "namespace Scumm {"
    if source.count(namespace) != 1:
        raise ValueError("Expected one Scumm namespace in verbs.cpp")
    source = source.replace(namespace, namespace + "\nint sbInventoryTextVerb = 0;")
    function = "void ScummEngine::drawVerb("
    assignment = "void ScummEngine::setVerbObject(uint room, uint object, uint verb) {"
    source = insert(source, assignment, assignment, """
    warning("SB-INVENTORY assign slot=%u object=%u room=%u", verb, object, room);""")
    source = insert(source, "void ScummEngine::drawVerbBitmap(", "\tvs->hasTwoBuffers = twobufs;", """
    warning("SB-INVENTORY image verb=%d slot=%d object=%u x=%d y=%d width=%d height=%d",
            vst->verbid, verb, unsigned(vst->imgindex), x, y, imgw * 8, imgh * 8);""")
    source = insert(source, function, "\t\ttmp = _charset->_center;", """
        sbInventoryTextVerb = vs->verbid;""")
    return insert(source, function, "\t\tdrawString(4, msg, ttsAction);", """
        sbInventoryTextVerb = 0;""")


def names(source):
    return insert(source, "int ScummEngine::convertNameMessage(", "\t\tif (ptr) {", """
            extern int sbInventoryTextVerb;
            if (sbInventoryTextVerb && !objIsActor(num) && whereIsObject(num) == WIO_INVENTORY)
                warning("SB-INVENTORY name verb=%d object=%d owner=%d",
                        sbInventoryTextVerb, num, getOwner(num));""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--part", choices=("pickup", "verbs", "names"), required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write({"pickup": pickup, "verbs": verbs, "names": names}[args.part](
            args.source.read_text(encoding="utf-8")))
