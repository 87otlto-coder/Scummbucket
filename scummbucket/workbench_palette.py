"""Opt-in palette-only room playback compiled from original archive records."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .asset_library import source_fingerprints
from .asset_media import digest_file, publish_file
from .scene_compile import compile_scene
from .scene_media import package_scene
from .workbench_import import checked_archive


def palette_scene(library, asset, catalogue_path, source, cache):
    identity = asset.game, asset.edition
    original = checked_archive(Path(source))
    if source_fingerprints(original.sources) != source_fingerprints(library.archive_sources(*identity)):
        raise ValueError("Original game files do not match the selected catalogue")
    _, record = library.query(*identity, key=asset.key)[0]
    room_id = record["metadata"]["id"]
    digest = library.catalogue_digest(*identity)
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / f"palette-v1-{digest}-{room_id}.zip"
    if target.is_file():
        room, scene = library.open_scene_package(*identity, target)
        if room != asset or len(set(scene.palette_frames)) < 2:
            raise ValueError("Cached palette preview does not match the selected room")
        return scene, target
    timing = {"tick_ms": 90, "counter_delta": 1} if asset.game == "monkey" else {"tick_ms": 25, "counter_delta": 6}
    with TemporaryDirectory(prefix="palette-", dir=cache) as folder:
        folder = Path(folder)
        manifest = folder / "scene"
        compile_scene(source, {"room": room_id, "duration_ms": 4800, "palette_cycle": timing}, manifest)
        spec = json.loads((manifest / "scene.json").read_bytes())
        catalogue = json.loads(Path(catalogue_path).read_bytes())
        catalogue["sources"] = original.sources
        if spec["source"]["archive"] != original.sources or digest_file(Path(catalogue_path)) != digest:
            raise ValueError("Source or catalogue changed while creating the palette preview")
        payload = folder / "package"
        result = package_scene(manifest / "scene.json", catalogue, payload)
        package = payload / result["package"]
        scene = library.open_scene_package(*identity, package)[1]
        if len(set(scene.palette_frames)) < 2:
            raise ValueError("The archive palette records do not change any colours under this preview schedule")
        with package.open("rb") as stream:
            publish_file(target, stream, result["sha256"])
    return scene, target
