"""Versioned scene recipes and document-level edit history."""

from dataclasses import asdict, replace
from pathlib import Path
import json
from tempfile import NamedTemporaryFile

from .asset_library import AssetId
from .asset_media import digest_file
from .layer_scale import validate_scale_keys
from .layer_groups import Group, validate as validate_groups
from .workbench_composition import Layer, Waypoint
from .workbench_loops import LoopRegion

SCHEMA = "scummbucket-project/1"
MULTI_SCHEMA = "scummbucket-project/2"


class History:
    def __init__(self):
        self.past = []
        self.future = []

    def record(self, state):
        self.past.append(state)
        if len(self.past) > 100:
            self.past.pop(0)
        self.future.clear()

    def undo(self, current):
        if self.past:
            self.future.append(current)
            return self.past.pop()
        return None

    def redo(self, current):
        if self.future:
            self.past.append(current)
            return self.future.pop()
        return None


def reference(path, role=None, components=None):
    path = Path(path).resolve()
    data = {"sha256": digest_file(path)}
    if role is not None:
        data["role"] = role
    else:
        data["package"] = str(path)
    if components is not None:
        data["components"] = sorted(components)
    return data


def resolve_project_package(project_path, background):
    """Find the exact saved ZIP at its original path or next to the project."""
    saved = Path(background["package"])
    sibling = Path(project_path).resolve().parent / saved.name
    candidates = dict.fromkeys((saved, sibling))
    changed = []
    for candidate in candidates:
        if not candidate.is_file():
            continue
        if digest_file(candidate) == background["sha256"]:
            return candidate.resolve()
        changed.append(str(candidate))
    instruction = f"Place the original {saved.name} beside the project and reopen it"
    if changed:
        raise ValueError(f"Project background ZIP has a changed fingerprint at {', '.join(changed)}. {instruction}.")
    raise FileNotFoundError(f"Project background ZIP is missing at {saved}. {instruction}.")


def project_document(editor):
    model = editor.model
    source_keys = {layer.source or editor.library_digest for layer in model.layers.values()}
    source_keys.update(row["library"]["sha256"] for states in model.base.track_provenance.values()
                       for row in states if "library" in row)
    return {
        "schema": MULTI_SCHEMA, "id": editor.document_id,
        "library": editor.sources[editor.library_digest].project_ref(),
        "sources": {key: editor.sources[key].project_ref() for key in sorted(source_keys)},
        "room": asdict(model.asset), "background": editor.background_ref,
        "duration": model.duration, "layers": [
            {"id": key, **asdict(layer), "source": layer.source or editor.library_digest}
            for key, layer in model.layers.items()],
        "camera": sorted(model.camera_points.items()), "viewport_width": model.viewport_width,
        "palette_excerpt": model.palette_excerpt, "room_clip": model.room_clip,
        "hidden_room_components": sorted(model.hidden_room_components),
        "groups": {key: asdict(group) for key, group in model.groups.items()},
        "audio": [asdict(track) for track in model.audio],
        "loop": asdict(editor.loop_region), "repeat": editor.loop_enabled.get(),
        "playhead": editor.position, "selected": editor.selected(),
        "view": asdict(editor.view),
    }


def write_project(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            output.write((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def read_project(path):
    data = json.loads(Path(path).read_bytes())
    if data.get("schema") not in {SCHEMA, MULTI_SCHEMA}:
        raise ValueError("Expected a ScummBucket editable project")
    from uuid import UUID
    UUID(data["id"])
    return data


def restore_recipe(data, base):
    room = AssetId(**data["room"])
    if room != base.asset:
        raise ValueError("Project room does not match its verified background")
    layers = {}
    for raw in data["layers"]:
        row = dict(raw)
        key = row.pop("id")
        if key in layers or not isinstance(key, str) or not key.startswith("layer-") or not key[6:].isdigit():
            raise ValueError("Invalid or duplicate project layer ID")
        asset = AssetId(**row.pop("asset"))
        if data["schema"] == SCHEMA:
            if row.get("source") is not None or (asset.game, asset.edition) != (room.game, room.edition):
                raise ValueError("Legacy project references a layer outside its room library")
            row["source"] = data.get("library", {}).get("sha256")
        else:
            key_source = row.get("source")
            reference = data["sources"].get(key_source)
            if (not reference or reference.get("sha256") != key_source
                    or (reference.get("game"), reference.get("edition")) != (asset.game, asset.edition)):
                raise ValueError(f"Invalid source reference for {asset.game}/{asset.edition}/{asset.key}")
        points = []
        for point in row.pop("points"):
            position = point["position"]
            if (type(point["time"]) is not int or not isinstance(position, list) or len(position) != 2
                    or any(type(n) is not int for n in position) or not isinstance(point["role"], str)
                    or type(point.get("jump", False)) is not bool
                    or point.get("facing") not in (None, 0, 90, 180, 270)):
                raise ValueError("Invalid waypoint in project")
            points.append(Waypoint(point["time"], tuple(position), point["role"], point.get("jump", False), point.get("facing_override", False),
                                   point.get("facing")))
        if type(row["scale"]) is not int or not 1 <= row["scale"] <= 400:
            raise ValueError("Invalid layer scale in project")
        if type(row.get("flip", False)) is not bool or not (row.get("group") is None or isinstance(row["group"], str)):
            raise ValueError("Invalid layer flip or group in project")
        keys = row.get("scale_keys", [])
        if not isinstance(keys, list):
            raise ValueError("Invalid scale keys in project")
        validate_scale_keys(keys)
        row["scale_keys"] = [[time, percent] for time, percent in keys]
        if row.get("text") is not None:
            from .text_layer import validate_settings
            validate_settings(row["text"])
        layers[key] = Layer(asset=asset, points=points, **row)
    groups = {}
    for group_id, raw in (data.get("groups") or {}).items():
        try:
            groups[group_id] = Group(**raw)
        except TypeError as exc:
            raise ValueError("Invalid group in project") from exc
    validate_groups(layers, groups)
    duration = data["duration"]
    if type(duration) is not int or not 1 <= duration <= 600_000:
        raise ValueError("Invalid project duration")
    loop = LoopRegion(**data["loop"])
    loop.validate(duration)
    excerpt = data["palette_excerpt"]
    hidden = data.get("hidden_room_components")
    if hidden is not None and (not isinstance(hidden, list) or
                               any(not isinstance(key, str) for key in hidden) or
                               set(hidden) - {key for key, _, _ in base.base.entities}):
        raise ValueError("Project contains an unknown room component")
    from .audio_mix import restore_tracks
    audio = restore_tracks(data.get("audio"))
    model = replace(base, duration=duration, layers=layers, groups=groups, audio=audio,
                    hidden_room_components=base.hidden_room_components if hidden is None else frozenset(hidden),
                    camera_points={time: tuple(xy) for time, xy in data["camera"]},
                    viewport_width=data["viewport_width"],
                    palette_excerpt=tuple(excerpt) if excerpt else None, room_clip=data["room_clip"])
    return model, loop


def restore_view(data):
    from math import isfinite
    from .workbench_canvas import CanvasView

    zoom, pan = data.get("zoom"), data.get("pan")
    if zoom is not None and (type(zoom) not in (int,float) or not 0.25 <= zoom <= 8):
        raise ValueError("Invalid project canvas zoom")
    if (not isinstance(pan,list) or len(pan) != 2 or
            any(type(n) not in (int,float) or not isfinite(n) or abs(n) > 1_000_000 for n in pan)):
        raise ValueError("Invalid project canvas pan")
    return CanvasView(zoom, tuple(pan))
