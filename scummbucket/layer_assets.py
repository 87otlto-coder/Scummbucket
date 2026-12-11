"""Asset-library helpers for the Create panel: what an asset animates, and how to step a layer's
animation, size and flip. Pure functions; the editor only wires them to widgets."""

from .workbench_assets import DIRECTION, animation_labels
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
    states = [role for _, role in options if role != HIDDEN_ROLE]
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
    return pool[(pool.index(role) + step) % len(pool)]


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
