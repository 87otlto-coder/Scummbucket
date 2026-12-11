"""Compile evidence-backed room configurations through the shared scene compiler."""

from .workbench_palette import archive_room_package

ASSEMBLED_TRACKS = ("Structural scenery", "Decorative scenery", "Interactive scenery")
ACTOR_TRACK = "Script-placed actors"


DEFAULT_DURATION_MS = 4800
ACTOR_TICK_MS = 100


def object_states(placement, depth, duration_ms):
    """Compiled states of one component: a single still, or its script-backed timeline.

    Timeline entries are [at_ms, image tag or None]; None (object state 0) hides the object and keeps
    the previous image so the compiled state still names a decoded picture.
    """
    timeline = placement.get("timeline") or [[0, placement["image"]]]
    if timeline[0][0] != 0:
        timeline = [[0, placement["image"]], *timeline]
    states, image = [], placement["image"]
    for at_ms, tag in sorted(timeline, key=lambda frame: frame[0]):
        if at_ms >= duration_ms:
            break
        if states and states[-1]["at_ms"] == at_ms:
            states.pop()
        image = tag or image
        states.append({"at_ms": at_ms, "image": image, "position": placement["position"],
                       "depth": depth, "visible": tag is not None})
    return states


def actor_recipes(actors, depth, *, bases=True, duration_ms=DEFAULT_DURATION_MS):
    """Recipe actors for kit actors placed by room scripts. Positions are feet anchors.

    Stateful playback runs the costume's own commands as the engine does when an actor appears
    (ScummVM Actor::showActor): the init frame, then the stand frame, then one tick later the
    animation the script started. Animations the costume lacks at that facing are skipped.
    """
    out = []
    for actor in actors or ():
        frames = [actor.get("init", 1), actor["stand"]]
        if bases and actor["animation"] not in frames:
            frames.append(actor["animation"])
        elif not bases:
            frames = [actor["stand"]]
        states = [{"at_ms": index * ACTOR_TICK_MS, "animation": frame, "facing": actor["facing"],
                   "tick_ms": ACTOR_TICK_MS, "position": actor["position"], "depth": depth, "if_present": True,
                   "walk_box": not actor.get("ignore_boxes"),
                   **{key: actor[key] for key in ("z_plane", "elevation") if actor.get(key)}}
                  for index, frame in enumerate(frames)]
        if bases and actor.get("gestures"):
            # Researched gesture loops (MI1 Room 36 poodles), each only touching its own limbs.
            from .workbench_room_overrides import gesture_states
            last = states[-1]["at_ms"]
            for at_ms, animation in gesture_states(actor["gestures"], last + ACTOR_TICK_MS, duration_ms):
                if at_ms > states[-1]["at_ms"]:
                    states.append(dict(states[0], at_ms=at_ms, animation=animation))
        if bases and actor.get("routine"):
            # Researched exchange loops (MI1 Room 60 fencing), legs then sword arm each step.
            from .workbench_room_overrides import routine_states
            last = states[-1]["at_ms"]
            for at_ms, animation in routine_states(actor["routine"], last + ACTOR_TICK_MS, duration_ms,
                                                   actor.get("routine_step_ms", 900)):
                if at_ms > states[-1]["at_ms"] and at_ms < duration_ms:
                    states.append(dict(states[0], at_ms=at_ms, animation=animation))
        out.append({"id": actor["id"], "costume": actor["costume"], "stateful": True, "states": states})
    return out


def configuration_recipe(configuration, *, bases=True):
    objects = []
    duration = configuration.get("duration_ms", DEFAULT_DURATION_MS)
    for order, placement in enumerate(configuration["components"]):
        if placement["category"] not in ASSEMBLED_TRACKS:
            raise ValueError("Unsupported room component category")
        objects.append({
            "id": f"room-object-{placement['object']}",
            "object": placement["object"],
            "states": object_states(placement, order - len(configuration["components"]), duration),
        })
    if not objects or len({item["id"] for item in objects}) != len(objects):
        raise ValueError("A room configuration needs distinct visual components")
    recipe = {"room": configuration["physical_room"],
              "duration_ms": duration,
              "room_configuration": configuration, "objects": objects}
    if configuration.get("actors"):
        recipe["actors"] = actor_recipes(configuration["actors"], 1, bases=bases, duration_ms=duration)
    view = configuration.get("camera_view")
    if view:
        # Show only what the entry script's camera range lets the game show (MI1 Room 51).
        recipe["camera"], recipe["size"] = [view["x"], 0], [view["width"], view["height"]]
    if configuration.get("palette_cycle"):
        recipe["palette_cycle"] = configuration["palette_cycle"]
    return recipe


def room_configuration_scene(library, asset, catalogue, source, cache, configuration):
    """Compile a room configuration. Actors whose costume animation cannot be packaged fall back to
    their stand pose, then are left out. Returns (scene, package path, note or None)."""
    def compile_with(recipe):
        def validate(scene):
            if scene.source.get("room_configuration") != recipe["room_configuration"]:
                raise ValueError("Cached room configuration differs from its source evidence")

        return archive_room_package(library, asset, catalogue, source, cache, recipe, validate=validate,
                                    label="configuration-v2")

    if configuration.get("palette_cycle"):
        try:
            return compile_configuration(compile_with, configuration)
        except ValueError as exc:
            if "palette cycle" not in str(exc):
                raise
            # The room has no colour cycles: the kit asks for them on every MI1 room.
            configuration = {key: value for key, value in configuration.items() if key != "palette_cycle"}
    return compile_configuration(compile_with, configuration)


def compile_configuration(compile_with, configuration):
    if not configuration.get("actors"):
        return (*compile_with(configuration_recipe(configuration)), None)
    try:
        return (*compile_with(configuration_recipe(configuration)), None)
    except ValueError as first:
        try:
            return (*compile_with(configuration_recipe(configuration, bases=False)),
                    f"Actors shown in their stand pose ({first})")
        except ValueError as second:
            reduced = {key: value for key, value in configuration.items() if key != "actors"}
            return (*compile_with(configuration_recipe(reduced)), f"Actors left out ({second})")


def available_configurations(asset, record):
    from .workbench_room_evidence import CONFIGURATIONS

    checksum = record.get("metadata", {}).get("source_sha256")
    return {f"room_configuration_{row['id']}": row for row in CONFIGURATIONS
            if (row["game"], row["edition"], row["physical_room"], row["room_sha256"]) ==
               (asset.game, asset.edition, int(asset.key.split(":")[-1]), checksum)}
