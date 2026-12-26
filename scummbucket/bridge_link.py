"""Find, load and call the separate ScummBucketBridge checkout (no Tk in here).

ScummBucketBridge turns animation and sound bundles from other extractors into ScummBucket catalogues. It is not part of
ScummBucket: this module only locates its folder, loads its plugin through the ordinary plugin loader, and calls its own
functions. No bundle is read, translated or labelled here.

The chosen folder is remembered as the bridge's plugin path in the ``"plugins"`` list of the Workbench settings, which is
the same entry the bridge's own launcher writes.
"""

from collections import namedtuple
import importlib
import json
import os
from pathlib import Path
import shutil
import time

from .workbench_plugins import load_plugins

FOLDER_NAME = "ScummBucketBridge"
PLUGIN = Path("plugin") / "spritemine_bridge.py"
PACKAGE = "scummbucket_bridge"
MODULES = {"catalogue": ("build_catalogue",),
           "launcher_state": ("catalogue_folder", "stale_reason", "mark_source", "SOURCE_MARKER"),
           "rom_load": ("load_bundles", "spritemine_python", "Cancelled", "BRIDGE_OUTPUT")}
REPORT = "bridge-report.json"
RECENT = "bridge_bundle_folders"
REPLACED = "bridge_replaced"        # libraries taken off the list at a start; their files go at the next load of the game
MK_EXTRACTOR = "bridge_mk_extractor"

Export = namedtuple("Export", "folder name game animations sounds modified problem")
Loaded = namedtuple("Loaded", "catalogue reused notes")


# --- the bridge folder ---------------------------------------------------------------------------------------------

def bridge_root(folder):
    """The ScummBucketBridge folder for what the user picked: the folder itself or anything just inside it."""
    folder = Path(folder)
    for candidate in (folder, *list(folder.parents)[:3]):
        if (candidate / PLUGIN).is_file() and (candidate / "src" / PACKAGE / "catalogue.py").is_file():
            return candidate.resolve()
    raise ValueError(f"{folder} is not a {FOLDER_NAME} folder: it has no {PLUGIN} beside src/{PACKAGE}")


def _plugin_paths(settings):
    paths = settings.get("plugins", [])
    if not isinstance(paths, list):
        raise ValueError('"plugins" in the Workbench settings must be a list of file paths')
    return paths


def _is_bridge(path):
    return isinstance(path, str) and Path(path).parts[-2:] == PLUGIN.parts


def saved_root(settings):
    """The bridge folder the settings name, whether or not it still exists; None when there is none."""
    return next((Path(path).parents[1] for path in _plugin_paths(settings) if _is_bridge(path)), None)


def nearby_root(start=None):
    """A bridge checkout beside this ScummBucket checkout, or None."""
    try:
        return bridge_root(Path(start or Path(__file__).resolve().parents[2]) / FOLDER_NAME)
    except ValueError:
        return None


def settings_with(settings, root):
    """Settings that load the bridge at ``root`` at start; any other bridge folder is replaced, other plugins are kept."""
    kept = [path for path in _plugin_paths(settings) if not _is_bridge(path)]
    return dict(settings, plugins=[*kept, str(Path(root) / PLUGIN)])


def settings_without(settings):
    return dict(settings, plugins=[path for path in _plugin_paths(settings) if not _is_bridge(path)])


def loaded_root(workbench):
    """The folder of the bridge that is running in this Workbench, or None."""
    return next((Path(path).resolve().parents[1] for path in workbench.loaded_plugins if _is_bridge(str(path))), None)


def load(workbench, folder):
    """Load the bridge now and remember it. Returns True, or False when another copy runs until the next start."""
    root = bridge_root(folder)
    settings = settings_with(workbench.preferences.data, root)
    running = loaded_root(workbench)
    if running is None:
        failures = load_plugins(workbench, [str(root / PLUGIN)])
        if failures:
            raise failures[0][1]
        modules()
    workbench.preferences.save(settings)
    return running in (None, root)


def modules():
    """The bridge's own modules, checked for the functions called here."""
    found = {}
    for name, needed in MODULES.items():
        module = importlib.import_module(f"{PACKAGE}.{name}")
        missing = [item for item in needed if not hasattr(module, item)]
        if missing:
            raise ValueError(f"This {FOLDER_NAME} is too old: {name}.py has no {', '.join(missing)}. Update it and restart.")
        found[name] = module
    return found


# --- bundles --------------------------------------------------------------------------------------------------------

def output_folder(settings_path):
    """Where the bridge keeps exports and catalogues; a folder beside the settings when its own does not exist here."""
    own = Path(modules()["rom_load"].BRIDGE_OUTPUT)
    return own if own.is_dir() else Path(settings_path).parent / "bridge"


def bundle_folders(folder):
    """``(bundles folder, animation folders, sound folders)`` for an export, its ``bundles`` folder or one bundle in it."""
    folder = Path(folder)
    choices = [folder, folder / "bundles"]
    if (folder / "bundle.json").is_file() or (folder / "sound.json").is_file():
        choices = [folder.parent]
    for choice in choices:
        animations = sorted(path.parent for path in choice.glob("*/bundle.json"))
        sounds = sorted(path.parent for path in choice.glob("*/sound.json"))
        if animations or sounds:
            return choice, animations, sounds
    raise ValueError(f"No bundles in {folder}. Choose the folder that holds one subfolder per animation or sound, "
                     "each with a bundle.json or sound.json (usually named \"bundles\").")


def describe(folder):
    """One row for the list of exports. A damaged export is listed with its problem, not left out."""
    folder, animations, sounds = bundle_folders(folder)
    name = folder.parent.name if folder.name.casefold() == "bundles" else folder.name
    first = animations[0] / "bundle.json" if animations else sounds[0] / "sound.json"
    game, problem = "?", ""
    try:
        game = str(json.loads(first.read_text(encoding="utf-8"))["source"]["game"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        problem = f"{first.parent.name}/{first.name} cannot be read: {type(exc).__name__}: {exc}"
    return Export(folder, name, game, len(animations), len(sounds), folder.stat().st_mtime, problem)


def exports(output, recent=()):
    """``(exports newest first, problems)``: exports in the bridge's output folder, those it built a catalogue from
    before, and those opened here before."""
    marker = modules()["launcher_state"].SOURCE_MARKER
    output, problems = Path(output), []
    candidates = [Path(path) for path in recent if isinstance(path, str)]
    for path in sorted((output / "catalogues").glob(f"*/{marker}")):
        try:
            candidates.append(Path(path.read_text(encoding="utf-8").strip()))
        except (OSError, ValueError) as exc:
            problems.append(f"{path}: {exc}")
    for parent in (output, output / "roms"):
        if parent.is_dir():
            candidates += [path for path in parent.iterdir()
                           if path.is_dir() and path.name not in ("catalogues", "roms", "spritemine-cache")
                           and ".building-" not in path.name]
    rows = {}
    for path in candidates:
        try:
            row = describe(path)
            rows[os.path.normcase(row.folder.resolve())] = row
        except ValueError:
            continue        # an ordinary folder, or an export that is no longer there
        except OSError as exc:
            problems.append(f"{path}: {exc}")
    return sorted(rows.values(), key=lambda row: -row.modified), problems


def source_of(catalogue):
    """The bundles folder a mounted catalogue was built from, or None when the bridge did not record it."""
    try:
        return Path(Path(catalogue).with_name("bundles_path.txt").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def library_name(catalogue):
    """The folder name of a catalogue the bridge wrote (it leaves a report beside it), or None for any other catalogue."""
    catalogue = Path(catalogue)
    return catalogue.parent.name if catalogue.with_name(REPORT).is_file() else None


# --- replacing ------------------------------------------------------------------------------------------------------

def is_bridge_library(catalogue, output):
    """Whether the bridge made this catalogue: it left a report or a source note, or it is in the bridge's catalogues."""
    catalogue = Path(catalogue)
    return (library_name(catalogue) is not None or source_of(catalogue) is not None
            or catalogue.resolve().parent.parent == (Path(output) / "catalogues").resolve())


def saved_bridge_rows(rows):
    """The saved libraries the bridge made, by game: ``{(game, edition): [row, ...]}``, newest catalogue first.

    The bridge marks the assets it writes, so this also knows its early catalogues, which have no report or source note.
    An entry that cannot be read is left out: its own error is reported when it is opened."""
    groups = {}
    for row in rows:
        try:
            path = Path(row["path"]).resolve()
            if row.get("origin") == "game-files":
                continue
            document = json.loads(path.read_bytes())
            if (library_name(path) is None and source_of(path) is None
                    and not any("bridge" in (asset.get("metadata") or {}) for asset in document["assets"])):
                continue
            groups.setdefault((document["game"], row["edition"]), []).append((path.stat().st_mtime, row))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return {identity: [row for _, row in sorted(found, key=lambda item: -item[0])] for identity, found in groups.items()}


def scene_libraries(workbench):
    """Catalogues that an open, recent or recoverable scene uses. A scene opens only with the exact library it was made with."""
    paths = {Path(source.path).resolve() for editor in list(workbench.documents.values())
             for source in getattr(editor, "sources", {}).values() if getattr(source, "path", None)}
    recovery = workbench.preferences.path.parent / "recovery"
    for scene in [*workbench.preferences.data.get("recent_projects", []), *recovery.glob("*.json")]:
        try:
            document = json.loads(Path(scene).read_bytes())
            for source in [document.get("library", {}), *document.get("sources", {}).values()]:
                if isinstance(source.get("path"), str):
                    paths.add(Path(source["path"]).resolve())
        except (OSError, ValueError, TypeError, AttributeError):
            continue        # a moved or damaged scene cannot name a library
    return paths


def purge(output, replaced, kept):
    """Delete what the bridge generated for the ``replaced`` catalogues and no ``kept`` catalogue still needs.

    Only folders directly inside ``output``'s ``catalogues`` and ``roms`` can go. Exports anywhere else, and the game files,
    are never touched. Returns ``(deleted folders, problems)``."""
    output = Path(output)
    catalogues, roms = (output / "catalogues").resolve(), (output / "roms").resolve()

    def made(catalogue):
        folders = [Path(catalogue).resolve().parent]
        source = source_of(catalogue)
        if source is not None:
            folders.append(source.resolve().parent)         # roms/<name>/bundles
        return folders

    needed = {folder for catalogue in kept for folder in made(catalogue)}
    doomed = []
    for catalogue in replaced:
        for folder in made(catalogue):
            if folder.parent in (catalogues, roms) and folder not in needed and folder not in doomed and folder.is_dir():
                doomed.append(folder)
    deleted, problems = [], []
    for folder in doomed:
        try:
            shutil.rmtree(folder)
            deleted.append(folder)
        except OSError as exc:
            problems.append(f"{folder}: {type(exc).__name__}: {exc}")
    return deleted, problems


# --- building ------------------------------------------------------------------------------------------------------

def load_export(folder, output, progress=lambda text, fraction: None, cancel=None):
    """Have the bridge build a catalogue for an export, or reuse the one it built from the same files."""
    bridge = modules()
    state, cancelled = bridge["launcher_state"], bridge["rom_load"].Cancelled
    folder, animations, sounds = bundle_folders(folder)
    target = state.catalogue_folder(Path(output) / "catalogues", folder)
    notes = []
    if not (folder / "classification.json").is_file():
        notes.append("This export has no classification.json, so its assets keep their names but stay Unclassified.")
    why = state.stale_reason(target, folder)
    if why is None:
        return Loaded(target / "catalogue.json", True, notes)
    progress(f"Reading {len(animations) + len(sounds):,} bundles…", 0.0)

    def step(done, total):
        if cancel is not None and cancel.is_set():
            raise cancelled("Cancelled")
        progress(f"Building the catalogue: {done:,} of {total:,} bundles", done / total)

    stamp = time.strftime("%Y%m%d-%H%M%S")
    # Built beside the final name, so a failed or cancelled build never costs the catalogue that was there.
    building = target.with_name(f"{target.name}.building-{stamp}")
    try:
        bridge["catalogue"].build_catalogue(animations, building, progress=step, sound_folders=sounds)
        state.mark_source(building, folder)
        old = None
        if target.exists():
            old = target.with_name(f"{target.name}.old-{stamp}")
            target.rename(old)
        building.rename(target)
        if old is not None:
            notes.append(f"The earlier catalogue was rebuilt because {why}, and replaced.")
            try:
                shutil.rmtree(old)
            except OSError as exc:
                notes.append(f"The earlier copy could not be deleted: {old}: {exc}")
    except BaseException:
        shutil.rmtree(building, ignore_errors=True)
        raise
    return Loaded(target / "catalogue.json", False, notes)


def load_rom(rom, output, progress=lambda text, fraction: None, cancel=None):
    """The bundles folder for an original ROM. The bridge runs SpriteMine for this, or reuses a finished export."""
    rom_load = modules()["rom_load"]
    try:
        return rom_load.load_bundles(rom, output=Path(output), cancel=cancel,
                                     progress=lambda fraction, text: progress(text, fraction))
    except FileNotFoundError as exc:
        python = rom_load.spritemine_python()
        if python.is_file():
            raise
        raise ValueError(f"The bridge needs SpriteMine to read a ROM, and {python} does not exist. "
                         "Open an exported bundles folder instead.") from exc


def mk_loader():
    """The bridge's Mortal Kombat loader. Older copies of the bridge do not have one."""
    try:
        return importlib.import_module(f"{PACKAGE}.mk_load")
    except ModuleNotFoundError as exc:
        if exc.name != f"{PACKAGE}.mk_load":
            raise
        raise ValueError(f"This {FOLDER_NAME} cannot read Mortal Kombat's game files yet. Update it and restart.") from exc


def mk_games():
    """``[(title, program file, problem)]`` as the bridge lists them; ``problem`` says why a game cannot be loaded, or is None."""
    loader = mk_loader()
    rows = []
    for game in loader.GAMES:
        try:
            loader.check_exportable(game)
            problem = f"its exporter is only on the unmerged branch {game.branch}" if game.branch else None
        except Exception as exc:        # outside code, which has its own error type
            problem = str(exc)
        rows.append((game.title, game.program, problem))
    return rows


def mk_note(games):
    """One sentence or more on what the bridge can load, for the window."""
    ready = [f"{title} ({program})" for title, program, problem in games if not problem]
    text = f"This bridge loads {', '.join(ready)}." if ready else "This bridge loads none of the games."
    return " ".join([text, *(f"{title}: {problem.rstrip('.')}." for title, _, problem in games if problem)])


def load_mk(source, output, progress=lambda text, fraction: None, cancel=None, extractor=None):
    """The bundles folder for the original Mortal Kombat files. The bridge runs mk-dos-archive, or reuses an export."""
    return mk_loader().load_game(source, extractor=extractor, output=Path(output), cancel=cancel,
                                 progress=lambda fraction, text: progress(text, fraction))


def report_lines(catalogue):
    """What the bridge says it translated, with its evidence labels and every problem it recorded."""
    path = Path(catalogue).with_name(REPORT)
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        named = lambda counts: ", ".join(f"{count:,} {name.replace('_', ' ')}" for name, count in counts.items() if count)
        lines = [f"Assets: {named(report['assets']) or 'none'}",
                 f"Usable as: {named(report['features']) or 'nothing'}",
                 f"Evidence, as stated by the bridge: {named(report['status']).upper() or 'none stated'}"]
        problems = report["problems"]
        if problems:
            lines.append(f"Not fully translated ({len(problems):,}):")
            lines += [f"  {row['key']} {row['name']}: {row['problem']}" for row in problems]
        return lines
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return [f"The bridge's report could not be read ({path}): {type(exc).__name__}: {exc}"]
