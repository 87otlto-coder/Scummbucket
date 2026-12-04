"""Export native room PNGs and a portable room catalogue for a supported archive."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image

from .asset_catalogue import SCHEMA
from .asset_media import publish_file
from .game_archive import open_archive
from .object_images import ImageDecodeError
from .palette_probe import PaletteProbeError


def export_rooms(source, output, rooms=None):
    archive = open_archive(source)
    if not archive.rooms:
        raise ValueError("No rooms located in the source archive")
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    assets, failures = [], []
    for room in sorted(archive.rooms if rooms is None else set(rooms)):
        try:
            bg = archive.background(room)
            size = bg["width"], bg["height"]
            image = Image.frombytes("P", size, bg["indexed_pixels"])
            image.putpalette(bg["initial_palette"])
            rgba = image.convert("RGBA")
            rgba.putalpha(Image.frombytes("L", size, bg["alpha"]))
            media = []
            for role, layer in [("room_layer", rgba), *(
                    (role, Image.frombytes("L", size, mask)) for role, mask in bg.get("masks", {}).items())]:
                buffer = BytesIO()
                layer.save(buffer, "PNG")
                payload = buffer.getvalue()
                digest = sha256(payload).hexdigest()
                name = f"room-{room:03}-{role}-{digest}.png"
                publish_file(output / name, BytesIO(payload), digest)
                media.append({"role": role, "path": name, "sha256": digest})
            assets.append({"key": f"room:{room}", "kind": "room", "references": [],
                           "metadata": {"id": room, "size": list(size),
                                        "pixel_indices_sha256": sha256(bg["indexed_pixels"]).hexdigest()},
                           "media": media})
        except (KeyError, ImageDecodeError, PaletteProbeError, ValueError, OSError) as exc:
            failures.append({"room": room, "reason": str(exc)})

    catalogue = {"schema": SCHEMA, "game": archive.game, "edition": archive.edition,
                 "sources": archive.sources, "assets": assets, "coverage": {"failures": failures}}
    payload = (json.dumps(catalogue, indent=2, sort_keys=True) + "\n").encode()
    publish_file(output / "catalogue.json", BytesIO(payload), sha256(payload).hexdigest())
    return {"exported": len(assets), "masks": sum(len(asset["media"]) - 1 for asset in assets),
            "failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--room", type=int, action="append")
    args = parser.parse_args()
    try:
        result = export_rooms(args.archive, args.output, args.room)
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"Room export failed: {exc}\n")
    print(json.dumps(result, indent=2))
    return 2 if result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
