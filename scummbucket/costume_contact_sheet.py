"""Build a private costume contact sheet from installed portable catalogues."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

from PIL import Image, ImageDraw

from .asset_library import AssetId, AssetLibrary
from .asset_media import publish_file
from .compiled_scene import load_scene


def representative_costumes(library, limit):
    for game, edition in library.editions():
        rows = library.query(game, edition, kind="costume")
        rows.sort(key=lambda item: int(item[0].key.split(":")[1]))
        curated = [key for key, row in rows if row["semantics"]["classification"] != "unclassified"]
        others = [key for key, row in rows if row["semantics"]["classification"] == "unclassified"]
        yield from curated[:limit]
        count = min(len(others), max(0, limit - len(curated)))
        for index in range(count):
            yield others[index * len(others) // count]


def sample_costume(library, asset_id):
    roles = [role for role in library.capabilities(asset_id)["scene_roles"]
             if role.startswith("scene_costume_")]
    # Bounded sampling across the animation range; prefer painted pixels.
    roles = sorted(set(roles), key=lambda role: tuple(
        int(part) for part in role.removeprefix("scene_costume_").split("_")))
    if len(roles) > 12:
        roles = [roles[i * (len(roles) - 1) // 11] for i in range(12)]
    best = (None, None)
    best_score = 0
    for role in roles:
        scene = load_scene(library.media_path(asset_id, role))
        times = dict.fromkeys((0, min(100, scene.duration_ms - 1),
                               scene.duration_ms // 4, scene.duration_ms // 2,
                               scene.duration_ms * 3 // 4))
        for time in times:
            frame = scene.frame_at(time).convert("RGBA")
            alpha = frame.getchannel("A")
            bounds = alpha.getbbox()
            if bounds:
                score = sum(alpha.histogram()[1:])
                if score > best_score:
                    best = (frame.crop(bounds), role)
                    best_score = score
    return best


def export_sheet(library, asset_ids, output):
    asset_ids = list(dict.fromkeys(asset_ids))
    if not 1 <= len(asset_ids) <= 96:
        raise ValueError("Choose between 1 and 96 costumes")
    cell_width, cell_height = 192, 150
    columns = min(6, len(asset_ids))
    rows = (len(asset_ids) + columns - 1) // columns
    sheet = Image.new("RGB", (cell_width * columns, cell_height * rows), "#17191c")
    draw = ImageDraw.Draw(sheet)
    rendered = 0
    for index, asset_id in enumerate(asset_ids):
        x, y = (index % columns) * cell_width, (index // columns) * cell_height
        draw.rectangle((x + 4, y + 4, x + cell_width - 4, y + cell_height - 4), outline="#41464f")
        matched = library.query(asset_id.game, asset_id.edition, kind="costume", key=asset_id.key)
        if not matched:
            raise ValueError(f"No costume {asset_id}")
        semantics = matched[0][1]["semantics"]
        try:
            image, role = sample_costume(library, asset_id)
            status = role.removeprefix("scene_costume_").replace("_", " / ") if role else "No packaged preview"
        except (BadZipFile, KeyError, OSError, ValueError):
            image, status = None, "Preview failed validation"
        if image is not None:
            image.thumbnail((cell_width - 20, 96), Image.Resampling.NEAREST)
            sheet.paste(image, (x + (cell_width - image.width) // 2, y + 8 + (96 - image.height) // 2), image)
            rendered += 1
        label = semantics.get("display_name", semantics["classification"].replace("_", " "))
        if semantics["verification"] == "suggested":
            label += " (suggested)"
        draw.text((x + 8, y + 107), f"{asset_id.game} / {asset_id.key}  {status}", fill="#eef0f2")
        draw.text((x + 8, y + 122), f"{asset_id.edition} / {label}"[:35], fill="#bec7d2")
    png = BytesIO()
    sheet.save(png, "PNG")
    payload = png.getvalue()
    publish_file(output, BytesIO(payload), sha256(payload).hexdigest())
    return rendered, len(asset_ids)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", nargs=2, metavar=("PATH", "EDITION"), action="append", required=True)
    parser.add_argument("--overlay", type=Path)
    parser.add_argument("--asset", nargs=3, metavar=("GAME", "EDITION", "KEY"), action="append")
    parser.add_argument("--limit", type=int, default=12, help="Representative costumes per catalogue")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if not 1 <= args.limit <= 48:
            raise ValueError("--limit must be in 1..48")
        library = AssetLibrary(semantic_overlay=args.overlay)
        for path, edition in args.catalogue:
            library.register(path, edition=edition)
        ids = [AssetId(*row) for row in args.asset] if args.asset else representative_costumes(library, args.limit)
        rendered, selected = export_sheet(library, ids, args.output)
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"Contact sheet failed: {exc}\n")
    print(f"{rendered}/{selected} previews written to {args.output}")
    return 2 if rendered != selected else 0


if __name__ == "__main__":
    raise SystemExit(main())
