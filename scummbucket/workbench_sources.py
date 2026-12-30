"""Bind scene assets to immutable catalogue and media fingerprints."""

from dataclasses import dataclass, field, replace
from hashlib import sha256
from pathlib import Path

from .asset_media import digest_file
from .compiled_scene import CostumeSequence, Scene
from .workbench_costume_state import initial_player, recovery_options, with_tracks
from .mirror import mirrored
from .role_facing import about_pixel, drawn_role, is_mirrored
from .workbench_assets import BUNDLE_ROLE_PREFIX, DIRECTION, media_options
from .workbench_composition import HIDDEN_ROLE




def layer_options(record, annotation=None):
    kind = record["kind"]
    options = [(label, role) for label, role, suffix in media_options(record, annotation)
               if (kind == "costume" and DIRECTION.fullmatch(role)) or
               (kind == "object" and suffix == ".png" and role.startswith("im") and "_zp" not in role) or
               (kind == "object" and suffix == ".zip" and role.startswith(BUNDLE_ROLE_PREFIX))]
    if kind == "object" and options:
        options.append(("Hidden (state 0)", HIDDEN_ROLE))
    return options


@dataclass
class SourceLibrary:
    path: Path
    library: object
    identity: tuple
    digest: str = field(init=False)
    records: dict = field(init=False)
    sequences: dict = field(default_factory=dict, init=False)

    def __post_init__(self):
        self.path = Path(self.path).resolve()
        self.digest = self.library.catalogue_digest(*self.identity)
        if digest_file(self.path) != self.digest:
            raise ValueError(f"Catalogue changed after registration: {self.path}")
        self.records = dict(self.library.query(*self.identity))

    def descriptor(self):
        return {"game": self.identity[0], "edition": self.identity[1], "sha256": self.digest,
                "archives": self.library.archive_sources(*self.identity)}

    def project_ref(self):
        return {"path": str(self.path), **self.descriptor()}

    def record(self, asset):
        if asset not in self.records:
            raise ValueError(f"Missing {asset.game}/{asset.edition}/{asset.key} in {self.path}")
        return self.records[asset]

    def has_role(self, asset, role):
        return any(option == role for _, option in layer_options(self.record(asset)))

    def selection(self, asset, role):
        key = asset, role
        if key in self.sequences:
            return self.sequences[key]
        if not self.has_role(asset, role):
            raise ValueError(f"Missing supported selection {asset.game}/{asset.edition}/{asset.key} / {role}")
        record = self.record(asset)
        if role == HIDDEN_ROLE:
            from PIL import Image
            from .workbench_composition import still_sequence
            result = still_sequence(Image.new("RGBA", (1, 1))), {
                "asset": {"game": asset.game, "edition": asset.edition, "key": asset.key},
                "library": self.descriptor(), "role": role, "hidden": True}
            self.sequences[key] = result
            return result
        if is_mirrored(role):
            sequence, origin = self.selection(asset, drawn_role(role))
            result = mirrored(sequence, about_pixel(record, role)), {**origin, "role": role, "drawn_role": drawn_role(role), "mirrored": True}
            self.sequences[key] = result
            return result
        recovered = recovery_options(record).get(role)
        if recovered:
            donor_role = recovered.donor_role
            donor, origin = self.selection(asset, donor_role)
            if origin["resource_sha256"] != record["metadata"]["sha256"]:
                raise ValueError(f"Initialization resource fingerprint differs for {asset.key}")
            cue = {**origin["selection"], "animation": recovered.animation, "facing": recovered.facing,
                   "initialization": [{"animation": animation, "facing": recovered.facing, "ticks": ticks}
                                      for animation, ticks in recovered.steps],
                   "evidence": recovered.evidence}
            sequence, _ = with_tracks(donor, initial_player(donor, cue), recovered.facing)
            result = sequence, {**origin, "role": role, "donor_role": donor_role, "selection": cue}
            self.sequences[key] = result
            return result
        path = self.library.media_path(asset, role)
        media = next(ref for ref in record["media"] if ref["role"] == role)
        context = {"asset": {"game": asset.game, "edition": asset.edition, "key": asset.key},
                   "library": self.descriptor(), "role": role, "media_sha256": media["sha256"]}
        match = DIRECTION.fullmatch(role)
        if role.startswith(BUNDLE_ROLE_PREFIX):
            # Animated bridge asset: a one-entity compiled scene whose frame sequence keeps its timing and loop point.
            _, preview = self.library.open_scene_package(*self.identity, path)
            if len(preview.entities) != 1 or len(preview.entities[0][2]) != 1:
                raise ValueError(f"{asset.key} / {role} needs a standalone one-entity package")
            name, _, states = preview.entities[0]
            sequence = states[0][1]
            if isinstance(sequence, CostumeSequence):
                raise ValueError(f"{asset.key} / {role} must be a frame sequence, not a costume")
            provenance, = preview.track_provenance[name]
            if not provenance:
                raise ValueError(f"{asset.key} / {role} has no provenance")
            context["selection"] = provenance
            context["resource_sha256"] = media["sha256"]
            context["palette"] = {"context": record["metadata"].get("palette") or "colours baked into the bridge frames", "room": None}
        elif match:
            _, preview = self.library.open_scene_package(*self.identity, path)
            if len(preview.entities) != 1 or len(preview.entities[0][2]) != 1:
                raise ValueError(f"{asset.key} / {role} needs a standalone costume package")
            name, _, states = preview.entities[0]
            sequence = states[0][1]
            provenance, = preview.track_provenance[name]
            if not isinstance(sequence, CostumeSequence) or (f"costume:{provenance['costume_id']}",
                        provenance["animation"], sequence.facing) != (asset.key, int(match[1]), int(match[2])):
                raise ValueError(f"Costume provenance differs from {asset.key} / {role}")
            if (provenance.get("facing") != sequence.facing
                    or sha256(sequence.costume.data).hexdigest() != provenance["sha256"]):
                raise ValueError(f"Costume bytes or facing differ from {asset.key} / {role} provenance")
            if sequence.animated_palette:
                raise ValueError("A standalone costume must supply an independent source palette")
            context["selection"] = provenance
            context["resource_sha256"] = provenance["sha256"]
            context["palette"] = {"context": "source costume preview", "room": provenance.get("palette_room"),
                                  "sha256": sha256(sequence.palette).hexdigest()}
        else:
            from .workbench_composition import read_image, still_sequence
            metadata = record["metadata"]
            sequence = still_sequence(read_image(path))
            decoded_state = next((row for row in metadata.get("states", [])
                                  if row.get("tag", "").casefold() == role), None)
            context["resource"] = metadata.get("source") or decoded_state or metadata
            context["resource_sha256"] = context["resource"].get("sha256", media["sha256"])
            context["palette"] = {"context": metadata.get("palette") or "source room colours baked into decoded image",
                                  "room": metadata.get("room")}
        self.sequences[key] = sequence, context
        return self.sequences[key]


    def preview_selection(self, asset, role, *, palette_context=None, initialize_with=None):
        from PIL import Image
        from .costume_batch import preview_canvas

        sequence, origin = self.selection(asset, role)
        if initialize_with is not None:
            animation, ticks = initialize_with
            cue = {**origin["selection"], "initialization": [
                {"animation": animation, "facing": sequence.facing, "ticks": ticks}],
                "evidence": "Owner-authored preview initialization"}
            sequence, _ = with_tracks(sequence, initial_player(sequence, cue), sequence.facing)
            origin = {**origin, "selection": cue}
        if palette_context is not None:
            room, palette = palette_context
            sequence = replace(sequence, palette=palette)
            origin = {**origin, "palette": {"context": "owner-selected archive CLUT",
                                           "room": room, "sha256": sha256(palette).hexdigest()}}
        size, anchor = preview_canvas(sequence.costume, sequence.facing,
                                     [([], cursors, loop) for cursors, loop in sequence.tracks])
        state = (0,sequence,tuple(anchor),0,100,0,False,True,None,0)
        return Scene(Image.new("RGBA",size), (0,0), size, 6000, (("actor",(0,),(state,)),),
                     track_provenance={"actor":(origin,)})


def resolve_project_source(reference, identity, registered):
    game, edition = identity
    expected = reference["sha256"]
    if (reference.get("game", game), reference.get("edition", edition)) != identity:
        raise ValueError(f"Project source identity disagrees with its room or layer: expected {game}/{edition}")
    same_game = {candidate[1] for _, _, candidate in registered if candidate[0] == game}
    unavailable, problem = [], None
    for catalogue, library, candidate in registered:
        if candidate != identity or library.catalogue_digest(*identity) != expected:
            continue
        try:
            binding = SourceLibrary(catalogue, library, identity)
        except (OSError, ValueError) as exc:
            unavailable.append(str(catalogue))
            problem = exc
            continue
        if "archives" in reference and binding.descriptor()["archives"] != reference["archives"]:
            raise ValueError(f"Archive provenance changed for {catalogue}")
        return binding
    if unavailable:
        locations = ", ".join(unavailable)
        raise ValueError(f"Registered catalogue is unavailable or changed: {locations}. "
                         "Register the original or relocated copy and reopen the project.") from problem
    action = f"Register the matching catalogue for {game}/{edition} (SHA-256 {expected[:12]})."
    if edition in same_game:
        raise ValueError(f"Registered catalogue fingerprint differs from the project. {action}")
    if same_game:
        raise ValueError(f"Wrong project edition. Registered: {', '.join(sorted(same_game))}. {action}")
    raise ValueError(f"Project library is missing. {action} Saved location: {reference['path']}")


def verified_scene_sources(scene, registered):
    """Resolve each authored playback track against the registered library it names."""
    from .asset_library import AssetId

    bindings = {}
    for states in scene.track_provenance.values():
        for origin in states:
            if "library" not in origin:
                continue
            ref = origin["library"]
            checksum = ref["sha256"]
            binding = bindings.get(checksum)
            if binding is None:
                identity = ref["game"], ref["edition"]
                for path, library, candidate in registered:
                    if candidate != identity or library.catalogue_digest(*identity) != checksum:
                        continue
                    try:
                        binding = SourceLibrary(path, library, identity)
                    except (OSError, ValueError):
                        continue
                    break
                if binding is None or binding.descriptor() != ref:
                    raise ValueError(f"Missing or changed compiled scene library {identity[0]}/{identity[1]} ({checksum[:12]})")
                bindings[checksum] = binding
            _, expected = binding.selection(AssetId(**origin["asset"]), origin["role"])
            if expected != {key: value for key, value in origin.items() if key != "transition"}:
                raise ValueError(f"Compiled scene media provenance differs for {origin['asset']['key']}")
    return bindings
