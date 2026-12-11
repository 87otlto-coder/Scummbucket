"""Seeded and continuous COST selections using the shared limb player."""

from dataclasses import dataclass, replace

from .costume_playback import CostumePlayback

LARGO_SHA256 = "057370672d6d7c4db00b6425219f80c3b7eeedff7592cb2380123050fd563a15"
LARGO_INITIALIZATION = "M4 Woodtick Largo retained-limb native trace and accepted panorama schedule"
MI1_INITIALIZATION = "C3 verified native limb initialization, MI1_C3_CHARACTER_RECIPE_SUMMARY.json"


@dataclass(frozen=True)
class InitializationRecipe:
    animation: int
    facing: int
    steps: tuple
    evidence: str

    @property
    def donor_role(self):
        return f"scene_costume_{self.steps[0][0]}_{self.facing}"

    @property
    def role(self):
        return f"scene_costume_{self.animation}_{self.facing}_initialized"


INITIALIZATIONS = {
    ("costume:16", LARGO_SHA256): (
        InitializationRecipe(4, 180, ((1, 8),), LARGO_INITIALIZATION),
        InitializationRecipe(5, 180, ((1, 8), (4, 24)), LARGO_INITIALIZATION),
    ),
    ("costume:1", "845ee38d9d396673dcbd5dc95343ced8046d3e7d12e63c85a99c6586eca9dd69"): (
        InitializationRecipe(4, 180, ((1, 0),), MI1_INITIALIZATION),),
    ("costume:21", "4936c20a4e2a82f5c25dfc2fd8e1ad004e1291cf9dfb266350b0f42c11d48d1a"): (
        InitializationRecipe(8, 0, ((1, 0),), MI1_INITIALIZATION),),
    ("costume:25", "368446449b747886bc322e238a1297a2072214158b9e169801dfecc461acf795"): (
        InitializationRecipe(4, 180, ((2, 0),), MI1_INITIALIZATION),),
    ("costume:44", "c19b1fb176eba99f2c5e1d548915b87b2513af591db41d12aac4bf8cad70eb1d"): (
        InitializationRecipe(4, 270, ((1, 0),), MI1_INITIALIZATION),),
    ("costume:45", "cf878d111bfa1dffa037a54b69741b531311db0051e194ca2cfc537328ae64a5"): (
        InitializationRecipe(4, 270, ((1, 0),), MI1_INITIALIZATION),),
}


def recovery_options(record):
    identity = record.get("key"), record.get("metadata", {}).get("sha256")
    recipes = INITIALIZATIONS.get(identity)
    if not recipes:
        return {}
    roles = {ref["role"] for ref in record.get("media", [])}
    return {recipe.role: recipe for recipe in recipes
            if recipe.donor_role in roles}


def cursor_tracks(player):
    return tuple(player.cursor_track(limb) for limb in range(16))


def with_tracks(sequence, player, facing):
    tracks = cursor_tracks(player)
    return replace(sequence, tracks=tuple((tuple(draw), loop) for _,draw,loop in tracks), facing=facing), tracks


def initial_player(sequence, cue):
    player = CostumePlayback(sequence.costume)
    for step in cue.get("initialization", []):
        player.select(step["animation"], step.get("facing", sequence.facing))
        player.seek_cursors(cursor_tracks(player), step["ticks"])
    player.select(cue["animation"], sequence.facing)
    return player


class CostumeTimeline:
    def __init__(self):
        self.player = None

    def select(self, sequence, provenance, time, phase):
        cue = provenance["selection"]
        animation, facing = cue["animation"], sequence.facing
        if self.player is None:
            self.player = initial_player(sequence, cue)
            self.tracks = cursor_tracks(self.player)
            result = sequence
        else:
            self.player.seek_cursors(self.tracks, (time - self.time + self.phase) // self.tick)
            previous = self.animation, self.facing
            if facing != self.facing:
                self.player.turn(facing)
            if animation != self.animation:
                self.player.select(animation, facing)
            result, self.tracks = with_tracks(sequence, self.player, facing)
            provenance = {**provenance, "transition": {
                "mode": "persistent authored costume state", "previous_animation": previous[0],
                "previous_facing": previous[1], "at_ms": time}}
            phase = 0
        self.time, self.phase, self.tick = time, phase, sequence.tick_ms
        self.animation, self.facing = animation, facing
        return result, provenance, phase
