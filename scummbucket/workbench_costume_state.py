"""Seeded and continuous COST selections using the shared limb player."""

from dataclasses import replace

from .costume_playback import CostumePlayback

LARGO_SHA256 = "057370672d6d7c4db00b6425219f80c3b7eeedff7592cb2380123050fd563a15"
RECOVERY = {
    "scene_costume_4_180_initialized": ("scene_costume_1_180", 4, 180),
    "scene_costume_5_180_initialized": ("scene_costume_1_180", 5, 180),
}


def recovery_options(record):
    if record.get("key") != "costume:16" or record.get("metadata", {}).get("sha256") != LARGO_SHA256:
        return {}
    roles = {ref["role"] for ref in record.get("media", [])}
    return {role: row for role, row in RECOVERY.items() if row[0] in roles}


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
