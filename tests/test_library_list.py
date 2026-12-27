"""One entry per game: older libraries are set aside, stay available to scenes, and only generated files are deleted (synthetic)."""
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import time
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest import mock

from scummbucket import library_list
from scummbucket.asset_media import digest_file
from scummbucket.workbench_import import IMPORT_SCHEMA


class LibraryListTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name).resolve()
        self.settings = self.folder / "settings" / "workbench.json"
        self.cache = self.settings.parent / "game-libraries"

    def library(self, folder, number, *, game="monkey2", imported=True, age=0, schema=IMPORT_SCHEMA):
        folder.mkdir(parents=True)
        path = folder / "catalogue.json"
        path.write_text(json.dumps({"schema": "mi2-asset-catalogue/1", "game": game, "edition": "test", "coverage": {},
            "sources": [{"label": f"copy {number}", "size": 1, "sha256": "ab" * 32}], "assets": [
                {"key": "room:1", "kind": "room", "references": [], "media": [], "metadata": {"id": 1, "source_sha256": "ab" * 32}}]}))
        if imported:
            (folder / "game-import.json").write_text(json.dumps({"schema": schema, "source": f"copy {number}",
                "catalogue_sha256": sha256(path.read_bytes()).hexdigest()}))
        stamp = time.time() - age
        os.utime(path, (stamp, stamp))
        return path

    def row(self, path, origin="game-files"):
        return {"path": str(path), "edition": "test", "origin": origin}

    def start(self, rows, active="", **settings):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"No display: {exc}")
        self.root.withdraw()
        from scummbucket.workbench import Workbench
        from scummbucket.workbench_assets import Preferences

        self.settings.parent.mkdir(exist_ok=True)
        self.settings.write_text(json.dumps({"version": 1, "annotations": {}, "libraries": {row["path"]: row for row in rows},
                                             "active_library": str(active), **settings}))
        with mock.patch.object(tk.Tk, "state", lambda *args: "normal"):
            self.workbench = Workbench(self.root, Preferences(self.settings))
        self.addCleanup(lambda: self.workbench.close())
        self.wait(lambda: self.workbench.restore_future is None)
        return self.workbench

    def wait(self, ready):
        end = time.monotonic() + 20
        while not ready():
            self.assertLess(time.monotonic(), end, "timed out")
            self.root.update()
            time.sleep(0.01)

    def import_as(self, path):
        """Import game files; the import itself is a stand-in that returns ``path``."""
        receipt = {"reused": False, "asset_count": 1, "references": 0, "source": "files", "decode_failures": 0,
                   "unavailable_costume_selections": 0}
        with mock.patch("scummbucket.workbench.build_import", return_value=(path, receipt)):
            self.workbench.import_game("files")
            self.wait(lambda: str(self.workbench.import_button.cget("state")) == "normal")

    def test_game_files_come_first_then_the_last_used_then_the_newest(self):
        made = [self.library(self.cache / name, name, age=age) for name, age in (("old", 30), ("active", 20), ("new", 10))]
        package = self.library(self.folder / "package", "package", imported=False)
        rows = [self.row(package, "portable"), *map(self.row, made), self.row(self.folder / "gone.json")]
        groups = library_list.saved_groups(rows, str(made[1]))
        self.assertEqual([Path(row["path"]).parent.name for row in groups["monkey2", "test"]], ["active", "new", "old", "package"])
        self.assertEqual(list(groups), [("monkey2", "test")])

    def test_a_start_lists_each_game_once_deletes_nothing_and_keeps_the_choice(self):
        active, newer = (self.library(self.cache / name, name, age=age) for name, age in (("active", 20), ("newer", 10)))
        other = self.library(self.cache / "mi1", "mi1", game="monkey")
        package = self.library(self.folder / "package", "package", imported=False)
        workbench = self.start([self.row(other), self.row(newer), self.row(package, "portable"), self.row(active)], package)
        self.assertEqual(workbench.errors, [])
        self.assertEqual(len(workbench.editions), 2)
        self.assertEqual(set(workbench.paths.values()), {newer, other})
        self.assertEqual(workbench.paths[workbench.game.get()], newer)      # still Monkey Island 2, now from game files
        saved = json.loads(self.settings.read_text())
        self.assertEqual(set(saved["libraries"]), {str(newer), str(other)})
        self.assertEqual(set(saved[library_list.SET_ASIDE]), {str(active), str(package)})
        self.assertTrue(all(path.is_file() for path in (active, newer, other, package)))

    def test_only_the_library_that_stays_is_rebuilt_and_the_old_one_is_remembered(self):
        first = self.library(self.cache / "first", "first", schema="scummbucket-game-import/1", age=5)
        second = self.library(self.cache / "second", "second", schema="scummbucket-game-import/1", age=50)
        rebuilt = self.library(self.cache / "rebuilt", "rebuilt")
        with mock.patch("scummbucket.workbench.build_import", return_value=(rebuilt, {"source": "files"})) as build:
            workbench = self.start([self.row(first), self.row(second)])
        build.assert_called_once()
        self.assertEqual(list(workbench.paths.values()), [rebuilt])
        self.assertEqual(set(workbench.preferences.data[library_list.SET_ASIDE]), {str(first), str(second)})

    def test_when_the_best_one_is_damaged_the_next_opens(self):
        broken, good = (self.library(self.cache / name, name, age=age) for name, age in (("broken", 1), ("good", 9)))
        broken.write_text(broken.read_text() + " ")
        workbench = self.start([self.row(broken), self.row(good)])
        self.assertEqual((list(workbench.paths.values()), workbench.errors), ([good], []))

    def test_an_import_replaces_the_entry_and_deletes_only_generated_files_no_scene_uses(self):
        old, recent, beside = (self.library(self.cache / name, name, age=9) for name in ("old", "recent", "beside"))
        package = self.library(self.folder / "package", "package", imported=False)
        other = self.library(self.cache / "mi1", "mi1", game="monkey")
        scenes = self.folder / "scenes"
        scenes.mkdir()
        for name, path in (("recent", recent), ("beside", beside)):         # "beside" is not in the recent list
            (scenes / f"{name}.scummscene").write_text(json.dumps({"library": {"path": str(path), "sha256": "x"}, "sources": {}}))
        workbench = self.start([self.row(path) for path in (old, recent, beside, other)] + [self.row(package, "portable")], old,
                               recent_projects=[str(scenes / "recent.scummscene")])
        new = self.library(self.cache / "new", "new")
        self.import_as(new)
        self.assertEqual(workbench.errors, [])
        self.assertEqual(set(workbench.paths.values()), {new, other})
        self.assertEqual(workbench.paths[workbench.game.get()], new)
        self.assertEqual(workbench.game.get(), "Monkey Island 2 / test · Game files")       # no "(2)"
        self.assertFalse(old.parent.exists())
        self.assertTrue(all(path.is_file() for path in (recent, beside, package, other, new)))
        self.assertEqual(set(workbench.preferences.data[library_list.SET_ASIDE]), {str(recent), str(beside), str(package)})

    def test_registering_a_package_replaces_the_entry_and_deletes_nothing(self):
        old = self.library(self.cache / "old", "old")
        workbench = self.start([self.row(old)])
        package = self.library(self.folder / "package", "package", imported=False)
        with mock.patch("scummbucket.workbench.filedialog.askopenfilename", return_value=str(package)):
            workbench.register_portable()
        self.wait(lambda: package in workbench.paths.values())
        self.assertEqual((list(workbench.paths.values()), old.is_file()), ([package], True))
        self.import_as(old)                                     # and back again: it leaves the set-aside list
        self.assertEqual(list(workbench.paths.values()), [old])
        self.assertEqual(set(workbench.preferences.data[library_list.SET_ASIDE]), {str(package)})

    def test_a_scene_finds_its_set_aside_library_by_fingerprint(self):
        old, new = (self.library(self.cache / name, name, age=age) for name, age in (("old", 9), ("new", 1)))
        workbench = self.start([self.row(old), self.row(new)])
        registered = workbench.registered_sources()
        wanted = {"path": "moved elsewhere", "sha256": digest_file(old)}
        found = library_list.with_set_aside(workbench, registered, [wanted, wanted, {"sha256": digest_file(new)}, {"sha256": "0" * 64}])
        self.assertEqual([(path, identity) for path, _, identity in found], [(new, ("monkey2", "test")), (old, ("monkey2", "test"))])
        self.assertEqual(len(workbench.registered_sources()), 1)            # it does not come back to the list

    def test_references_come_from_projects_and_compiled_scenes(self):
        library = {"path": "a", "sha256": "1"}
        self.assertEqual(library_list.project_references({"library": library, "sources": {"x": {"kind": "font"}}}), [library])
        scene = SimpleNamespace(track_provenance={"actor": ({"library": library}, {"asset": {}})})
        self.assertEqual(library_list.scene_references(scene), [library])


if __name__ == "__main__":
    unittest.main()
