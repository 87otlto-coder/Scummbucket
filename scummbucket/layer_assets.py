"""Asset-library helpers for the Create panel: what an asset animates, and how to step a layer's
animation, size and flip. Pure functions; the editor only wires them to widgets."""

import re

from .role_facing import drawn_role, facing_of, is_mirrored, role_at
from .workbench_assets import DIRECTION, animation_labels
from .layer_scale import scale_at, scale_points, set_scale, validate_scale_keys  # noqa: F401
from .workbench_composition import HIDDEN_ROLE

SHORT_NAMES = {"Initialization": "Init", "Walking": "Walk", "Standing / Idle": "Idle",
               "Talking / Talk start": "Talk", "Talk stop": "Talk end", "Interaction": "Use"}
SCALE_PRESETS = (10, 25, 33, 50, 75, 100, 125, 150, 200, 300, 400)
MIN_SCALE, MAX_SCALE = 1, 400


def costume_animations(options, labels, motion=None):
    """One row per animation of a costume: ``{number, name, facings, motion}``, in number order.

    ``motion`` maps a preview role to "loop", "play-once" or "still" when the import recorded it."""
    rows = {}
    for _, role in options:
        match = DIRECTION.fullmatch(role)
        if not match:
            continue
        number, facing = match.groups()
        row = rows.setdefault(number, {"number": number, "facings": [], "motion": set()})
        row["facings"].append(int(facing))
        if motion and role in motion:
            row["motion"].add(motion[role])
    result = []
    for number in sorted(rows, key=int):
        row = rows[number]
        label = labels.get(number, {})
        kind = label.get("type") or ""
        name = label.get("name") or SHORT_NAMES.get(kind, kind) or f"Animation {number}"
        moving = row["motion"] & {"loop", "play-once"}
        result.append({"number": number, "name": name, "facings": sorted(row["facings"]),
                       "motion": "loop" if "loop" in moving else "play-once" if moving else
                       "still" if row["motion"] else None})
    return result


def summary(record, annotation, options, motion=None):
    """``(badge, detail)`` for the asset library: a short badge for the list row, and a longer description."""
    kind = record["kind"]
    if kind == "costume":
        rows = costume_animations(options, animation_labels(record, annotation), motion)
        if not rows:
            return "", ""
        animated = [row for row in rows if row["motion"] != "still"]
        if not animated:
            return "▪ still", "Still poses only: " + ", ".join(f"{row['name']}" for row in rows)
        shown = [row["name"] for row in animated[:3]]
        more = len(animated) - len(shown)
        badge = "▶ " + " · ".join(shown) + (f" +{more}" if more > 0 else "")
        lines = [f"{len(animated)} of {len(rows)} animations move:"]
        for row in rows:
            how = {"loop": "loops", "play-once": "plays once", "still": "still pose"}.get(row["motion"], "motion unknown")
            lines.append(f"  {row['name']} (animation {row['number']}) · {how} · "
                         f"{len(row['facings'])} facing{'s' if len(row['facings']) != 1 else ''}")
        return badge, "\n".join(lines)
    states = [role for _, role in options if role != HIDDEN_ROLE and not is_mirrored(role)]
    if kind == "object" and len(states) > 1:
        return f"◫ {len(states)} states", f"{len(states)} object states (key them over time to animate)"
    return "", ""


def step_role(options, role, step, mode="animation"):
    """The role ``step`` places after ``role``: next/previous animation (same facing) or any role."""
    roles = [value for _, value in options]
    if role not in roles:
        return roles[0] if roles else role
    pool = roles
    match = DIRECTION.fullmatch(role)
    if match and mode == "animation":
        facing = match[2]
        same = [value for value in roles if (other := DIRECTION.fullmatch(value)) and other[2] == facing]
        pool = sorted(same, key=lambda value: int(DIRECTION.fullmatch(value)[1])) if len(same) > 1 else roles
    elif match and mode == "facing":
        number = match[1]
        same = [value for value in roles if (other := DIRECTION.fullmatch(value)) and other[1] == number]
        pool = sorted(same, key=lambda value: int(DIRECTION.fullmatch(value)[2])) if len(same) > 1 else roles
    elif (facing := facing_of(role, roles.__contains__)) is not None:
        if mode == "facing":
            return role_at(role, 360 - facing, roles.__contains__) or role
        # The next animation keeps the side. One without a stated side is stepped through as it is.
        pool = sorted((value for value in roles if value != HIDDEN_ROLE
                       and facing_of(value, roles.__contains__) in (facing, None)),
                      key=lambda value: roles.index(drawn_role(value)))
    return pool[(pool.index(role) + step) % len(pool)]


def follow_up(record, options, role):
    """The role the catalogue recommends after ``role`` (``metadata.bundle_next``), or None.

    It faces the way ``role`` ends: the same side, or the other side after an animation listed in ``metadata.bundle_turns``.

    It is a suggestion for authoring, for example the landing after a jump. Nothing plays it automatically."""
    metadata = record.get("metadata") or {}
    following, turns = metadata.get("bundle_next"), metadata.get("bundle_turns")
    target = following.get(drawn_role(role)) if isinstance(following, dict) else None
    available = {value for _, value in options}.__contains__
    if not isinstance(target, str) or not available(target):
        return None
    facing = facing_of(role, available)
    if facing is not None and isinstance(turns, list) and drawn_role(role) in turns:
        facing = (360 - facing) % 360
    return (role_at(target, facing, available) if facing is not None else None) or target


def _stated(record, field):
    value = (record.get("metadata") or {}).get(field)
    return value if isinstance(value, dict) else {}


def phases(record, options):
    """``[(name, options)]``: the animations of a bridge asset under the headings its catalogue gives (``metadata.bundle_groups``).

    Empty without headings, or with only one. Roles outside every heading come last, as "Other", or as "Hide" when only the hidden state is left."""
    rows = (record.get("metadata") or {}).get("bundle_groups")
    result, left = [], list(options)
    for row in rows if isinstance(rows, list) else ():
        if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not isinstance(row.get("roles"), list):
            continue
        own = [item for item in left if drawn_role(item[1]) in row["roles"]]
        if own:
            result.append((row["name"], own))
            left = [item for item in left if item not in own]
    if len(result) < 2:
        return []
    return result + ([("Hide" if all(role == HIDDEN_ROLE for _, role in left) else "Other", left)] if left else [])


def short_label(record, label, role):
    """The catalogue's short name of a bridge animation (``metadata.bundle_titles``), marked when it repeats; else ``label``."""
    title = _stated(record, "bundle_titles").get(drawn_role(role))
    if not isinstance(title, str) or not title:
        return label
    return f"{title}  ↻" if repeats(record, role) else title


def repeats(record, role):
    """True when the catalogue says that this bridge animation is a cycle, such as a walk (``metadata.bundle_loops``)."""
    loops = (record.get("metadata") or {}).get("bundle_loops")
    return isinstance(loops, list) and drawn_role(role) in loops


def action(record, options, role, kind):
    """The bridge animation the catalogue names for ``kind`` ("Walking", "Idle") in ``metadata.bundle_actions``, facing as ``role`` does."""
    target = _stated(record, "bundle_actions").get(kind)
    available = {value for _, value in options}.__contains__
    if not isinstance(target, str) or not available(target):
        return None
    facing = facing_of(role, available)
    return (role_at(target, facing, available) if facing is not None else None) or target


def follow_up_shift(record, role, scale=100, flipped=False):
    """How far ``role`` has moved its own origin when it has played once (``metadata.bundle_shift``), in scene pixels ``(x, y)``.

    Stated as drawn; the horizontal part turns round with a mirrored view or a flipped layer."""
    shifts = (record.get("metadata") or {}).get("bundle_shift")
    shift = shifts.get(drawn_role(role)) if isinstance(shifts, dict) else None
    if not isinstance(shift, list) or len(shift) != 2 or any(type(value) is not int for value in shift):
        return 0, 0
    x, y = (round(value * scale / 100) for value in shift)
    return (-x if is_mirrored(role) != bool(flipped) else x), y


def kept_facing(points, time, options):
    """The side a layer has at ``time``: that of its animation, or the last one it had when nothing with a side is shown (hidden)."""
    available = {value for _, value in options}.__contains__
    for point in sorted(points, key=lambda point: point.time, reverse=True):
        if point.time <= time:
            facing = facing_of(point.role, available)
            if facing is None:
                facing = point.facing
            if facing is not None:
                return facing
    return None


def step_scale(current, direction):
    """The next preset size above (``direction`` > 0) or below, clamped to the allowed range."""
    if direction > 0:
        return next((p for p in SCALE_PRESETS if p > current), MAX_SCALE)
    return next((p for p in reversed(SCALE_PRESETS) if p < current), MIN_SCALE)


def wheel_scale(current, up):
    """A smooth 10% size change that always moves at least one point."""
    target = round(current * (1.1 if up else 1 / 1.1))
    if target == current:
        target += 1 if up else -1
    return max(MIN_SCALE, min(MAX_SCALE, target))


FACING_NAMES = {0: "away from you", 90: "right", 180: "toward you", 270: "left"}
PLAIN_NAMES = {"Initialization": "Reset pose", "Walking": "Walk", "Standing / Idle": "Stand",
               "Talking / Talk start": "Talk", "Talk stop": "Stop talking", "Interaction": "Use"}
BEHAVIOUR = {"loop": "repeats", "play-once": "plays once, then holds", "still": "still pose"}
# What the game does after the animation, so a waypoint is not left talking forever by accident.
FOLLOW_UP = {"Talking / Talk start": "keeps talking until a later waypoint switches to Stand or Stop talking"}


def plain_options(record, annotation, options, motion=None):
    """Create-panel wording for a costume's animation choices: ``[(label, role)]`` with the same roles.

    Each label says what the animation is, which way it faces, and how it behaves, for example
    ``Talk · facing toward you · repeats · keeps talking until a later waypoint switches to Stand``.
    Guessed names carry a trailing ``(guess)``; animations with no known name stay ``Animation N``."""
    labels = animation_labels(record, annotation)
    motion = motion or {}
    result = []
    for label, role in options:
        match = DIRECTION.fullmatch(role)
        if not match:
            result.append((label, role))
            continue
        number, facing = match.groups()
        info = labels.get(number, {})
        kind = info.get("type") or ""
        name = info.get("name") or PLAIN_NAMES.get(kind) or f"Animation {number}"
        if info.get("name") and kind in PLAIN_NAMES and info["name"] != PLAIN_NAMES[kind]:
            name = f"{info['name']} ({PLAIN_NAMES[kind].lower()})"
        guess = bool(kind) and info.get("status") not in ("verified", "user-confirmed", None)
        numbered = name if name == f"Animation {number}" else f"{name} #{number}"
        parts = [numbered + (" (guess)" if guess else ""),
                 f"facing {FACING_NAMES.get(int(facing), facing + '°')}"]
        if role.endswith("_initialized"):
            parts.append("from its start pose")
        if role in motion:
            parts.append(BEHAVIOUR.get(motion[role], motion[role]))
        if kind in FOLLOW_UP and motion.get(role) != "still":
            parts.append(FOLLOW_UP[kind])
        result.append((" · ".join(parts), role))
    return result


_FACING_PART = re.compile(r" · facing [^·]+?(?= · |$)")


def facings(options, role):
    """The angles at which the animation of ``role`` can be shown, in ScummBucket order."""
    roles = {value for _, value in options}
    return [angle for angle in (0, 90, 180, 270) if role_at(role, angle, roles.__contains__)]


def animation_choices(options):
    """Group ``[(label, role)]`` into one choice per animation: ``[(label, {facing or None: role})]``.

    The facing has its own control, so the choice list drops it from the label. Roles that are not a
    costume view (object states, hidden) stay as single choices."""
    groups = {}
    available = {role for _, role in options}.__contains__
    for label, role in options:
        match = DIRECTION.fullmatch(role)
        facing = None if match else facing_of(role, available)
        if facing is not None:
            groups.setdefault((drawn_role(role),), (_FACING_PART.sub("", label), {}))[1][facing] = role
            continue
        if not match:
            groups[(role,)] = (label, {None: role})
            continue
        plain = _FACING_PART.sub("", label)
        # One choice per animation (and per start-pose variant), never per label text: several
        # animations of one costume can share a name.
        key = (match[1], role.endswith("_initialized"))
        groups.setdefault(key, (plain, {}))[1][int(match[2])] = role
    return list(groups.values())


def role_for_choice(roles, facing=None):
    """The role of one animation choice at ``facing`` (degrees), or its first facing if it lacks that one."""
    if facing in roles:
        return roles[facing]
    return roles[sorted(roles, key=lambda angle: -1 if angle is None else angle)[0]]
