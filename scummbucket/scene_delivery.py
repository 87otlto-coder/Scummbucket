"""Compile, render and package an authored scene in one private output directory."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .asset_media import digest_file
from .compiled_scene import load_scene
from .scene_compile import compile_scene
from .scene_gif import export_scene_gif
from .scene_media import package_scene


def deliver(archive, recipe_path, catalogue_path, output):
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    recipe_bytes = Path(recipe_path).read_bytes()
    recipe = json.loads(recipe_bytes)
    catalogue = json.loads(Path(catalogue_path).read_bytes())
    with TemporaryDirectory(prefix=".scene-delivery-", dir=output.parent) as temp:
        staged = Path(temp) / "delivery"
        staged.mkdir()
        (staged / "recipe.json").write_bytes(recipe_bytes)
        compile_scene(archive, recipe, staged / "compiled")
        path = staged / "compiled" / "scene.json"
        scene = load_scene(path)
        stills = scene.export_png(staged / "stills", 1)
        preview = export_scene_gif(scene, staged / "preview.gif", 12, loop=True)
        package = package_scene(path, catalogue, staged / "package")
        portable = load_scene(staged / "package" / package["package"])
        if portable.frame_at(0).tobytes() != scene.frame_at(0).tobytes():
            raise ValueError("Portable scene differs from compiled scene")
        packaged = json.loads((staged / "package" / package["media_manifest"]).read_bytes())
        for link in packaged["media"]:
            link["path"] = "package/" + link["path"]
        room = f"room:{recipe['room']}"
        for role, relative in (("scene_preview", "preview.gif"), ("scene_still", "stills/frame-000000.png")):
            checksum = digest_file(staged / relative)
            packaged["media"].append({"key": room, "role": f"{role}_{checksum[:16]}",
                                      "path": relative, "sha256": checksum})
        (staged / "media.json").write_text(json.dumps(packaged, indent=2) + "\n", encoding="utf-8")
        package["media_manifest"] = "media.json"
        preview["output"] = "preview.gif"
        report = {"size": scene.size, "stills": stills, "preview": preview, **package}
        (staged / "delivery.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        staged.rename(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "recipe", "catalogue", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(deliver(args.archive, args.recipe, args.catalogue, args.output), indent=2))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"Scene delivery failed: {exc}\n")


if __name__ == "__main__":
    main()
