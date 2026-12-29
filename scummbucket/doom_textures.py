"""Doom's wall textures: recipes that place patches (no Tk and no image library in here).

The recipe layout is from the published format. How overlapping and overhanging patches are drawn was read in Doom's released source
(``r_data.c``) and is described in our own words in docs/DOOM_WAD.md: ENGINE-SOURCE BACKED.
"""

from collections import namedtuple
import struct

from .doom_wad import MAX_SIDE, Picture, WadError

Recipe = namedtuple("Recipe", "name width height parts")       # parts: (x, y, patch number)
Texture = namedtuple("Texture", "picture patches uneven bare")


def _name(raw):
    return raw.split(b"\0", 1)[0].decode("latin-1").upper()


def decode_patch_names(data):
    if len(data) < 4 or 4 + 8 * (count := struct.unpack_from("<I", data)[0]) > len(data):
        raise WadError("the list of patch names is longer than its data")
    return [_name(data[at:at + 8]) for at in range(4, 4 + 8 * count, 8)]


def decode_recipes(data):
    if len(data) < 4 or 4 + 4 * (count := struct.unpack_from("<I", data)[0]) > len(data):
        raise WadError("the list of wall textures is longer than its data")
    recipes = []
    for start in struct.unpack_from(f"<{count}I", data, 4):
        if start + 22 > len(data):
            raise WadError(f"wall texture {len(recipes)} starts past the end of the data")
        raw, _, width, height, _, parts = struct.unpack_from("<8sIhhIh", data, start)
        if parts < 0 or start + 22 + 10 * parts > len(data):
            raise WadError(f"wall texture {_name(raw)} runs past the end of the data")
        recipes.append(Recipe(_name(raw), width, height,
                              [struct.unpack_from("<hhh", data, start + 22 + 10 * part) for part in range(parts)]))
    return recipes


def column_runs(picture):
    """Per column the opaque stretches of a picture: ``[(first row, pixels), ...]``."""
    columns = []
    for x in range(picture.width):
        pixels, alpha = picture.pixels[x::picture.width], picture.alpha[x::picture.width]
        runs, at = [], alpha.find(255)
        while at >= 0:
            end = alpha.find(0, at)
            end = len(alpha) if end < 0 else end
            runs.append((at, pixels[at:end]))
            at = alpha.find(255, end)
        columns.append(runs)
    return columns


def assemble(recipe, names, runs_of):
    """Draw ``recipe``. ``runs_of(patch name)`` gives ``column_runs`` of that patch.

    Later patches cover earlier ones. A stretch that starts above the texture is not cut at its top: the game draws it from the
    top row and drops as many pixels from its end. ``uneven`` says that a column has one patch that is moved down, where the game
    ignores the move; the texture is drawn here as the recipe says. ``bare`` counts columns no patch covers."""
    width, height = recipe.width, recipe.height
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
        raise WadError(f"texture size {width} × {height} is not plausible")
    if not recipe.parts:
        raise WadError("the texture has no patches")
    columns, alphas = [bytearray(height) for _ in range(width)], [bytearray(height) for _ in range(width)]
    covered, moved, used = [0] * width, [False] * width, []
    for x, y, number in recipe.parts:
        if not 0 <= number < len(names):
            raise WadError(f"patch number {number} is not in the list of patch names")
        used.append(names[number])
        runs = runs_of(names[number])
        for column in range(max(0, x), min(width, x + len(runs))):
            covered[column] += 1
            moved[column] = moved[column] or y > 0
            for row, pixels in runs[column - x]:
                place, count = y + row, len(pixels)
                if place < 0:
                    place, count = 0, count + place
                count = min(count, height - place)
                if count > 0:
                    columns[column][place:place + count] = pixels[:count]
                    alphas[column][place:place + count] = b"\xff" * count
    size = width * height
    pixels, alpha = bytearray(size), bytearray(size)
    for column in range(width):
        pixels[column::width], alpha[column::width] = columns[column], alphas[column]
    return Texture(Picture(width, height, 0, 0, bytes(pixels), bytes(alpha)), list(dict.fromkeys(used)),
                   any(count == 1 and shifted for count, shifted in zip(covered, moved)), covered.count(0))
