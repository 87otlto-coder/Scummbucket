"""One entry per game in the Workbench's game list (no Tk in here).

Opening a game again replaces its earlier library instead of adding another entry. The replaced one is "set aside": off the list, but
remembered, because a scene opens only with the exact library it was made with. A scene that names a set-aside library opens it
by itself. What the Workbench or the bridge generated is deleted at the next load of that game from its files, unless a known scene
uses it. Portable packages, exports made elsewhere and game files are never deleted.
"""

import json
from pathlib import Path
import re
import shutil

from . import bridge_link
from .asset_media import digest_file

SET_ASIDE = "bridge_replaced"       # {catalogue path: [game, edition]}; the name is older than its use for every game
LISTED = ("paths", "libraries", "editions", "import_info")


def from_files(row):
    """Whether a saved library was made from original game files, by the Workbench itself or through the bridge."""
    return row.get("origin") == "game-files" or bridge_link.from_game_files(row["path"])


def saved_groups(rows, active=None):
    """The saved libraries by game, the one to open first in front: ``{(game, edition): [row, ...]}``.

    Libraries made from game files come first, among them the one used last, then the newest. An entry that cannot be read is
    left out: its own error is reported when it is opened."""
    groups = {}
    for row in rows:
        try:
            path = Path(row["path"]).resolve()
            order = (not from_files(row), row["path"] != active, -path.stat().st_mtime)
            groups.setdefault((json.loads(path.read_bytes())["game"], row["edition"]), []).append((order, row))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return {identity: [row for _, row in sorted(found, key=lambda item: item[0])] for identity, found in groups.items()}


def scene_libraries(workbench):
    """Catalogues that a known scene uses: open, recent and recoverable scenes, and the other scenes in the recent ones' folders."""
    paths = {Path(source.path).resolve() for editor in list(workbench.documents.values())
             for source in getattr(editor, "sources", {}).values() if getattr(source, "path", None)}
    scenes = {Path(path) for path in workbench.preferences.data.get("recent_projects", [])}
    for folder in {scene.parent for scene in scenes}:
        scenes.update(folder.glob("*.scummscene"))
    for scene in [*scenes, *(workbench.preferences.path.parent / "recovery").glob("*.json")]:
        try:
            document = json.loads(scene.read_bytes())
            paths.update(Path(source["path"]).resolve() for source in project_references(document))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue        # a moved or damaged scene cannot name a library
    return paths


def project_references(document):
    """The libraries a saved scene names."""
    sources = [document.get("library", {}), *document.get("sources", {}).values()]
    return [source for source in sources if isinstance(source.get("path"), str)]


def scene_references(scene):
    """The libraries a compiled scene names."""
    return [origin["library"] for states in scene.track_provenance.values() for origin in states if "library" in origin]


def with_set_aside(workbench, available, references):
    """``available`` libraries plus the set-aside ones that ``references`` name by their exact fingerprint."""
    found = list(available)
    present = {library.catalogue_digest(*identity) for _, library, identity in found}
    aside = workbench.preferences.data.get(SET_ASIDE, {})
    for digest in dict.fromkeys(reference.get("sha256") for reference in references):
        if digest in present:
            continue
        for path, (_, edition) in aside.items():
            if Path(path).is_file() and digest_file(Path(path)) == digest:
                found.append((Path(path), *workbench.prepare_library(path, edition)))   # its files are hash-checked when used
                break
    return found


def set_aside(settings, replaced):
    """Settings with the ``replaced`` libraries (path: [game, edition]) off the list and remembered."""
    libraries = {key: row for key, row in settings["libraries"].items()
                 if str(Path(row.get("path", "")).resolve()) not in replaced}
    return dict(settings, libraries=libraries, **{SET_ASIDE: {**settings.get(SET_ASIDE, {}), **replaced}})


def purge(roots, replaced, kept):
    """Delete what was generated for the ``replaced`` catalogues and no ``kept`` catalogue still needs.

    Only folders directly inside one of ``roots`` can go. Returns ``(deleted folders, problems)``."""
    roots = {Path(root).resolve() for root in roots}

    def made(catalogue):
        folders = [Path(catalogue).resolve().parent]
        source = bridge_link.source_of(catalogue)
        if source is not None:
            folders.append(source.resolve().parent)         # roms/<name>/bundles
        return folders

    needed = {folder for catalogue in kept for folder in made(catalogue)}
    doomed = dict.fromkeys(folder for catalogue in replaced for folder in made(catalogue)
                           if folder.parent in roots and folder not in needed and folder.is_dir())
    deleted, problems = [], []
    for folder in doomed:
        try:
            shutil.rmtree(folder)
            deleted.append(folder)
        except OSError as exc:
            problems.append(f"{folder}: {type(exc).__name__}: {exc}")
    return deleted, problems


def replace_older(workbench, catalogue, *, delete):
    """Make ``catalogue``, which is open, the only entry of its game. ``delete``: also remove generated files of the older ones.

    Returns lines that say what happened."""
    current = Path(catalogue).resolve()
    try:
        identity = next(workbench.editions[label] for label, path in workbench.paths.items() if path == current)
        older = [label for label, path in workbench.paths.items() if path != current and workbench.editions[label] == identity]
        gone = {workbench.paths[label] for label in older}
        saved = saved_groups(workbench.preferences.data["libraries"].values()).get(identity, ())
        gone |= {Path(row["path"]).resolve() for row in saved} - {current}
        for label in older:
            for table in LISTED:
                getattr(workbench, table).pop(label, None)
        label = next(label for label, path in workbench.paths.items() if path == current)
        plain = re.sub(r" \(\d+\)$", "", label)
        if plain not in workbench.paths:        # the number told it from the entry that has just gone
            for table in LISTED:
                if label in getattr(workbench, table):
                    getattr(workbench, table)[plain] = getattr(workbench, table).pop(label)
            if workbench.game.get() == label:
                workbench.game.set(plain)
        workbench.games.configure(values=tuple(workbench.editions))
        settings = set_aside(workbench.preferences.data, {str(path): list(identity) for path in gone})
        settings[SET_ASIDE].pop(str(current), None)
        deleted, problems = [], []
        if delete:
            in_use = scene_libraries(workbench)
            roots = [workbench.import_cache]
            if bridge_link.loaded_root(workbench) is not None:
                output = bridge_link.output_folder(workbench.preferences.path)
                roots += [output / "catalogues", output / "roms"]
            replaced = {Path(path) for path, game in settings[SET_ASIDE].items() if tuple(game) == identity} - in_use
            deleted, problems = purge(roots, sorted(replaced), {*workbench.paths.values(), *in_use})
        settings[SET_ASIDE] = {path: game for path, game in settings[SET_ASIDE].items() if Path(path).is_file()}
        workbench.preferences.save(settings)
    except Exception as exc:        # the new library is open either way
        workbench.report_error("Replace the older library of this game", exc)
        return [f"Older libraries of this game could not be replaced: {exc}"]
    if problems:
        workbench.report_error("Delete replaced libraries", OSError("; ".join(problems)))
    return [*([f"Replaced {len(gone)} older librar{'y' if len(gone) == 1 else 'ies'} of this game in the list."] if gone else []),
            *[f"Deleted: {folder}" for folder in deleted], *[f"Could not delete: {line}" for line in problems]]
