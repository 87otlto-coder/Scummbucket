"""Walk boxes for placing actors in assembled rooms: which box an actor's feet are in, the
scale that box gives (archive scale slots) and the depth-mask plane it names.

ARCHIVE DECODED: v4 BX / SA blocks and v5 BOXD / SCAL blocks share one 20-byte box layout
(four corners, mask plane, flags, scale). ENGINE-SOURCE BACKED (ScummVM boxes.cpp):
getBoxScale's slot rule (scene_source.source_scale), checkXYInBoxBounds for the corner test,
and adjustXYToBeInBox, which moves an actor outside every box to the nearest box.
"""
from struct import unpack_from

from .scene_source import decode_boxes, decode_scales, source_scale

BOX_INVISIBLE = 0x80  # kBoxInvisible: a box the engine never puts actors in


def decode_v4_boxes(payload):
    """v4 BX: a one-byte count, then the boxes; the box matrix follows and is not needed."""
    if not payload:
        raise ValueError("Truncated v4 BX count")
    count = payload[0]
    if len(payload) < 1 + 20 * count:
        raise ValueError("Truncated v4 BX boxes")
    boxes = []
    for index in range(count):
        *xy, plane, flags, scale = unpack_from("<8hBBH", payload, 1 + 20 * index)
        boxes.append(dict(id=index, corners=[xy[j:j + 2] for j in range(0, 8, 2)],
                          plane=plane, flags=flags, scale_raw=scale))
    return boxes


def room_walk_boxes(v4, room_id, data=None, room_chunks=()):
    """(boxes, scale slots) for a room, from a V4Archive or from v5 room chunks."""
    if v4 is not None:
        key = v4.rooms[room_id][0]
        blob = v4.data[key]
        blocks = {chunk.tag: blob[chunk.offset + 6:chunk.end] for chunk in v4.room_children[room_id]}
        if "BX" not in blocks:
            return [], {}
        return decode_v4_boxes(blocks["BX"]), decode_scales(blocks.get("SA", b""))
    nodes = {chunk.tag: chunk for chunk in room_chunks}
    if "BOXD" not in nodes:
        return [], {}
    boxes = decode_boxes(data[nodes["BOXD"].offset + 8:nodes["BOXD"].end])
    scal = nodes.get("SCAL")
    return boxes, decode_scales(data[scal.offset + 8:scal.end]) if scal else {}


def _inside(corners, x, y):
    """Point in the convex quad ul, ur, lr, ll (inclusive), as checkXYInBoxBounds."""
    sign = 0
    for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1]):
        cross = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        if cross:
            if sign and (cross > 0) != (sign > 0):
                return False
            sign = cross
    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
    return min(xs) <= x <= max(xs) and min(ys) <= y <= max(ys)


def _closest(corners, x, y):
    """(squared distance, x, y) of the point on the quad's edges nearest (x, y) (getClosestPtOnBox)."""
    best = None
    for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1]):
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        t = 0 if not length else max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / length))
        px, py = ax + t * dx, ay + t * dy
        candidate = ((px - x) ** 2 + (py - y) ** 2, round(px), round(py))
        best = candidate if best is None or candidate[0] < best[0] else best
    return best


def _distance(corners, x, y):
    return _closest(corners, x, y)[0]


def adjust_into_box(boxes, x, y):
    """Where the engine puts an actor placed at (x, y): unchanged inside a box, otherwise the
    nearest point of the nearest box (ScummVM Actor::adjustActorPos / adjustXYToBeInBox)."""
    usable = [box for box in boxes if not box["flags"] & BOX_INVISIBLE]
    if not usable or any(_inside([tuple(c) for c in box["corners"]], x, y) for box in usable):
        return x, y
    _, px, py = min(_closest([tuple(c) for c in box["corners"]], x, y) for box in usable)
    return px, py


def box_at(boxes, x, y):
    """The box under (x, y), else the nearest one (adjustXYToBeInBox); None without boxes."""
    usable = [box for box in boxes if not box["flags"] & BOX_INVISIBLE]
    for box in usable:
        if _inside([tuple(c) for c in box["corners"]], x, y):
            return box
    if not usable:
        return None
    return min(usable, key=lambda box: _distance([tuple(c) for c in box["corners"]], x, y))


def actor_placement(boxes, slots, x, y):
    """(native scale 1..255, depth plane) for an actor whose feet are at (x, y)."""
    box = box_at(boxes, x, y)
    if box is None:
        return 255, 0
    try:
        scale = source_scale(box, slots, y)
    except (KeyError, ValueError):
        scale = 255
    return scale, box["plane"]
