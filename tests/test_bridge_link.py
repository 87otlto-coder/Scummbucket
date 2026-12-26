"""Loading ScummBucketBridge from the Workbench, against a stand-in bridge written here (no game files, no real bridge)."""
import json
import os
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from scummbucket import bridge_link

ROM = "ab" * 32
PLUGIN = '''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
def register(workbench):
    workbench.plugin_commands.append(("Stand-in", lambda: None))
'''
CATALOGUE = '''
import json
from pathlib import Path
def build_catalogue(animations, out, progress=None, sound_folders=()):
    out = Path(out)
    out.mkdir(parents=True)
    every = [*animations, *sound_folders]
    for done, folder in enumerate(every, 1):
        if (Path(folder) / "broken").exists():
            raise ValueError("stand-in refused " + Path(folder).name)
        progress(done, len(every))
    source = [{"label": "synthetic", "size": 1, "sha256": "ab" * 32}]
    (out / "catalogue.json").write_text(json.dumps({"schema": "mi2-asset-catalogue/1", "game": "stand-in", "edition": "test",
        "sources": source, "coverage": {}, "assets": [{"key": "room:1", "kind": "room", "references": [], "media": [],
        "metadata": {"id": 1, "source_sha256": "ab" * 32}}]}))
    (out / "bridge-report.json").write_text(json.dumps({"assets": {"object": len(animations)}, "features": {"animations": 2},
        "status": {"archive decoded": 2}, "problems": [{"key": "sound:1", "name": "Beep", "problem": "loop past the end"}]}))
    return out / "catalogue.json"
'''
LAUNCHER = '''
from pathlib import Path
SOURCE_MARKER = "bundles_path.txt"
def catalogue_folder(catalogues, bundles):
    return Path(catalogues) / (Path(bundles).parent.name + "-c1")
def stale_reason(folder, bundles):
    if not (Path(folder) / "catalogue.json").is_file():
        return "no catalogue has been built there yet"
    return "a bundle is newer" if (Path(bundles) / "newer").exists() else None
def mark_source(folder, bundles):
    (Path(folder) / SOURCE_MARKER).write_text(str(Path(bundles).resolve()))
'''
ROM_LOAD = '''
from pathlib import Path
BRIDGE_OUTPUT = Path("no-such-folder-here")
class Cancelled(Exception):
    pass
def spritemine_python():
    return Path("no-such-folder-here/python")
def load_bundles(rom, *, output, progress, cancel):
    folder = Path(output) / "roms" / "cached" / "bundles"
    if not folder.is_dir():
        raise FileNotFoundError("python")
    progress(1.0, "Using cached bundles")
    return folder
'''


MK_LOAD = '''
from pathlib import Path
EXTRACTORS = ()
class Game:
    def __init__(self, title, program, branch=None):
        self.title, self.program, self.branch = title, program, branch
GAMES = (Game("Game One", "ONE.EXE"), Game("Game Two", "TWO.EXE", "stand-in-branch"), Game("Game Three", "THREE.EXE"))
def identify(source):
    return next(game for game in GAMES if game.program == Path(source).name.upper())
def check_exportable(game):
    if game.title == "Game Three":
        raise RuntimeError("stand-in: no exporter yet")
def is_extractor(folder, game):
    return (Path(folder) / "export.js").is_file()
def find_extractor(chosen=None, game=None):
    if not chosen or not is_extractor(chosen, game):
        raise RuntimeError("stand-in: not mk-dos-archive")
    return Path(chosen)
def load_game(source, *, extractor, output, progress, cancel):
    progress(0.5, "Exporting")
    return Path(source).parent / "bundles"
'''


def make_bridge(folder, plugin=PLUGIN):
    folder = Path(folder)
    package = folder / "src" / "scummbucket_bridge"
    package.mkdir(parents=True)
    (folder / "plugin").mkdir()
    (folder / bridge_link.PLUGIN).write_text(plugin)
    for name, text in (("__init__", ""), ("catalogue", CATALOGUE), ("launcher_state", LAUNCHER), ("rom_load", ROM_LOAD),
                       ("mk_load", MK_LOAD)):
        (package / f"{name}.py").write_text(text)
    return folder


def make_export(folder, game="Stand-in Game", animations=2):
    bundles = Path(folder) / "bundles"
    for number in range(animations):
        (bundles / f"a{number}").mkdir(parents=True)
        (bundles / f"a{number}" / "bundle.json").write_text(json.dumps({"source": {"game": game}}))
    (bundles / "s0").mkdir()
    (bundles / "s0" / "sound.json").write_text("{}")
    return bundles


class BridgeCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name).resolve()
        self.addCleanup(setattr, sys, "path", list(sys.path))
        self.addCleanup(self.unload)
        self.unload()
        self.bridge = make_bridge(self.folder / "ScummBucketBridge")

    @staticmethod
    def unload():
        for name in [name for name in sys.modules if name.split(".")[0] == bridge_link.PACKAGE]:
            del sys.modules[name]

    def host(self, **data):
        preferences = SimpleNamespace(data=data, path=self.folder / "settings" / "workbench.json")
        preferences.save = lambda settings: setattr(preferences, "data", settings)
        return SimpleNamespace(plugin_commands=[], plugin_overlays=[], loaded_plugins=[], preferences=preferences)


class BridgeFolderTests(BridgeCase):
    def test_the_folder_or_a_folder_inside_it_is_accepted_and_anything_else_is_explained(self):
        for picked in (self.bridge, self.bridge / "plugin", self.bridge / "src" / "scummbucket_bridge"):
            self.assertEqual(bridge_link.bridge_root(picked), self.bridge)
        with self.assertRaisesRegex(ValueError, "not a ScummBucketBridge folder"):
            bridge_link.bridge_root(self.folder)

    def test_a_bridge_beside_the_checkout_is_found(self):
        self.assertEqual(bridge_link.nearby_root(self.folder), self.bridge)
        self.assertIsNone(bridge_link.nearby_root(self.folder / "settings"))

    def test_loading_runs_now_and_is_remembered_beside_other_plugins(self):
        host = self.host(plugins=["C:/other.py"])
        self.assertTrue(bridge_link.load(host, self.bridge))
        self.assertTrue(bridge_link.load(host, self.bridge))
        self.assertEqual(len(host.plugin_commands), 1)                   # a second load does not register it twice
        self.assertEqual(host.preferences.data["plugins"], ["C:/other.py", str(self.bridge / bridge_link.PLUGIN)])
        self.assertEqual(bridge_link.loaded_root(host), self.bridge)
        self.assertEqual(bridge_link.settings_without(host.preferences.data)["plugins"], ["C:/other.py"])

    def test_another_copy_is_saved_for_the_next_start_only(self):
        host = self.host()
        bridge_link.load(host, self.bridge)
        other = make_bridge(self.folder / "other")
        self.assertFalse(bridge_link.load(host, other))
        self.assertEqual(bridge_link.loaded_root(host), self.bridge)
        self.assertEqual(bridge_link.saved_root(host.preferences.data), other)
        self.assertEqual(len(host.preferences.data["plugins"]), 1)

    def test_a_plugin_that_fails_is_not_remembered_and_leaves_nothing_behind(self):
        broken = make_bridge(self.folder / "broken", PLUGIN + "    raise RuntimeError('boom')\n")
        host = self.host()
        with self.assertRaisesRegex(RuntimeError, "boom"):
            bridge_link.load(host, broken)
        self.assertEqual((host.plugin_commands, host.loaded_plugins, host.preferences.data), ([], [], {}))

    def test_an_old_bridge_is_named_as_too_old(self):
        (self.bridge / "src" / "scummbucket_bridge" / "launcher_state.py").write_text("")
        with self.assertRaisesRegex(ValueError, "too old: launcher_state.py has no catalogue_folder"):
            bridge_link.load(self.host(), self.bridge)

    def test_a_damaged_plugins_setting_is_reported(self):
        with self.assertRaisesRegex(ValueError, "must be a list"):
            bridge_link.saved_root({"plugins": "x"})


class BundleTests(BridgeCase):
    def setUp(self):
        super().setUp()
        bridge_link.load(self.host(), self.bridge)
        self.output = self.folder / "output"
        self.bundles = make_export(self.output / "kano")

    def test_an_export_its_bundles_folder_or_one_bundle_all_name_the_same_export(self):
        for picked in (self.bundles.parent, self.bundles, self.bundles / "a0"):
            folder, animations, sounds = bridge_link.bundle_folders(picked)
            self.assertEqual((folder, len(animations), len(sounds)), (self.bundles, 2, 1))
        with self.assertRaisesRegex(ValueError, "No bundles in"):
            bridge_link.bundle_folders(self.folder / "ScummBucketBridge")

    def test_the_list_holds_known_and_recent_exports_once_and_shows_damage(self):
        make_export(self.output / "roms" / "rom-a")
        elsewhere = make_export(self.folder / "elsewhere")
        damaged = make_export(self.output / "damaged")
        (damaged / "a0" / "bundle.json").write_text("{")
        bridge_link.load_export(elsewhere, self.output)
        rows, problems = bridge_link.exports(self.output, [str(elsewhere), str(self.folder / "gone")])
        self.assertEqual(sorted(row.name for row in rows), ["damaged", "elsewhere", "kano", "rom-a"])
        self.assertEqual([row.name for row in rows if row.problem], ["damaged"])
        self.assertEqual({row.game for row in rows}, {"Stand-in Game", "?"})
        self.assertEqual(problems, [])

    def test_a_catalogue_is_built_once_then_reused(self):
        seen = []
        first = bridge_link.load_export(self.bundles, self.output, lambda text, fraction: seen.append(fraction))
        again = bridge_link.load_export(self.bundles, self.output)
        self.assertEqual((first.reused, again.reused, first.catalogue), (False, True, again.catalogue))
        self.assertEqual(seen[-1], 1)
        self.assertIn("no classification.json", first.notes[0])
        self.assertEqual(bridge_link.source_of(first.catalogue), self.bundles)
        self.assertEqual(bridge_link.library_name(first.catalogue), "kano-c1")
        self.assertIsNone(bridge_link.library_name(self.folder / "catalogue.json"))

    def test_a_rebuild_replaces_the_earlier_catalogue_and_a_failed_or_cancelled_one_leaves_it_in_place(self):
        catalogue = bridge_link.load_export(self.bundles, self.output).catalogue
        before = catalogue.read_bytes()
        (self.bundles / "newer").touch()
        (self.bundles / "a1" / "broken").touch()
        with self.assertRaisesRegex(ValueError, "stand-in refused a1"):
            bridge_link.load_export(self.bundles, self.output)
        (self.bundles / "a1" / "broken").unlink()
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(bridge_link.modules()["rom_load"].Cancelled):
            bridge_link.load_export(self.bundles, self.output, cancel=cancel)
        self.assertEqual(catalogue.read_bytes(), before)
        self.assertEqual([path.name for path in (self.output / "catalogues").iterdir()], ["kano-c1"])
        rebuilt = bridge_link.load_export(self.bundles, self.output)
        self.assertIn("a bundle is newer", rebuilt.notes[-1])
        self.assertEqual([path.name for path in (self.output / "catalogues").iterdir()], ["kano-c1"])

    def test_purge_deletes_only_what_the_bridge_generated_and_nothing_still_needed(self):
        rom = make_export(self.output / "roms" / "old")
        shared = make_export(self.output / "roms" / "shared")
        hand = make_export(self.output / "hand-made")
        build = lambda folder: bridge_link.load_export(folder, self.output).catalogue
        replaced = [build(rom), build(hand)]
        kept = build(shared)
        deleted, problems = bridge_link.purge(self.output, [*replaced, kept], [kept])
        self.assertEqual(problems, [])
        self.assertEqual(sorted(path.name for path in deleted), ["hand-made-c1", "old", "old-c1"])
        self.assertTrue(hand.is_dir() and shared.is_dir() and kept.is_file())

    def test_a_rom_uses_the_bridge_and_a_missing_spritemine_is_explained(self):
        with self.assertRaisesRegex(ValueError, "needs SpriteMine"):
            bridge_link.load_rom("game.nes", self.output)
        cached = make_export(self.output / "roms" / "cached")
        self.assertEqual(bridge_link.load_rom("game.nes", self.output), cached)

    def test_mortal_kombat_uses_the_bridge_and_an_older_bridge_says_so(self):
        seen = []
        folder = bridge_link.load_mk(self.output / "kano" / "ONE.EXE", self.output, lambda *step: seen.append(step))
        self.assertEqual((folder, seen), (self.bundles, [("Exporting", 0.5)]))
        (self.bridge / "src" / "scummbucket_bridge" / "mk_load.py").unlink()
        self.unload()
        with self.assertRaisesRegex(ValueError, "cannot read Mortal Kombat"):
            bridge_link.load_mk("ONE.EXE", self.output)

    def test_the_games_and_what_is_missing_come_from_the_bridge(self):
        self.assertEqual(bridge_link.mk_games(), [("Game One", "ONE.EXE", None),
                                                  ("Game Two", "TWO.EXE", "its exporter is only on the unmerged branch stand-in-branch"),
                                                  ("Game Three", "THREE.EXE", "stand-in: no exporter yet")])
        self.assertEqual(bridge_link.mk_note(bridge_link.mk_games()),
                         "This bridge loads Game One (ONE.EXE). Game Two: its exporter is only on the unmerged branch stand-in-branch. "
                         "Game Three: stand-in: no exporter yet.")
        self.assertIn("none of the games", bridge_link.mk_note([]))

    def test_the_report_repeats_evidence_labels_and_problems(self):
        catalogue = bridge_link.load_export(self.bundles, self.output).catalogue
        lines = "\n".join(bridge_link.report_lines(catalogue))
        self.assertIn("2 ARCHIVE DECODED", lines)
        self.assertIn("sound:1 Beep: loop past the end", lines)
        catalogue.with_name(bridge_link.REPORT).write_text("[]")
        self.assertIn("could not be read", bridge_link.report_lines(catalogue)[0])

    def test_output_falls_back_beside_the_settings(self):
        self.assertEqual(bridge_link.output_folder(self.folder / "workbench.json"), self.folder / "bridge")


class BridgeWindowTests(BridgeCase):
    def setUp(self):
        super().setUp()
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"No display: {exc}")
        self.root.withdraw()
        from scummbucket.workbench import Workbench
        from scummbucket.workbench_assets import Preferences

        settings = self.folder / "settings" / "workbench.json"
        self.bundles = make_export(settings.parent / "bridge" / "kano")
        with mock.patch.object(tk.Tk, "state", lambda *args: "normal"):
            self.workbench = Workbench(self.root, Preferences(settings))
        self.addCleanup(lambda: self.workbench.close())

    def wait(self, ready):
        end = time.monotonic() + 20
        while not ready():
            self.assertLess(time.monotonic(), end, "timed out")
            self.root.update()
            time.sleep(0.01)

    def test_load_the_bridge_open_a_game_and_show_an_error(self):
        from scummbucket import workbench_bridge

        with mock.patch.object(bridge_link, "nearby_root", return_value=self.bridge):
            window = workbench_bridge.open_window(self.workbench)
            self.assertIs(workbench_bridge.open_window(self.workbench), window)
            self.assertIn("not loaded", window.bridge_state.get())
            self.assertEqual(str(window.game_buttons[0].cget("state")), "disabled")
            window.load_button.invoke()
            self.assertIn("Loaded from", window.bridge_state.get())
            self.wait(lambda: window.rows)
            window.tree.selection_set(window.tree.get_children()[0])
            window.open_selected()
            self.assertEqual(str(window.cancel_button.cget("state")), "normal")
            self.wait(lambda: not window.busy)
        self.assertEqual(list(self.workbench.editions), ["stand-in / test · kano-c1 (bridge)"])
        self.assertIn("ARCHIVE DECODED", window.report.get("1.0", "end"))
        saved = json.loads(self.workbench.preferences.path.read_text(encoding="utf-8"))
        self.assertEqual(saved[bridge_link.RECENT], [str(self.bundles)])
        self.assertTrue(saved["libraries"])
        extractor = self.folder / "extractor"
        extractor.mkdir()
        dialogs = "scummbucket.workbench_bridge.filedialog."
        self.assertIn("This bridge loads Game One (ONE.EXE).", window.mk_state.get())
        with mock.patch(dialogs + "askopenfilename", return_value="") as ask:
            window.browse_mk()
        self.assertIn("ONE.EXE, TWO.EXE, THREE.EXE", ask.call_args.kwargs["title"])
        self.assertEqual(ask.call_args.kwargs["filetypes"][0][1], "ONE.EXE TWO.EXE THREE.EXE *.zip")
        with mock.patch(dialogs + "askopenfilename", return_value=str(self.bundles.parent / "THREE.EXE")):
            with mock.patch(dialogs + "askdirectory") as ask:
                window.browse_mk()                      # no exporter: said at once, without asking for a folder
            ask.assert_not_called()
            self.assertIn("no exporter yet", window.report.get("1.0", "end"))
        with mock.patch(dialogs + "askopenfilename", return_value=str(self.bundles.parent / "TWO.EXE")):
            with mock.patch(dialogs + "askdirectory", return_value="") as ask:
                window.browse_mk()
            self.assertIn("stand-in-branch (not merged yet)", ask.call_args.kwargs["title"])
            with mock.patch(dialogs + "askdirectory", return_value=str(extractor)):
                window.browse_mk()                      # a folder that is not the extractor is explained
            self.assertIn("not mk-dos-archive", window.report.get("1.0", "end"))
            (extractor / "export.js").touch()
            with mock.patch(dialogs + "askdirectory", return_value=str(extractor)):
                window.browse_mk()
            self.wait(lambda: not window.busy)
        self.assertIn("finished catalogue", window.report.get("1.0", "end"))
        self.assertEqual(self.workbench.preferences.data[bridge_link.MK_EXTRACTOR], str(extractor))
        with mock.patch(dialogs + "askdirectory", return_value=str(self.bundles.parent)):
            with mock.patch.object(window, "load_mk") as load:
                window.browse_mk_folder()
        load.assert_called_once_with(str(self.bundles.parent))
        self.workbench.errors.clear()
        window.start(self.folder / "settings")
        self.wait(lambda: not window.busy)
        self.assertIn("No bundles in", window.report.get("1.0", "end"))
        self.assertEqual(len(self.workbench.errors), 1)
        window.start(self.bundles)
        window.top.destroy()                    # closing the window does not lose the load in progress
        self.wait(lambda: not window.busy)
        self.assertEqual(len(self.workbench.errors), 1)
        newer = make_export(self.workbench.preferences.path.parent / "bridge" / "roms" / "newer")
        window = workbench_bridge.open_window(self.workbench)
        for bundles in (newer, self.bundles):   # one library per game: each load replaces the one before
            window.start(bundles)
            self.wait(lambda: not window.busy)
            self.assertEqual(len(self.workbench.editions), 1)
            self.assertEqual(len(self.workbench.preferences.data["libraries"]), 1)
        self.assertIn("Replaced 1 older library", window.report.get("1.0", "end"))
        self.assertFalse(newer.parent.exists())         # generated by the bridge, and nothing uses it now
        self.assertTrue(self.bundles.is_dir())          # an export outside roms is never deleted

    def restart(self, preferences):
        from scummbucket.workbench import Workbench

        self.workbench.close()
        self.root = tk.Tk()
        self.root.withdraw()
        with mock.patch.object(tk.Tk, "state", lambda *args: "normal"):
            self.workbench = Workbench(self.root, preferences)
        self.wait(lambda: self.workbench.restore_future is None)
        return self.workbench

    def test_a_start_keeps_one_library_per_game_and_the_next_load_deletes_the_rest(self):
        from scummbucket import workbench_bridge
        from scummbucket.workbench_assets import Preferences

        output = self.workbench.preferences.path.parent / "bridge"
        bridge_link.load(self.workbench, self.bridge)
        made = {}
        for age, name in enumerate(("broken", "newest", "older", "in-scene")):
            made[name] = bridge_link.load_export(make_export(output / name), output).catalogue.resolve()
            stamp = time.time() - 100 * (age + 1)
            os.utime(made[name], (stamp, stamp))
        document = json.loads(made["broken"].read_text())
        document["assets"][0]["media"] = [{"role": "room_layer", "path": "gone.png", "sha256": "0" * 64}]
        made["broken"].write_text(json.dumps(document))     # the newest on disk, but it cannot be opened
        scene = self.folder / "one.scummscene"
        scene.write_text(json.dumps({"library": {"path": str(made["in-scene"])}, "sources": {}}))
        rows = {str(path): {"path": str(path), "edition": "test", "origin": "portable"} for path in made.values()}
        self.workbench.preferences.save(dict(self.workbench.preferences.data, libraries=rows, recent_projects=[str(scene)],
                                             active_library=""))
        workbench = self.restart(Preferences(self.workbench.preferences.path))
        self.assertEqual(set(workbench.paths.values()), {made["newest"], made["in-scene"]})
        self.assertEqual(workbench.errors, [])
        self.assertEqual(set(workbench.preferences.data["libraries"]), {str(made["newest"]), str(made["in-scene"])})
        self.assertEqual(set(workbench.preferences.data[bridge_link.REPLACED]), {str(made["broken"]), str(made["older"])})
        self.assertTrue(all(path.is_file() for path in made.values()))      # a start deletes nothing
        window = workbench_bridge.open_window(workbench)
        window.start(self.bundles)
        self.wait(lambda: not window.busy)
        self.assertIn("Replaced 3 older libraries", window.report.get("1.0", "end"))
        self.assertEqual({name for name, path in made.items() if path.is_file()}, {"in-scene"})
        self.assertTrue(all((output / name / "bundles").is_dir() for name in made))
        self.assertEqual(workbench.preferences.data[bridge_link.REPLACED], {})


if __name__ == "__main__":
    unittest.main()
