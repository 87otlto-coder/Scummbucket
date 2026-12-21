"""Opt-in plugin loader and animated ``bundle_`` layer roles (synthetic data only; no game files)."""
import hashlib
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from scummbucket.asset_library import AssetId, AssetLibrary
from scummbucket.compiled_scene import Sequence
from scummbucket.workbench_plugins import load_plugins
from scummbucket.workbench_sources import SourceLibrary, layer_options

ROM = "ab" * 32
SOURCES = [{"label": "synthetic", "size": 1, "sha256": ROM}]


def scene_zip(path, *, entities=1, provenance=None):
    members = {}

    def ref(payload):
        digest = hashlib.sha256(payload).hexdigest()
        members[f"data/{digest}"] = payload
        return {"path": f"data/{digest}", "sha256": digest}

    def png(color):
        buffer = BytesIO()
        Image.new("RGBA", (4, 4), color).save(buffer, "PNG")
        return ref(buffer.getvalue())

    spec = {"version": 5, "duration_ms": 300, "size": [4, 4], "camera": [0, 0],
            "source": {"archive": SOURCES, "room_id": 1, "room_sha256": ROM}, "palettes": {},
            "background": png((0, 0, 0, 255)), "occlusion_masks": {}, "motion": {},
            "sequences": {"s": {"provenance": provenance or {"kind": "animbundle", "bundle_id": "t"},
                                "frames": [{**png((255, 0, 0, 255)), "offset": [0, 0], "duration_ms": 50},
                                           {**png((0, 255, 0, 255)), "offset": [0, 0], "duration_ms": 83},
                                           {**png((0, 0, 255, 255)), "offset": [0, 0], "duration_ms": 70}],
                                "loop_start_ms": 50}},
            "entities": [{"id": f"e{n}", "states": [{"at_ms": 0, "sequence": "s", "position": [0, 0]}]}
                         for n in range(entities)]}
    with ZipFile(path, "w") as archive:
        archive.writestr("scene.json", json.dumps(spec))
        for name, payload in members.items():
            archive.writestr(name, payload)


def library(folder, **options):
    folder = Path(folder)
    scene_zip(folder / "demo.zip", **options)
    digest = hashlib.sha256((folder / "demo.zip").read_bytes()).hexdigest()
    catalogue = {"schema": "mi2-asset-catalogue/1", "game": "bridge-test", "edition": "synthetic",
                 "sources": SOURCES, "coverage": {},
                 "assets": [{"key": "object:1:7", "kind": "object", "references": ["room:1"],
                             "metadata": {"id": 7, "room": 1},
                             "media": [{"role": "bundle_demo", "path": "demo.zip", "sha256": digest}]},
                            {"key": "room:1", "kind": "room", "references": [],
                             "metadata": {"id": 1, "source_sha256": ROM}}]}
    path = folder / "catalogue.json"
    path.write_text(json.dumps(catalogue))
    assets = AssetLibrary()
    identity = assets.register(path, edition="synthetic", verify=True)
    return SourceLibrary(path, assets, identity), AssetId(*identity, "object:1:7")


class BundleRoleTests(unittest.TestCase):
    def test_bundle_role_is_a_layer_option_and_keeps_timing_and_loop(self):
        with tempfile.TemporaryDirectory() as directory:
            source, asset = library(directory)
            self.assertIn("bundle_demo", [role for _, role in layer_options(source.record(asset))])
            sequence, origin = source.selection(asset, "bundle_demo")
            self.assertIsInstance(sequence, Sequence)
            self.assertEqual(sequence.ends, (50, 133, 203))
            self.assertEqual(sequence.loop_start_ms, 50)
            self.assertEqual(sequence.sample(204, True).end_ms, 133)          # wraps to the loop start, not frame 0
            self.assertEqual(origin["selection"]["bundle_id"], "t")
            self.assertEqual(origin["role"], "bundle_demo")

    def test_two_entity_package_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            source, asset = library(directory, entities=2)
            with self.assertRaisesRegex(ValueError, "one-entity"):
                source.selection(asset, "bundle_demo")


class PluginLoaderTests(unittest.TestCase):
    class Host:
        def __init__(self):
            self.plugin_commands = []

    def test_empty_or_missing_setting_changes_nothing(self):
        host = self.Host()
        self.assertEqual(load_plugins(host, []), [])
        self.assertEqual(host.plugin_commands, [])

    def test_good_plugin_registers_and_bad_ones_are_reported_not_fatal(self):
        with tempfile.TemporaryDirectory() as directory:
            good, broken, no_register = (Path(directory) / n for n in ("good.py", "broken.py", "bare.py"))
            good.write_text("def register(w):\n    w.plugin_commands.append(('Hello', lambda: None))\n")
            broken.write_text("def register(w):\n    raise RuntimeError('boom')\n")
            no_register.write_text("x = 1\n")
            host = self.Host()
            failures = load_plugins(host, [str(broken), str(Path(directory) / "gone.py"), str(no_register), str(good)])
            self.assertEqual([label for label, _ in host.plugin_commands], ["Hello"])
            self.assertEqual([Path(p).name for p, _ in failures], ["broken.py", "gone.py", "bare.py"])
            self.assertIn("boom", str(failures[0][1]))

    def test_setting_must_be_a_list(self):
        failures = load_plugins(self.Host(), "C:/x.py")
        self.assertEqual(len(failures), 1)


if __name__ == "__main__":
    unittest.main()


class OverlayHookTests(unittest.TestCase):
    def test_plugin_overlay_names_and_classifies_assets_while_a_library_is_prepared(self):
        from types import SimpleNamespace

        from scummbucket.workbench import Workbench

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalogue.json"
            path.write_text(json.dumps({
                "schema": "mi2-asset-catalogue/1", "game": "bridge-test", "edition": "synthetic", "sources": SOURCES,
                "coverage": {}, "assets": [{"key": "room:1", "kind": "room", "references": [],
                                            "metadata": {"id": 1, "source_sha256": ROM}},
                                           {"key": "object:1:7", "kind": "object", "references": ["room:1"],
                                            "metadata": {"id": 7, "room": 1}}]}))
            seen = []

            def provider(document, edition):
                seen.append((document["game"], edition))
                if document["game"] != "bridge-test":
                    return None
                return {"schema": "scummbucket-semantic-overlay/1", "assets": [
                    {"game": "bridge-test", "edition": edition, "key": "object:1:7", "classification": "creature",
                     "display_name": "Goomba", "tags": ["smb3"]}]}

            host = SimpleNamespace(music=SimpleNamespace(indexes={}), object_evidence=SimpleNamespace(document=lambda g, e: None),
                                   new_library=lambda extra: AssetLibrary(generated_overlays=extra), room_objects={},
                                   attach_registered_audio=lambda library: None, import_cache=Path(directory) / "cache",
                                   plugin_overlays=[provider])
            library, identity = Workbench.prepare_library(host, path, edition="synthetic")
            semantics = dict(library.query(*identity, kind="object"))
            record = next(iter(semantics.values()))["semantics"]
            self.assertEqual((record["display_name"], record["classification"]), ("Goomba", "creature"))
            self.assertEqual(seen, [("bridge-test", "synthetic")])
            host.plugin_overlays = []
            library, identity = Workbench.prepare_library(host, path, edition="synthetic")
            self.assertEqual(next(iter(library.query(*identity, kind="object")))[1]["semantics"]["classification"], "unclassified")


class BundleLabelTests(unittest.TestCase):
    def test_catalogue_labels_name_each_bundle_role(self):
        from scummbucket.workbench_assets import media_options
        record = {"kind": "object", "metadata": {"bundle_labels": {"bundle_a": "Sequence 1 of 2 · 1.75 s"}},
                  "media": [{"role": "bundle_a", "path": "a.zip"}, {"role": "bundle_b", "path": "b.zip"}]}
        labels = {role: label for label, role, _ in media_options(record)}
        self.assertEqual(labels["bundle_a"], "Bridge animation · Sequence 1 of 2 · 1.75 s")
        self.assertEqual(labels["bundle_b"], "Bridge animation · b")
