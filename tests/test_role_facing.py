"""One stored animation shown facing either side (synthetic data only; no game files)."""
import hashlib
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from scummbucket import layer_assets
from scummbucket.asset_library import AssetId, AssetLibrary
from scummbucket.compiled_scene import Scene
from scummbucket.role_facing import drawn_role, facing_of, role_at
from scummbucket.workbench_assets import list_key, media_options, open_preview
from scummbucket.workbench_composition import Composition, Layer, Waypoint
from scummbucket.workbench_sources import SourceLibrary, layer_options

ROM = "ab" * 32
SOURCES = [{"label": "synthetic", "size": 1, "sha256": ROM}]
RED, GREEN, BLUE = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)


def picture(left, right):
    image = Image.new("RGBA", (4, 2), left)
    image.paste(right, (2, 0, 4, 2))
    return image


def write_scene(path, frames):
    """One entity standing at x=5 in a 12 pixel wide preview; every frame reaches from 1 left to 3 right of it."""
    members = {}

    def png(image):
        buffer = BytesIO()
        image.save(buffer, "PNG")
        digest = hashlib.sha256(buffer.getvalue()).hexdigest()
        members[f"data/{digest}"] = buffer.getvalue()
        return {"path": f"data/{digest}", "sha256": digest}

    spec = {"version": 5, "duration_ms": 200, "size": [12, 4], "camera": [0, 0],
            "source": {"archive": SOURCES, "room_id": 1, "room_sha256": ROM}, "palettes": {},
            "background": png(Image.new("RGBA", (12, 4), (0, 0, 0, 0))), "occlusion_masks": {}, "motion": {},
            "sequences": {"s": {"provenance": {"kind": "animbundle", "bundle_id": path.stem}, "loop_start_ms": 0,
                                "frames": [{**png(frame), "offset": [-1, 0], "duration_ms": 100} for frame in frames]}},
            "entities": [{"id": "e", "states": [{"at_ms": 0, "sequence": "s", "position": [5, 1]}]}]}
    with ZipFile(path, "w") as archive:
        archive.writestr("scene.json", json.dumps(spec))
        for name, payload in members.items():
            archive.writestr(name, payload)


def library(folder):
    folder = Path(folder)
    media = []
    for name, frames in (("walk", (picture(RED, GREEN), picture(BLUE, GREEN))), ("wave", (picture(GREEN, RED),)),
                         ("spark", (picture(BLUE, BLUE),))):
        write_scene(folder / f"{name}.zip", frames)
        media.append({"role": f"bundle_{name}", "path": f"{name}.zip",
                      "sha256": hashlib.sha256((folder / f"{name}.zip").read_bytes()).hexdigest()})
    catalogue = {"schema": "mi2-asset-catalogue/1", "game": "bridge-test", "edition": "synthetic", "sources": SOURCES,
                 "coverage": {}, "assets": [
                     {"key": "object:1:7", "kind": "object", "references": ["room:1"], "media": media,
                      "metadata": {"id": 7, "room": 1, "bundle_labels": {"bundle_walk": "Walk", "bundle_wave": "Wave"},
                                   "bundle_facings": {"bundle_walk": {"facing": 90},
                                                      "bundle_wave": {"facing": 270, "origin": "pixel"}},
                                   "bundle_next": {"bundle_walk": "bundle_wave", "bundle_wave": "bundle_gone"}}},
                     {"key": "room:1", "kind": "room", "references": [], "metadata": {"id": 1, "source_sha256": ROM}}]}
    path = folder / "catalogue.json"
    path.write_text(json.dumps(catalogue))
    assets = AssetLibrary()
    identity = assets.register(path, edition="synthetic", verify=True)
    return SourceLibrary(path, assets, identity), AssetId(*identity, "object:1:7")


class RoleFacingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source, self.asset = library(folder.name)
        self.record = self.source.record(self.asset)
        self.options = layer_options(self.record)
        self.has = lambda role: self.source.has_role(self.asset, role)

    def composition(self, points, **layer):
        base = Scene(Image.new("RGBA", (40, 8), (0, 0, 0, 255)), (0, 0), (40, 8), 1000, ())
        model = Composition(AssetId("bridge-test", "synthetic", "room:1"), base, 1000,
                            layers={"a": Layer("a", self.asset, points, **layer)})
        return model.compile(None, None, bind_layer=lambda layer: self.source)

    def test_views_and_labels(self):
        labels = {role: label for label, role, _ in media_options(self.record)}
        self.assertEqual(set(labels), {"bundle_walk", "bundle_walk@270", "bundle_wave", "bundle_wave@90", "bundle_spark"})
        self.assertIn("facing right", labels["bundle_walk"])
        self.assertIn("facing left (mirrored)", labels["bundle_walk@270"])
        self.assertNotIn("facing", labels["bundle_spark"])
        self.assertEqual(drawn_role(self.options[0][1]), self.options[0][1])      # a drawn view is offered first
        self.assertEqual((facing_of("bundle_walk", self.has), facing_of("bundle_wave", self.has)), (90, 270))
        self.assertIsNone(facing_of("bundle_spark", self.has))
        self.assertEqual(role_at("bundle_walk@270", 90, self.has), "bundle_walk")
        self.assertEqual(role_at("bundle_wave", 90, self.has), "bundle_wave@90")
        self.assertIsNone(role_at("bundle_walk", 180, self.has))

    def test_bad_facing_metadata_offers_no_extra_view(self):
        for value in (None, 90, {"bundle_walk": 90}, {"bundle_walk": {"facing": 180}}, {"bundle_walk": {"facing": True}}):
            record = dict(self.record, metadata=dict(self.record["metadata"], bundle_facings=value))
            self.assertEqual(len(layer_options(record)), 4)       # three animations and Hidden

    def test_mirrored_view_shares_the_frames_timing_and_origin(self):
        drawn, origin = self.source.selection(self.asset, "bundle_walk")
        turned, turned_origin = self.source.selection(self.asset, "bundle_walk@270")
        self.assertEqual((turned.ends, turned.loop_start_ms), (drawn.ends, drawn.loop_start_ms))
        self.assertEqual([f.offset for f in drawn.frames], [(-1, 0)] * 2)
        self.assertEqual([f.offset for f in turned.frames], [(-3, 0)] * 2)      # same origin, other side
        self.assertEqual(turned.frames[0].image.getpixel((0, 0)), GREEN)
        self.assertEqual(turned_origin["media_sha256"], origin["media_sha256"])
        self.assertEqual((turned_origin["role"], turned_origin["drawn_role"], turned_origin["mirrored"]),
                         ("bundle_walk@270", "bundle_walk", True))
        self.assertNotIn("mirrored", origin)

    def test_explore_preview_is_mirrored_inside_the_same_canvas(self):
        _, drawn = open_preview(self.source.library, self.asset, "bundle_walk")
        _, turned = open_preview(self.source.library, self.asset, "bundle_walk@270")
        self.assertEqual(turned.size, drawn.size)
        for time in (0, 150):
            self.assertEqual(turned.frame_at(time).tobytes(),
                             drawn.frame_at(time).transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())
        _, drawn = open_preview(self.source.library, self.asset, "bundle_wave")
        _, turned = open_preview(self.source.library, self.asset, "bundle_wave@90")
        self.assertEqual(turned.frame_at(0).tobytes(), drawn.frame_at(0).transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())

    def test_a_pixel_origin_keeps_its_column(self):
        # The frame reaches from 1 left of the origin pixel to 2 right of it, so the mirror image reaches from 2 left to 1 right.
        self.assertEqual(self.source.selection(self.asset, "bundle_wave@90")[0].frames[0].offset, (-2, 0))

    def test_create_lists_one_animation_with_two_sides(self):
        choices = layer_assets.animation_choices(self.options)
        walk = next(roles for label, roles in choices if "Walk" in label)
        self.assertEqual(walk, {90: "bundle_walk", 270: "bundle_walk@270"})
        self.assertEqual(len(choices), 4)
        self.assertNotIn("facing", " ".join(label for label, _ in choices))
        self.assertEqual(layer_assets.facings(self.options, "bundle_wave@90"), [90, 270])
        self.assertEqual(layer_assets.facings(self.options, "bundle_spark"), [])
        self.assertEqual(layer_assets.step_role(self.options, "bundle_walk", 1, "facing"), "bundle_walk@270")
        # The next animation keeps the side, although Wave was drawn facing the other way.
        self.assertEqual(layer_assets.step_role(self.options, "bundle_walk@270", 1), "bundle_wave")
        self.assertEqual(layer_assets.step_role(self.options, "bundle_walk", 1), "bundle_wave@90")
        self.assertEqual(layer_assets.step_role(self.options, "bundle_wave@90", 1), "bundle_spark")

    def test_recommended_next_animation_keeps_the_side(self):
        follow = lambda role: layer_assets.follow_up(self.record, self.options, role)
        self.assertEqual((follow("bundle_walk"), follow("bundle_walk@270")), ("bundle_wave@90", "bundle_wave"))
        self.assertIsNone(follow("bundle_wave"), "a role the asset does not have is ignored")
        self.assertIsNone(follow("bundle_spark"))

    def test_the_animation_after_one_that_moves_its_origin_starts_from_there(self):
        record = {**self.record, "metadata": {**self.record["metadata"], "bundle_shift": {"bundle_walk": [12, -2], "bundle_wave": "far"}}}
        shift = lambda role, *more: layer_assets.follow_up_shift(record, role, *more)
        self.assertEqual((shift("bundle_walk"), shift("bundle_walk@270"), shift("bundle_walk", 50, True)), ((12, -2), (-12, -2), (-6, -1)))
        self.assertEqual((shift("bundle_wave"), layer_assets.follow_up_shift(self.record, "bundle_walk")), ((0, 0), (0, 0)))

    def test_animations_keep_the_order_of_the_producer_when_it_gives_one(self):
        ordered = {**self.record, "metadata": {**self.record["metadata"], "bundle_order": ["bundle_wave", "bundle_walk"]}}
        roles = lambda record: [role for _, role, _ in media_options(record) if role in ("bundle_walk", "bundle_wave")]
        self.assertEqual((roles(self.record), roles(ordered)), (["bundle_walk", "bundle_wave"], ["bundle_wave", "bundle_walk"]))

    def test_catalogue_headings_short_names_and_actions(self):
        meta = {**self.record["metadata"], "bundle_groups": [{"name": "Move", "roles": ["bundle_walk", "bundle_gone"]}, {"name": "Greet", "roles": ["bundle_wave"]}, "bad"],
                "bundle_titles": {"bundle_walk": "Walk"}, "bundle_loops": ["bundle_walk"], "bundle_actions": {"Walking": "bundle_walk", "Idle": "bundle_gone"}}
        record = {**self.record, "metadata": meta}
        rows = layer_assets.phases(record, self.options)
        self.assertEqual([name for name, _ in rows], ["Move", "Greet", "Other"])
        self.assertEqual({role for _, role in rows[0][1]}, {"bundle_walk", "bundle_walk@270"})
        self.assertEqual(sorted(item for _, own in rows for item in own), sorted(self.options))
        self.assertEqual(layer_assets.phases(self.record, self.options), [])
        full = {**record, "metadata": {**meta, "bundle_groups": [{"name": "All", "roles": ["bundle_walk", "bundle_wave"]}, {"name": "Rest", "roles": sorted({role for _, role in self.options} - {"bundle_walk", "bundle_wave", layer_assets.HIDDEN_ROLE})}]}}
        names = [name for name, _ in layer_assets.phases(full, dict.fromkeys([*self.options, ("Hidden (state 0)", layer_assets.HIDDEN_ROLE)]))]
        self.assertEqual(names[-1], "Hide")
        self.assertEqual((layer_assets.short_label(record, "long", "bundle_walk@270"), layer_assets.short_label(record, "long", "bundle_wave")), ("Walk  ↻", "long"))
        self.assertEqual((layer_assets.action(record, self.options, "bundle_wave", "Walking"), layer_assets.action(record, self.options, "bundle_wave", "Idle")),
                         ("bundle_walk@270", None))

    def test_assets_follow_the_producers_order(self):
        key = lambda name, order: list_key(AssetId("g", "e", name), {"metadata": {"list_order": order}})
        self.assertLess(key("object:1:9", 1), key("object:1:2", 5))
        self.assertLess(key("object:1:2", None), key("object:1:10", None))
        self.assertLess(key("object:1:9", 7), key("object:1:1", None))

    def test_the_animation_after_a_turn_faces_the_other_side(self):
        record = {**self.record, "metadata": {**self.record["metadata"], "bundle_turns": ["bundle_walk"]}}
        follow = lambda role: layer_assets.follow_up(record, self.options, role)
        self.assertEqual((follow("bundle_walk"), follow("bundle_walk@270")), ("bundle_wave", "bundle_wave@90"))

    def test_layer_can_turn_to_its_travel_direction(self):
        points = [Waypoint(0, (5, 2), "bundle_walk"), Waypoint(500, (25, 2), "bundle_walk"), Waypoint(1000, (5, 2), "bundle_walk")]
        scene = self.composition(points, auto_face=True)
        self.assertEqual([o["role"] for o in scene.track_provenance["a"]], ["bundle_walk", "bundle_walk@270", "bundle_walk"])
        still = self.composition(points)
        self.assertEqual([o["role"] for o in still.track_provenance["a"]], ["bundle_walk"])

    def test_turning_keeps_the_position_and_does_not_restart_the_animation(self):
        turned = self.composition([Waypoint(0, (20, 2), "bundle_walk"), Waypoint(150, (20, 2), "bundle_walk@270")])
        plain = self.composition([Waypoint(0, (20, 2), "bundle_walk")])
        for time in (160, 220, 310):
            strip = plain.frame_at(time).crop((14, 0, 26, 8))
            self.assertEqual(turned.frame_at(time).crop((14, 0, 26, 8)).tobytes(),
                             strip.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())


if __name__ == "__main__":
    unittest.main()
