"""Compile evidence-backed room configurations through the shared scene compiler."""

from .workbench_palette import archive_room_package

ASSEMBLED_TRACKS = ("Structural scenery", "Decorative scenery", "Interactive scenery")


def configuration_recipe(configuration):
    objects = []
    for order, placement in enumerate(configuration["components"]):
        if placement["category"] not in ASSEMBLED_TRACKS:
            raise ValueError("Unsupported room component category")
        objects.append({
            "id": f"room-object-{placement['object']}",
            "object": placement["object"],
            "states": [{"at_ms": 0, "image": placement["image"], "position": placement["position"],
                        "depth": order - len(configuration["components"]), "visible": True}],
        })
    if not objects or len({item["id"] for item in objects}) != len(objects):
        raise ValueError("A room configuration needs distinct visual components")
    recipe = {"room": configuration["physical_room"], "duration_ms": 4800,
              "room_configuration": configuration, "objects": objects}
    if configuration.get("palette_cycle"):
        recipe["palette_cycle"] = configuration["palette_cycle"]
    return recipe


def room_configuration_scene(library, asset, catalogue, source, cache, configuration):
    def validate(scene):
        if scene.source.get("room_configuration") != configuration:
            raise ValueError("Cached room configuration differs from its source evidence")

    return archive_room_package(library, asset, catalogue, source, cache,
                                configuration_recipe(configuration), validate=validate,
                                label="configuration-v1")


def available_configurations(asset, record):
    from .workbench_room_evidence import CONFIGURATIONS

    checksum = record.get("metadata", {}).get("source_sha256")
    return {f"room_configuration_{row['id']}": row for row in CONFIGURATIONS
            if (row["game"], row["edition"], row["physical_room"], row["room_sha256"]) ==
               (asset.game, asset.edition, int(asset.key.split(":")[-1]), checksum)}
