"""Publish room thumbnails and verified inventory-art references for a catalogue."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image

from .asset_catalogue import inventory_candidates, validate_catalogue
from .asset_media import confined_path, digest_file, media_rows, publish_file
from .audio_media import json_payload


def export_previews(catalogue, graphics_path, output):
    validate_catalogue(catalogue)
    graphics = json.loads(graphics_path.read_bytes())
    sources = {(row["key"], row["role"]): row for row in media_rows(graphics, catalogue)}
    output.mkdir(parents=True, exist_ok=True)
    links = []
    inventory = inventory_candidates(catalogue)

    def publish(key, role, suffix, data):
        checksum = sha256(data).hexdigest()
        name = f"{checksum}.{suffix}"
        publish_file(output / name, BytesIO(data), checksum)
        links.append({"key": key, "role": role, "path": name, "sha256": checksum})

    def thumbnail(key, source_role, role):
        row = sources[key, source_role]
        source = confined_path(graphics_path.parent, row["path"])
        if digest_file(source) != row["sha256"]:
            raise ValueError(f"Graphics checksum differs for {key} / {source_role}")
        with Image.open(source, formats=["PNG"]) as image:
            preview = image.convert("RGBA")
            preview.thumbnail((192, 96), Image.Resampling.NEAREST)
            buffer = BytesIO()
            preview.save(buffer, format="PNG")
        publish(key, role, "png", buffer.getvalue())
        return {"role": source_role, "sha256": row["sha256"]}

    for asset in catalogue["assets"]:
        if (asset["key"], "room_layer") in sources:
            thumbnail(asset["key"], "room_layer", "room_thumbnail")
    for item in inventory:
        key = item["key"]
        roles = [tag.lower() for tag in item["decoded_states"] if (key, tag.lower()) in sources]
        if roles:
            art = thumbnail(key, roles[0], "inventory_thumbnail")
            publish(key, "inventory_art", "json", json_payload(dict(item, art=art)))

    manifest = {"schema": "scummbucket-media-input/1", "sources": catalogue["sources"], "media": links}
    payload = json_payload(manifest)
    name = "previews-" + sha256(payload).hexdigest() + ".json"
    publish_file(output / name, BytesIO(payload), sha256(payload).hexdigest())
    return {"manifest": name, "room_thumbnails": sum(row["role"] == "room_thumbnail" for row in links),
            "inventory_items": sum(row["role"] == "inventory_art" for row in links)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("catalogue", "graphics", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(export_previews(json.loads(args.catalogue.read_bytes()), args.graphics, args.output),
                         indent=2))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"Preview export failed: {exc}\n")


if __name__ == "__main__":
    main()
