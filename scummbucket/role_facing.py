"""Which way an animation role faces, and the role of the same animation facing another way.

Two kinds of role know their direction:

* ``scene_costume_<animation>_<angle>``: the game files hold every direction as its own animation.
* ``bundle_<name>``: a bridge animation drawn once, facing one side. When the catalogue's ``metadata.bundle_facings`` states
  that side (``{"bundle_walk": {"facing": 90}}``), the opposite side is offered as ``bundle_walk@270``. That role has no file: the same
  frames are mirrored around the animation's own origin when they are shown, so timing, loop point, identity and position stay
  the same. ``bundle_walk`` itself always means the frames as drawn, so projects saved before facings existed are unchanged.

Angles follow ScummBucket: 0 away from the viewer, 90 right, 180 towards the viewer, 270 left. Pure Python.
"""

import re

BUNDLE_ROLE_PREFIX = "bundle_"
DIRECTION = re.compile(r"scene_costume_(\d+)_(\d+)(?:_initialized)?")
MIRRORED = re.compile(r"(bundle_.+)@(90|270)")
SIDES = (90, 270)


def drawn_role(role):
    """The packaged role behind ``role``: itself, unless it is a mirrored view."""
    match = MIRRORED.fullmatch(role)
    return match[1] if match else role


def is_mirrored(role):
    return MIRRORED.fullmatch(role) is not None


def _stated(record, role):
    facings = (record.get("metadata") or {}).get("bundle_facings")
    stated = facings.get(drawn_role(role)) if isinstance(facings, dict) else None
    return stated if isinstance(stated, dict) else {}


def drawn_facing(record, role):
    """The side a bridge animation was drawn facing, or None when the catalogue does not say."""
    facing = _stated(record, role).get("facing")
    return facing if type(facing) is int and facing in SIDES else None


def about_pixel(record, role):
    """True when the origin is a pixel that keeps its column in the mirrored view (``"origin": "pixel"``), not an edge."""
    return _stated(record, role).get("origin") == "pixel"


def mirrored_role(record, role):
    """The role that shows ``role`` facing the other side, or None."""
    facing = drawn_facing(record, role)
    return None if facing is None else f"{role}@{360 - facing}"


def facing_of(role, available):
    """The angle ``role`` faces, or None. ``available(role)`` says whether the same asset offers a role."""
    if match := DIRECTION.fullmatch(role):
        return int(match[2])
    if match := MIRRORED.fullmatch(role):
        return int(match[2])
    if role.startswith(BUNDLE_ROLE_PREFIX):
        return next((360 - side for side in SIDES if available(f"{role}@{side}")), None)
    return None


def role_at(role, facing, available):
    """The role of the same animation at ``facing``, or None when the asset has no such view."""
    current = facing_of(role, available)
    if current is None:
        return None
    if match := DIRECTION.fullmatch(role):
        wanted = f"scene_costume_{match[1]}_{facing}"
    else:
        base = drawn_role(role)
        wanted = base if facing_of(base, available) == facing else f"{base}@{facing}"
    return wanted if available(wanted) else None
