"""Shared entry points for archive discovery and room background extraction."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from zipfile import BadZipFile

from .archive_v4 import V4Archive
from .font_decode import decode_font
from .inspector import chunks, inspect_archive
from .object_images import _decode_zplane
from .palette_probe import decode_room_background_indexed


@dataclass
class V5Archive:
    report: dict
    data: bytes | None
    game = "monkey2"
    edition = "dos-vga"

    @property
    def sources(self):
        return self.report["sources"]

    @property
    def rooms(self):
        return {row["id"]: row for row in self.report["resources"].get("rooms", [])}

    def fonts(self):
        rows = []
        for entry in self.report["directory_links"].get("entries", []):
            if entry["directory"] == "DCHR" and entry["status"] == "linked":
                offset, size = entry["source_offset"], entry["byte_length"]
                rows.append(dict(entry, offset=offset, size=size,
                                 sha256=sha256(self.data[offset:offset + size]).hexdigest()))
        return rows

    def font(self, entry):
        return decode_font(self.data[entry["offset"]:entry["offset"] + entry["size"]])

    def background(self, room):
        record = self.rooms[room]
        background = decode_room_background_indexed(self.data, room_offset=record["room_offset"],
                                                    room_length=record["room_size"], allow_transparency=True)
        im00 = background["source"]["im00_offset"]
        end = im00 + int.from_bytes(self.data[im00 + 4:im00 + 8], "big")
        background["masks"] = {
            plane.tag.lower(): _decode_zplane(self.data, plane, width=background["width"], height=background["height"])
            for plane in chunks(self.data, im00 + 8, end, "decoded MONKEY2.001") if plane.tag.startswith("ZP")
        }
        return background


def open_archive(path):
    """Open the matching adapter and preserve existing v5 inspection diagnostics."""
    path = Path(path)
    v4 = V4Archive.open(path)
    return v4 if v4 is not None else V5Archive(*inspect_archive(path))


def inspect_game(path):
    """Return an inspection report for the detected archive."""
    try:
        archive = open_archive(path)
    except (BadZipFile, OSError, ValueError) as exc:
        return {"status": "failed", "diagnostics": [
            {"severity": "error", "code": "ARCHIVE_OPEN_FAILED", "message": str(exc)}],
            "detected_game": None, "sources": []}
    if isinstance(archive, V5Archive):
        return archive.report
    inventory = archive.inventory()
    return {"status": "partial" if inventory["statuses"].get("unresolved") else "success",
            "detected_game": {"id": archive.game, "edition": archive.edition,
                              "format": "SCUMM v4", "language": "en", "platform": "dos"},
            "sources": archive.sources, "resources": inventory, "diagnostics": []}
