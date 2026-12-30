"""Local Workbench preferences and portable preview selection."""

from collections import Counter, defaultdict
import json
import sys
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from PIL import Image

from .asset_semantics import group_of
from .compiled_scene import load_scene
from .doom_wad import TITLES as DOOM_TITLES
from .role_facing import (  # DIRECTION is also imported from here by the other Workbench modules
    BUNDLE_ROLE_PREFIX, DIRECTION, about_pixel, drawn_facing, drawn_role, is_mirrored, mirrored_role,
)
from .workbench_costume_state import recovery_options

GAMES = {"monkey": "The Secret of Monkey Island", "monkey2": "Monkey Island 2", "super-mario-bros": "Super Mario Bros.",
         "super-mario-bros-3": "Super Mario Bros. 3", "tetris-tengen": "Tetris (Tengen)",
         "mortal-kombat": "Mortal Kombat", "mortal-kombat-ii": "Mortal Kombat II", "mortal-kombat-3": "Mortal Kombat 3",
         **DOOM_TITLES}
EDITIONS = {"dos-vga": "DOS VGA", "dos-vga-floppy": "DOS VGA floppy"}
CATEGORIES = {
    "Unclassified": "unclassified", "Rooms": "room", "Objects": "object", "Fonts": "font", "Audio": "sound",
    "Music": "music", "Synthesized audio candidates": "synthesized_audio", "Sound effects": "sound_effect", "Sampled audio": "sampled_audio",
    "Props": "prop", "Character components": "character_component",
    "Props or components": "prop_or_component", "Interactive scenery": "interactive_scenery",
    "Room variant components": "room_variant_component",
    "Characters": "character", "Creatures": "creature", "Animated props": "animated_prop",
    "Environmental effects": "environmental_effect", "Special-purpose sprites": "special_purpose_sprite",
    "Wall and floor textures": "surface_texture", "Interface pictures": "interface_picture",
}


UNKNOWN_KINDS = {
    "Unknown costume roles": "costume",
    "Unknown object roles": "object",
    "Unknown audio roles": "sound",
}


def classification_status(record, annotation):
    semantic = record["semantics"]
    classification = annotation.get("classification") or semantic["classification"]
    group = group_of(semantic)
    has_identity = bool(annotation.get("name") or annotation.get("group")
                        or semantic.get("display_name") or group.get("name"))
    return classification, has_identity


def native_audio_tags(record):
    return {row["tag"] for row in record["metadata"].get("renditions", ())}


def asset_name(asset_id, record, annotation):
    fallback = f"Audio cue {record['metadata']['id']}" if record["kind"] == "sound" else asset_id.key
    return annotation.get("name") or record["semantics"].get("display_name") or fallback


def list_key(asset_id, record):
    """Order of an asset in lists: the producer's own (``metadata.list_order``) when the catalogue states one, then the key."""
    order = (record.get("metadata") or {}).get("list_order")
    return order if type(order) is int else sys.maxsize, natural_key(asset_id.key)


def identity_key(asset_id):
    return json.dumps([asset_id.game, asset_id.edition, asset_id.key], separators=(",", ":"))


class Preferences:
    def __init__(self, path):
        self.path = Path(path).resolve()
        if any((parent / ".git").exists() for parent in self.path.parents):
            raise ValueError("Keep Workbench settings outside Git worktrees")
        self.data = (json.loads(self.path.read_bytes()) if self.path.exists()
                     else {"version": 1, "libraries": {}, "annotations": {}})
        if self.data.get("version") != 1:
            raise ValueError("Unsupported Workbench settings version")

    def save(self, settings):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(json.dumps(settings, indent=2, ensure_ascii=False).encode("utf-8"))
                stream.close()
                temporary.replace(self.path)
            finally:
                temporary.unlink(missing_ok=True)
        self.data = settings

    def annotation(self, asset_id):
        return self.data["annotations"].get(identity_key(asset_id), {})

    def annotate(self, asset_id, annotation):
        annotations = dict(self.data["annotations"])
        annotations[identity_key(asset_id)] = annotation
        self.save(dict(self.data, annotations=annotations))


def natural_key(text):
    return tuple((0, int(part)) if part.isdecimal() else (1, part.casefold())
                 for part in re.split(r"(\d+)", str(text)))


ACTOR_DEFAULT_COSTUMES = {
    "845ee38d9d396673dcbd5dc95343ced8046d3e7d12e63c85a99c6586eca9dd69",
    "28c6e284a2ff58a336c17a03643c5d07a05bcaf89f59c2d15228cb41ef3f3296",
}


def animation_labels(record, annotation=None):
    # ScummVM Actor::initActor defaults are evidence for suggestions only.
    labels = {}
    digest = record.get("metadata", {}).get("sha256")
    semantics = record.get("semantics", {})
    role = (annotation or {}).get("classification") or semantics.get("classification")
    tags = " ".join(semantics.get("tags", ()))
    if (digest in ACTOR_DEFAULT_COSTUMES
            or (role == "character" and "compound" not in tags and "component" not in tags)
            or (record.get("kind") == "costume" and has_engine_actor_frames(record))):
        labels = {number: {"type": kind, "name": "", "status": "suggested" if digest in ACTOR_DEFAULT_COSTUMES else "engine-default candidate"}
                  for number, kind in (("1", "Initialization"), ("2", "Walking"), ("3", "Standing / Idle"),
                                       ("4", "Talking / Talk start"), ("5", "Talk stop"))}
    if digest == "168a044f89ad02ff00f5d536d0648a6326b493efaebd2b03771c2565f2bc2683":
        labels["6"] = {"type": "Interaction", "name": "Piano", "status": "verified", "facing": "0"}
    return {**labels, **(annotation or {}).get("animations", {})}


# Walk to the side, then talk facing the viewer, then stand: the engine's usual moving frames first.
PREFERRED_COSTUME_VIEWS = (("2", "90"), ("2", "270"), ("4", "180"), ("4", "90"), ("3", "180"))


MOTION_LABELS = {"loop": "loops", "play-once": "plays once", "still": "still pose"}


def default_option(options, motion=None):
    """Index of the option the Workbench opens first for a record.

    `motion` maps preview roles to "loop", "play-once" or "still" when the import recorded it.
    """
    roles = [role for _, role, _ in options]
    motion = motion or {}
    for index, role in enumerate(roles):
        if DIRECTION.fullmatch(role) and role.endswith("_initialized"):
            return index
    preferred = ["scene_costume_{}_{}".format(*view) for view in PREFERRED_COSTUME_VIEWS]
    for role in preferred:
        if role in roles and motion.get(role, "loop") != "still":
            return roles.index(role)
    for wanted in ("loop", "play-once"):
        for index, role in enumerate(roles):
            if motion.get(role) == wanted:
                return index
    for role in preferred:
        if role in roles:
            return roles.index(role)
    return 0


def load_costume_motion(catalogue_path):
    """Per-costume motion recorded by the game import, or {} for older or portable libraries."""
    path = Path(catalogue_path).with_name("costume-motion.json")
    try:
        document = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return {}
    if document.get("schema") != "scummbucket-costume-motion/1":
        return {}
    return document.get("costumes", {})


def has_engine_actor_frames(record):
    """True when the costume packages the engine's walk and talk frames (2 and 4)."""
    animations = {match.group(1) for ref in record.get("media", ())
                  if (match := DIRECTION.fullmatch(ref["role"]))}
    return {"2", "4"} <= animations


def media_options(record, annotation=None, motion=None):
    recovered = recovery_options(record)
    options = [(f"Animation {recipe.animation} · Facing {recipe.facing}° · evidence-based initialization", role, ".zip")
               for role, recipe in recovered.items()]
    labels = animation_labels(record, annotation)
    for ref in record.get("media", []):
        role = ref["role"]
        suffix = Path(ref["path"]).suffix.lower()
        match = DIRECTION.fullmatch(role)
        if match and suffix == ".zip":
            animation, facing = match.groups()
            label = f"Animation {animation} · Facing {facing}°"
            if f"{role}_initialized" in recovered:
                label += " · traced initialization also available"
            classified = labels.get(animation)
            if classified and classified.get("facing", facing) == facing:
                label += f" · {classified['name'] or classified['type']} ({classified.get('status', 'user-confirmed')})"
            if motion and role in motion:
                label += f" · {MOTION_LABELS.get(motion[role], motion[role])}"
        elif suffix == ".zip" and role.startswith(BUNDLE_ROLE_PREFIX):
            metadata = record.get("metadata") or {}
            names = metadata.get("bundle_labels") or {}
            origin = "Animation" if metadata.get("bundle_origin_note") else "Bridge animation"
            label = f"{origin} · {names.get(role) or role.removeprefix(BUNDLE_ROLE_PREFIX)}"
            other = mirrored_role(record, role)
            if other:
                # One stored animation, two views: the second one is mirrored when shown.
                side = {90: "right", 270: "left"}
                facing = drawn_facing(record, role)
                options.append((f"{label} · facing {side[360 - facing]} (mirrored)", other, suffix))
                label += f" · facing {side[facing]}"
        elif record["kind"] == "room" and suffix == ".zip" and role.startswith("scene_"):
            label = "Compiled room animation · " + role.removeprefix("scene_")
        elif suffix == ".png" and not role.endswith("thumbnail"):
            from .workbench_tree import state_label

            stored = next((state.get("label") for state in (record.get("metadata") or {}).get("states", ())
                           if state.get("tag") == role), None)
            label = (stored or {"room_layer": "Native room background", "atlas": "Glyph atlas"}.get(role)
                     or state_label(role) or role)
        elif suffix == ".wav":
            from .mi2_audio_render import HARDWARE_NAMES

            if role == "audio_dmx":
                options.append(("Digital sound effect", role, suffix))
                continue
            hardware, _, capture = role.removeprefix("audio_").partition("_")
            name = HARDWARE_NAMES.get(hardware)
            # The capture token only tells two renders of one hardware apart.
            same = sum(other["role"].startswith(f"audio_{hardware}_") or other["role"] == f"audio_{hardware}"
                       for other in record.get("media", ())
                       if Path(other["path"]).suffix.lower() == ".wav")
            label = " · ".join(filter(None, (name[0], capture if same > 1 else ""))) if name else role
        else:
            continue
        options.append((label, role, suffix))
    order = (record.get("metadata") or {}).get("bundle_order")
    place = {role: index for index, role in enumerate(order)} if isinstance(order, list) else {}
    return sorted(options, key=lambda item: (
        item[1] not in {"room_layer", "atlas"}, item[2] not in {".zip", ".wav"},
        "depth mask" in item[0], is_mirrored(item[1]),
        place.get(drawn_role(item[1]), len(place)), natural_key(item[0])))


HIDDEN_TAG = "hidden by default"


def matches(record, annotation, category, search, exported=False, *, show_hidden=True):
    """Whether an asset passes the Explore filters.

    Assets tagged ``hidden by default`` (unused sounds, empty slots) are left out unless ``show_hidden``
    is set or the asset is a favourite."""
    semantic = record["semantics"]
    if not show_hidden and HIDDEN_TAG in semantic["tags"] and not annotation.get("favourite"):
        return False
    group = group_of(semantic)
    classification, has_identity = classification_status(record, annotation)
    media = record.get("media", [])
    tags = set(semantic["tags"]) | {tag.casefold() for tag in annotation.get("tags", [])}
    from .workbench_descriptions import NOT_CLASSIFIED_KINDS

    # Rooms, fonts and scripts have no role classification, so they never count as "unclassified".
    categories = {record["kind"]} | ({classification} if record["kind"] not in NOT_CLASSIFIED_KINDS else set())
    if "missing resource" in semantic["tags"]:
        categories.discard("unclassified")  # an absent resource has nothing to classify
    if record["kind"] == "sound":
        categories.update(tag.replace(" ", "_") for tag in tags & {"music", "sound effect"})
        if native_audio_tags(record) & {"ADL ", "ROL ", "SPK "}:
            categories.add("synthesized_audio")
        if "SBL " in native_audio_tags(record):
            categories.add("sampled_audio")
    if any(ref["role"] == "inventory_art" for ref in media):
        categories.add("Inventory")
    if category == "Favourites" and not annotation.get("favourite"):
        return False
    if category.startswith("Collection · ") and category.removeprefix("Collection · ") not in annotation.get("collections", []):
        return False
    if category not in {"All assets", "Favourites"} and not category.startswith("Collection · "):
        if category in UNKNOWN_KINDS:
            if record["kind"] != UNKNOWN_KINDS[category] or classification != "unclassified":
                return False
        elif category == "Classified, identity unknown":
            if classification == "unclassified" or has_identity:
                return False
        elif CATEGORIES.get(category, category) not in categories:
            return False
    if exported and not media:
        return False
    if not search.strip():
        return True
    haystack = " ".join([
        record["key"], str(record["metadata"].get("id", "")), record["kind"],
        str(record["metadata"].get("status", "")),
        classification, semantic["verification"], "user-authored" if annotation else "",
        semantic.get("display_name", ""), semantic.get("description", ""), group.get("name", ""),
        annotation.get("name", ""), annotation.get("description", ""), annotation.get("group", ""),
        *semantic["tags"], *annotation.get("tags", []),
    ])
    if record["kind"] == "sound":
        from .mi2_audio_render import HARDWARE_NAMES

        tags = native_audio_tags(record)
        haystack += " " + " ".join(name for name, tag in HARDWARE_NAMES.values() if tag in tags)
    if record["kind"] == "sound":
        haystack += " audio cue"
    # Media labels carry direction, hardware and the available preview roles.
    haystack += " " + " ".join(f"{label} {role}" for label, role, _ in media_options(record))
    return all(term in haystack.casefold() for term in search.casefold().split())


def open_preview(library, asset_id, role):
    path = library.media_path(asset_id, drawn_role(role))
    if path.suffix.lower() == ".zip":
        scene = load_scene(path)
        if is_mirrored(role):
            from .mirror import mirrored_scene
            record = library.query(asset_id.game, asset_id.edition, key=asset_id.key)[0][1]
            return "scene", mirrored_scene(scene, about_pixel(record, role))
        if DIRECTION.fullmatch(role):
            from .workbench_playback import costume_playback
            return "costume", costume_playback(scene)
        return "scene", scene
    if path.suffix.lower() == ".wav":
        inventory = library.capabilities(asset_id)["native_renditions"]
        rendition = next((r for r in inventory if role in r["wav_roles"]), None)
        return "audio", (path, rendition)
    with Image.open(path, formats=["PNG"]) as image:
        return "image", image.convert("RGBA")


def coverage_summary(records):
    """Count catalogue records and packaged media independently of decoding status."""
    counts = defaultdict(Counter)
    statuses = defaultdict(Counter)
    for record in records:
        kind = record["kind"]
        counts[kind]["records"] += 1
        counts[kind]["with_media"] += bool(record.get("media"))
        counts[kind]["media_references"] += len(record.get("media", ()))
        metadata = record["metadata"]
        status = metadata.get("status") or metadata.get("structural_status") or "unreported"
        statuses[kind][status] += 1
    return {kind: {**row, "statuses": dict(statuses[kind])}
            for kind, row in sorted(counts.items())}


def functional_coverage(records):
    """Count distinct evidence and potential Workbench actions."""
    report = Counter()
    for record in records:
        semantic = record["semantics"]
        if semantic["classification"] != "unclassified":
            report["Classified records"] += 1
            report[f"  {semantic['verification'].capitalize()} roles"] += 1
        if record["kind"] == "costume":
            options = media_options(record)
            roles = [role for _, role, _ in options if DIRECTION.fullmatch(role)]
            if roles:
                report["Costumes with a Workbench selection"] += 1
                report["Costumes with a provisional packaged CLUT"] += 1
                report["Costume selections available"] += len(roles)
                report["  Verified initialization variants"] += len(recovery_options(record))
        if record["kind"] == "sound":
            tags = native_audio_tags(record)
            if any(Path(ref["path"]).suffix.casefold() == ".wav" for ref in record.get("media", ())):
                report["Audio resources with a packaged WAV reference"] += 1
            elif tags & {"ADL ", "ROL ", "SPK ", "SBL "}:
                report["Audio resources with a renderable format and no packaged WAV"] += 1
            else:
                report["Audio resources without a recognized playable rendition"] += 1
    return report


def inspector_sections(asset_id, record, annotation):
    """Summarize catalogue fields without conflating source and personal metadata."""
    metadata = record["metadata"]
    semantic = record["semantics"]
    overview = [
        ("Game", GAMES.get(asset_id.game, asset_id.game)),
        ("Edition", EDITIONS.get(asset_id.edition, asset_id.edition)),
        ("Asset ID", asset_id.key),
        ("Type", record["kind"].replace("_", " ").title()),
    ]
    size = metadata.get("size") or (metadata.get("width"), metadata.get("height"))
    if isinstance(size, (list, tuple)) and len(size) == 2 and all(type(n) is int for n in size):
        overview.append(("Dimensions", f"{size[0]} × {size[1]} px"))
    if metadata.get("font_height") is not None:
        overview.append(("Glyph height", f"{metadata['font_height']} px"))
    overview.append(("Packaged previews", str(len(media_options(record)))))

    source = [
        ("Classification", semantic["classification"].replace("_", " ").capitalize()),
        ("Verification", semantic["verification"].capitalize()),
    ]
    group = group_of(semantic)
    if group.get("name"):
        source.append(("Group" if "asset_group" in semantic else "Character group", group["name"]))
    if semantic.get("tags"):
        source.append(("Tags", ", ".join(semantic["tags"])))
    if semantic.get("evidence"):
        source.append(("Evidence", " ".join(semantic["evidence"])))
    if semantic.get("description"):
        source.append(("Description", semantic["description"]))
    if metadata.get("status"):
        source.append(("Catalogue status", metadata["status"].replace("_", " ").capitalize()))
    classification, has_identity = classification_status(record, annotation)
    if record["kind"] in UNKNOWN_KINDS.values():
        if classification == "unclassified":
            overview.append(("Role review", "Unknown"))
        if not has_identity:
            overview.append(("Identity", "Unknown"))
    if record["kind"] == "sound":
        from .mi2_audio_render import HARDWARE_NAMES

        if metadata.get("sample_rate"):
            source.append(("Stored sound", f"8-bit mono, {metadata['sample_rate']:,} Hz, {metadata['samples']:,} samples"))
        tags = native_audio_tags(record)
        names = {tag: name for name, tag in HARDWARE_NAMES.values()}
        if not metadata.get("sample_rate"):
            source.append(("Native renditions", ", ".join(names.get(tag, tag.strip()) for tag in sorted(tags))
                           if tags else "None listed in this catalogue"))
    if record["kind"] == "object":
        if metadata.get("room") is not None:
            source.append(("Physical room", str(metadata["room"])))
        if "states" in metadata:
            source.append(("Stored image states", str(len(metadata["states"]))))
    sections = [("Asset", overview), ("Catalogue", source)]
    if record["kind"] == "room":
        from .workbench_room_config import available_configurations
        from .workbench_room_evidence import ROOM_ACTIONS

        variants = available_configurations(asset_id, record)
        if variants:
            sections.append(("Room configurations", [(row["label"], row["limitations"]) for row in variants.values()]))
        action = ROOM_ACTIONS.get((asset_id.game, asset_id.edition, asset_id.key, metadata.get("source_sha256")))
        if action:
            sections.append(("Scripted interaction", [(action["label"], action["effects"]),
                                                       ("Preview", action["preview"])]))

    personal = []
    for key, label in (("name", "Name"), ("description", "Description"),
                       ("classification", "Classification"), ("classification_status", "Status"), ("group", "Group"),
                       ("tags", "Tags"), ("collections", "Collections")):
        value = annotation.get(key)
        if value:
            if key == "classification":
                value = value.replace("_", " ").capitalize()
            personal.append((label, ", ".join(value) if isinstance(value, list) else value))
    if personal:
        sections.append(("Your annotation", personal))
    return sections


def no_media_note(record):
    """Why an asset has nothing to preview, in plain words."""
    kind = record["kind"]
    tags = set(record["semantics"].get("tags", ()))
    if kind == "object":
        if "inventory item" in tags:
            return ("No image: this is an inventory item. MI1's inventory is text-only, and MI2 items picked "
                    "up from a click area use their inventory icon, which is a separate object.")
        return "No image: this object is a click area or script hotspot, painted into the room background."
    if kind == "sound":
        if "missing resource" in tags:
            return "No preview: the game files have no data for this sound slot."
        tags = {row["tag"] for row in record["metadata"].get("renditions", ())}
        if tags & {"ADL ", "ROL ", "SPK "}:
            return ("No native render yet. Choose Native audio › Render native audio for this library "
                    "(or Render this sound) to render it with the game's own instruments.")
        return "No preview: this sound slot has no playable rendition in the game files."
    return "No playable media. Inspect coverage for unsupported or initialization-dependent selections."

