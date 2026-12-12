"""Layer size over time: a starting size plus optional scale keys (pure, no imports)."""

MIN_SCALE = 1
MAX_SCALE = 400


# A layer has a base scale (its size at the start) and optional scale keys [[time_ms, percent], ...].
# Between keys the size changes in a straight line, so a pirate can walk from 20% to 100%.

def scale_points(base, keys):
    """[(time, percent)] including the implicit start value (the layer's base scale) at time 0."""
    points = {0: base}
    points.update({time: percent for time, percent in keys})
    return sorted(points.items())


def scale_at(base, keys, time):
    """Scale in percent at ``time`` ms (straight lines between keys, held before the first and after the last)."""
    points = scale_points(base, keys)
    if time <= points[0][0]:
        return points[0][1]
    for (t0, s0), (t1, s1) in zip(points, points[1:]):
        if time <= t1:
            return round(s0 + (s1 - s0) * (time - t0) / (t1 - t0))
    return points[-1][1]


def set_scale(base, keys, time, percent):
    """New ``(base, keys)`` with ``percent`` set at ``time``: at 0 it is the base scale, later it is a key.

    Setting the same value as the existing line gives no new key unless ``time`` already has one."""
    if not MIN_SCALE <= percent <= MAX_SCALE:
        raise ValueError(f"Scale must be from {MIN_SCALE} to {MAX_SCALE} percent.")
    keyed = {t: s for t, s in keys}
    if time == 0:
        base = percent
        keyed.pop(0, None)
    else:
        keyed[time] = percent
    return base, [[t, s] for t, s in sorted(keyed.items())]


def validate_scale_keys(keys, duration=None):
    """Keys must be [[time_ms, percent], ...] with unique increasing times above 0 and valid percentages."""
    last = 0
    for item in keys:
        if (not isinstance(item, (list, tuple)) or len(item) != 2 or any(type(n) is not int for n in item)):
            raise ValueError("Invalid scale key")
        time, percent = item
        if time <= last or not MIN_SCALE <= percent <= MAX_SCALE or (duration is not None and time > duration):
            raise ValueError("Scale keys need increasing times inside the scene and sizes from 1 to 400 percent")
        last = time
