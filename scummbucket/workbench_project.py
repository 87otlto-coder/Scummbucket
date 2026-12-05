"""Versioned scene recipes and document-level edit history."""

from dataclasses import asdict, replace
from pathlib import Path
import json
from tempfile import NamedTemporaryFile

from .asset_library import AssetId
from .asset_media import digest_file
from .workbench_composition import Layer, Waypoint
from .workbench_loops import LoopRegion

SCHEMA = "scummbucket-project/1"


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
    data = {"sha256": digest_file(path)}
    if role is not None:
        data["role"] = role
    else:
        data["package"] = str(Path(path).resolve())
    if components is not None:
        data["components"] = sorted(components)
    return data


def project_document(editor):
    model = editor.model
    return {
        "schema": SCHEMA, "id": editor.document_id,
        "library": {"path": str(editor.catalogue_path), "sha256": editor.library_digest},
        "room": asdict(model.asset), "background": editor.background_ref,
        "duration": model.duration, "layers": [
            {"id": key, **asdict(layer)} for key, layer in model.layers.items()],
        "camera": sorted(model.camera_points.items()), "viewport_width": model.viewport_width,
        "palette_excerpt": model.palette_excerpt, "room_clip": model.room_clip,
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
    if data.get("schema") != SCHEMA:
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
        if (asset.game, asset.edition) != (room.game, room.edition):
            raise ValueError("Project references an asset from a different game or edition")
        points = []
        for point in row.pop("points"):
            position = point["position"]
            if (type(point["time"]) is not int or not isinstance(position, list) or len(position) != 2
                    or any(type(n) is not int for n in position) or not isinstance(point["role"], str)
                    or type(point.get("jump", False)) is not bool):
                raise ValueError("Invalid waypoint in project")
            points.append(Waypoint(point["time"], tuple(position), point["role"], point.get("jump", False)))
        if type(row["scale"]) is not int or not 1 <= row["scale"] <= 400:
            raise ValueError("Invalid layer scale in project")
        layers[key] = Layer(asset=asset, points=points, **row)
    duration = data["duration"]
    if type(duration) is not int or not 1 <= duration <= 600_000:
        raise ValueError("Invalid project duration")
    loop = LoopRegion(**data["loop"])
    loop.validate(duration)
    excerpt = data["palette_excerpt"]
    model = replace(base, duration=duration, layers=layers,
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
