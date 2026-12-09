"""Opt-in palette-only room playback compiled from original archive records."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

from .asset_library import source_fingerprints
from .asset_media import digest_file, publish_file
from .scene_compile import compile_scene
from .scene_media import package_scene
from .workbench_import import checked_archive


_CODE_DIGEST = None


def compiler_digest():
    """Digest of this package's code. Compiled room packages are cached per recipe; a change in
    how recipes compile (walk-box placement, masks, elevation) must not reuse an older package."""
    global _CODE_DIGEST
    if _CODE_DIGEST is None:
        digest = sha256()
        for path in sorted(Path(__file__).parent.glob("*.py")):
            digest.update(path.name.encode() + b"\0" + path.read_bytes())
        _CODE_DIGEST = digest.hexdigest()[:16]
    return _CODE_DIGEST


class NoVisiblePaletteChange(ValueError):
    """The palette schedule leaves the visible background unchanged."""


def validate_preview(scene, static_path=None):
    initial = scene.frame_at(0)
    if static_path is not None:
        with Image.open(static_path) as image:
            static = image.convert("RGBA")
        if initial.size != static.size:
            raise ValueError("Compiled background dimensions differ from the validated static room image")
        blank = Image.new("RGBA", initial.size)
        difference = ImageChops.difference(Image.alpha_composite(blank, initial),
                                          Image.alpha_composite(blank, static))
        if difference.getbbox(alpha_only=False):
            raise ValueError("Compiled background pixels or alpha differ from the validated static room image")

    visible = initial.getchannel("A")
    used = [slot * 3 for slot, count in enumerate(scene.background.histogram(mask=visible)) if count]
    first = scene.palette_frames[0]
    if not any(frame[i:i + 3] != first[i:i + 3] for frame in scene.palette_frames[1:] for i in used):
        raise NoVisiblePaletteChange("No visible palette changes under the archive preview schedule")


def archive_room_package(library, asset, catalogue_path, source, cache, recipe,
                         *, validate, label):
    identity = asset.game, asset.edition
    original = checked_archive(Path(source))
    if source_fingerprints(original.sources) != source_fingerprints(library.archive_sources(*identity)):
        raise ValueError("Original game files do not match the selected catalogue")
    digest = library.catalogue_digest(*identity)
    cache.mkdir(parents=True, exist_ok=True)
    recipe_digest = sha256(json.dumps(recipe, sort_keys=True).encode()).hexdigest()
    code = compiler_digest()
    target = cache / f"{label}-{code}-{digest}-{recipe_digest}.zip"
    stale_names = [*cache.glob(f"{label}-*-{digest}-{recipe_digest}.zip"),
                   cache / f"{label}-{digest}-{recipe_digest}.zip"]  # named before the code digest
    for stale in stale_names:
        if stale != target:
            try:
                stale.unlink()  # the same recipe compiled by older code
            except OSError:
                pass

    def open_checked(path):
        room, scene = library.open_scene_package(*identity, path)
        if room != asset:
            raise ValueError("Room package does not match the selected room")
        validate(scene)
        return scene

    if target.is_file():
        return open_checked(target), target
    with TemporaryDirectory(prefix=f"{label}-", dir=cache) as folder:
        folder = Path(folder)
        manifest = compile_scene(source, recipe, folder / "scene")
        spec = json.loads(manifest.read_bytes())
        catalogue = json.loads(Path(catalogue_path).read_bytes())
        catalogue["sources"] = original.sources
        if spec["source"]["archive"] != original.sources or digest_file(Path(catalogue_path)) != digest:
            raise ValueError("Source or catalogue changed while compiling the room")
        payload = folder / "package"
        result = package_scene(manifest, catalogue, payload)
        package = payload / result["package"]
        scene = open_checked(package)
        with package.open("rb") as stream:
            publish_file(target, stream, result["sha256"])
    return scene, target


def palette_scene(library, asset, catalogue_path, source, cache):
    _, record = library.query(asset.game, asset.edition, key=asset.key)[0]
    room_id = record["metadata"]["id"]
    static_path = (library.media_path(asset, "room_layer")
                   if any(ref["role"] == "room_layer" for ref in record.get("media", [])) else None)
    timing = {"tick_ms": 90, "counter_delta": 1} if asset.game == "monkey" else {"tick_ms": 25, "counter_delta": 6}
    return archive_room_package(
        library, asset, catalogue_path, source, cache,
        {"room": room_id, "duration_ms": 4800, "palette_cycle": timing},
        validate=lambda scene: validate_preview(scene, static_path), label="palette-v2")
