"""Archive adapter for the verified English DOS VGA floppy release of MI1."""

from collections import Counter
from hashlib import md5, sha256
from pathlib import Path
import re
import struct
from zipfile import ZipFile, is_zipfile

from .font_decode import decode_v4_font
from .inspector import Chunk, XOR_KEY
from .object_images import ImageDecodeError, decode_mask_strip, decode_strip, encode_png

INDEX_MD5 = "15e03ffbfeddb9c2aebc13dcb2a4a8f4"
MEMBER = re.compile(r"(?:000|90[0-4])\.LFL|DISK\d{2}\.LEC", re.I)
DIRECTORIES = {"0R": ("room", "RO"), "0S": ("script", "SC"),
               "0N": ("sound", "SO"), "0C": ("costume", "CO")}


def read_members(path):
    if path.is_dir():
        entries = [(entry.name, entry) for entry in path.iterdir() if entry.is_file()]
        return collect_members(entries, lambda entry: entry.read_bytes())
    if is_zipfile(path):
        with ZipFile(path) as archive:
            entries = [(item.filename, item) for item in archive.infolist() if not item.is_dir()]
            return collect_members(entries, archive.read)
    if path.name.upper() == "000.LFL":
        return read_members(path.parent)
    return {}


def collect_members(entries, read):
    indexes = [name for name, _ in entries if Path(name).name.upper() == "000.LFL"]
    if not indexes:
        return {}
    if len(indexes) != 1:
        raise ValueError("Expected one 000.LFL index")
    parent = Path(indexes[0]).parent
    members = {}
    for name, entry in entries:
        member = Path(name)
        if member.parent != parent or not MEMBER.fullmatch(member.name):
            continue
        key = member.name.upper()
        if key in members:
            raise ValueError(f"Duplicate archive member {key}")
        size = entry.stat().st_size if isinstance(entry, Path) else entry.file_size
        limit = 16 * 1024 * 1024 if key.endswith(".LEC") else 65536
        if not 0 < size <= limit:
            raise ValueError(f"Unexpected member size for {key}: {size}")
        members[key] = name, read(entry)
    return members


def chunk_at(data, start, limit):
    if not 0 <= start <= limit - 6 or limit > len(data):
        raise ValueError(f"Missing v4 chunk header at {start}")
    length, tag = struct.unpack_from("<I2s", data, start)
    if length < 6 or start + length > limit:
        raise ValueError(f"Invalid v4 chunk length {length} at {start}")
    return Chunk(tag.decode("ascii"), start, length)


def chunks(data, start, limit):
    while start < limit:
        chunk = chunk_at(data, start, limit)
        yield chunk
        start = chunk.end


def directory(data, chunk):
    payload = data[chunk.offset + 6:chunk.end]
    if len(payload) < 2 or len(payload) != 2 + 5 * int.from_bytes(payload[:2], "little"):
        raise ValueError(f"Invalid {chunk.tag} directory length")
    return list(struct.iter_unpack("<BI", payload[2:]))


class V4Archive:
    game = "monkey"
    edition = "dos-vga-floppy"

    @classmethod
    def open(cls, path):
        members = read_members(Path(path))
        return cls(members) if members else None

    def __init__(self, members):
        index = members["000.LFL"][1]
        if len(index) != 8357 or md5(index, usedforsecurity=False).hexdigest() != INDEX_MD5:
            raise ValueError("000.LFL does not match the supported English DOS VGA floppy edition")
        blocks = {c.tag: c for c in chunks(index, 0, len(index))}
        self.sources = []
        self.data = {}
        self.raw = {}
        self.rooms = {}
        self.entries = []
        self.room_children = {}
        for key, (label, raw) in sorted(members.items()):
            encrypted = key.endswith(".LEC")
            self.sources.append(dict(label=label, size=len(raw), sha256=sha256(raw).hexdigest(),
                                     xor_key="0x69" if encrypted else "0x00"))
            self.raw[key] = raw
            self.data[key] = bytes(value ^ XOR_KEY for value in raw) if encrypted else raw

        disk_rooms = {}
        for key, data in self.data.items():
            if not key.endswith(".LEC"):
                continue
            outer = chunk_at(data, 0, len(data))
            offsets = chunk_at(data, 6, outer.end)
            if outer.tag != "LE" or outer.end != len(data) or offsets.tag != "FO":
                raise ValueError(f"Invalid disk container in {key}")
            payload = data[12:offsets.end]
            if not payload or len(payload) != 1 + 5 * payload[0]:
                raise ValueError(f"Invalid room offset table in {key}")
            for room, start in struct.iter_unpack("<BI", payload[1:]):
                if room in disk_rooms:
                    raise ValueError(f"Duplicate room {room} in disk tables")
                disk_rooms[room] = key, start

        objects = blocks["0O"]
        count = struct.unpack_from("<H", index, objects.offset + 6)[0]
        if objects.length != 8 + 4 * count:
            raise ValueError("Invalid global object table length")
        for number in range(count):
            offset = objects.offset + 8 + 4 * number
            flags = index[offset + 3]
            entry = dict(kind="global_object", id=number, object_class=int.from_bytes(index[offset:offset + 3], "little"),
                         owner=flags & 15, state=flags >> 4)
            self._record(entry, "000.LFL", offset, 4, "0O")
            self.entries.append(entry)

        for tag, (kind, expected) in DIRECTORIES.items():
            for number, (location, relative) in enumerate(directory(index, blocks[tag])):
                entry = dict(kind=kind, id=number, location=location, relative_offset=relative)
                self.entries.append(entry)
                if not location or relative == 0xffffffff:
                    entry["status"] = "unused"
                    continue
                try:
                    if kind == "room":
                        key, base = disk_rooms[number]
                        if key != f"DISK{location:02}.LEC":
                            raise ValueError("Index and room offset table disagree on disk")
                        disk = self.data[key]
                        leaf = chunk_at(disk, base, len(disk))
                        if leaf.tag != "LF" or disk[base + 6:base + 8] != struct.pack("<H", number):
                            raise ValueError("Room offset does not identify its LF container")
                        child = chunk_at(disk, base + 8, leaf.end)
                        if child.tag == "RO":
                            self.room_children[number] = list(chunks(disk, child.offset + 6, child.end))
                            self.rooms[number] = key, base + 8, leaf.end
                    else:
                        key, base, bound = self.rooms[location]
                        disk = self.data[key]
                        child = chunk_at(disk, base + relative, bound)
                    if child.tag != expected and (kind, child.tag) != ("sound", "RO"):
                        raise ValueError(f"Expected {expected}, found {child.tag}")
                    self._record(entry, key, child.offset, child.length, child.tag)
                except (KeyError, ValueError) as exc:
                    entry.update(status="unresolved", reason=str(exc))

        for room, children in self.room_children.items():
            key = self.rooms[room][0]
            for child in children:
                if child.tag not in {"LS", "OC", "OI", "EN", "EX"}:
                    continue
                width = 2 if child.tag in {"OC", "OI"} else 1
                number = int.from_bytes(self.data[key][child.offset + 6:child.offset + 6 + width], "little")
                if child.tag in {"EN", "EX"}:
                    number = 0
                kind = {"LS": "room_script", "OC": "object_code", "OI": "object_image",
                        "EN": "room_entry_script", "EX": "room_exit_script"}[child.tag]
                entry = dict(kind=kind, id=number, room=room)
                self._record(entry, key, child.offset, child.length, child.tag)
                self.entries.append(entry)
        for key, data in self.data.items():
            if key.startswith("90") and key.endswith(".LFL"):
                entry = dict(kind="font", id=int(key[:3]) - 900)
                self._record(entry, key, 0, len(data), "LFL")
                self.entries.append(entry)

    def _record(self, entry, key, offset, length, tag):
        entry.update(status="located", source=key, offset=offset, size=length, tag=tag,
                     sha256=sha256(self.data[key][offset:offset + length]).hexdigest())

    def inventory(self):
        return {"game": self.game, "edition": self.edition, "scumm_version": 4,
                "platform": "dos", "language": "en", "sources": self.sources,
                "counts": dict(Counter(e["kind"] for e in self.entries if e["status"] == "located")),
                "statuses": dict(Counter(e["status"] for e in self.entries)), "entries": self.entries}

    def sound_renditions(self, entry, *, allow_bounded_prefix=False):
        """Parse strictly, or explicitly recover only direct leading hardware chunks."""
        data = self.data[entry["source"]]
        start, end = entry["offset"], entry["offset"] + entry["size"]
        kinds = {"RO": ("mt32", "ROL "), "AD": ("adlib", "ADL "), "WA": ("pcspk", "SPK ")}
        results = []

        def rendition(chunk):
            hardware, tag = kinds[chunk.tag]
            return dict(hardware=hardware, tag=tag, source_tag=chunk.tag, offset=chunk.offset,
                        size=chunk.length, sha256=sha256(data[chunk.offset:chunk.end]).hexdigest())

        def visit(chunk, depth):
            if depth > 8:
                raise ValueError("Sound wrapping exceeds supported depth")
            if chunk.tag == "SO":
                for child in chunks(data, chunk.offset + 6, chunk.end):
                    visit(child, depth + 1)
            elif chunk.tag in kinds:
                results.append(rendition(chunk))
        root = chunk_at(data, start, end)
        try:
            visit(root, 0)
        except ValueError as exc:
            if not allow_bounded_prefix or root.tag != "SO":
                raise
            # Do not search for signatures or follow an invalid child past
            # the parent. Discard partial recursive results and retain only
            # the consecutive, complete direct hardware children at the front.
            recovered = []
            position = root.offset + 6
            while position < root.end:
                try:
                    child = chunk_at(data, position, root.end)
                except ValueError:
                    break
                if child.tag not in kinds:
                    break
                row = rendition(child)
                row["recovery"] = {
                    "method": "bounded_direct_hardware_prefix",
                    "diagnostic": str(exc),
                    "parent_offset": root.offset,
                    "parent_end": root.end,
                }
                recovered.append(row)
                position = child.end
            if not recovered:
                raise
            return recovered
        return results

    def fonts(self):
        return [entry for entry in self.entries if entry["kind"] == "font" and entry["status"] == "located"]

    def font(self, entry):
        return decode_v4_font(self.data[entry["source"]])

    def background(self, room):
        key = self.rooms[room][0]
        data = self.data[key]

        def payload(tag):
            [chunk] = [c for c in self.room_children[room] if c.tag == tag]
            return data[chunk.offset + 6:chunk.end]

        header = payload("HD")
        width, height = struct.unpack_from("<HH", header)
        palette = payload("PA")
        if len(palette) != 770 or palette[:2] != b"\x00\x03":
            raise ValueError("Expected 256 RGB colors in PA")
        decoded = decode_bitmap(payload("BM"), width, height)
        cycles = payload("CC")
        if len(cycles) != 64:
            raise ValueError("Expected 16 v4 palette-cycle slots")
        records = [
            dict(id=number, delay=delay, start=start, end=end)
            for number, (delay, start, end) in enumerate(struct.iter_unpack(">HBB", cycles), 1)
            if delay not in (0, 0x0aaa) and 0 < start < end
        ]
        return dict(decoded, initial_palette=palette[2:], cycles=records)

    def objects(self, room):
        return [entry["id"] for entry in self.entries
                if entry["kind"] == "object_image" and entry["room"] == room]

    def object_image(self, room, number, palette):
        rows = [entry for entry in self.entries if entry.get("room") == room and entry["id"] == number]
        [image] = [entry for entry in rows if entry["kind"] == "object_image"]
        [code] = [entry for entry in rows if entry["kind"] == "object_code"]
        if image["size"] == 8:
            return None
        header = self.data[code["source"]][code["offset"]:code["offset"] + code["size"]]
        if len(header) < 18:
            raise ValueError("Truncated OC placement header")
        width, height = header[11] * 8, header[17] & 0xf8
        bitmap = self.data[image["source"]][image["offset"] + 8:image["offset"] + image["size"]]
        decoded = decode_bitmap(bitmap, width, height, tolerate_mask_error=True)
        indexed, alpha = decoded["indexed_pixels"], decoded["alpha"]
        rgba = b"".join(palette[3 * pixel:3 * pixel + 3] + bytes([opacity])
                        for pixel, opacity in zip(indexed, alpha))
        meta = dict(image, position=[header[9] * 8, (header[10] & 0x7f) * 8], size=[width, height])
        meta["mask_error"] = decoded.get("mask_error")
        meta["transparent_strips"] = decoded["transparent_strips"]
        return meta, encode_png(width, height, rgba, rgba=True), decoded["masks"]


def decode_bitmap(bitmap, width, height, *, tolerate_mask_error=False):
    if not 0 < width <= 2048 or width % 8 or not 0 < height <= 1024:
        raise ValueError(f"Unsupported image geometry {width}x{height}")
    size = int.from_bytes(bitmap[:4], "little")
    table_end = 4 + width // 8 * 4
    if not table_end <= size <= len(bitmap):
        raise ValueError("Invalid bitmap strip table")
    offsets = struct.unpack_from(f"<{width // 8}I", bitmap, 4)
    if not all(table_end <= a < b <= size for a, b in zip(offsets, (*offsets[1:], size))):
        raise ValueError("Invalid bitmap strip offsets")
    indexed, alpha = bytearray(width * height), bytearray(b"\xff" * (width * height))
    transparent_strips = []
    for column, (start, end) in enumerate(zip(offsets, (*offsets[1:], size))):
        pixels, transparent, _ = decode_strip(bitmap[start], bitmap[start + 1:end], height)
        if transparent:
            transparent_strips.append(column)
        for row in range(height):
            target = row * width + column * 8
            segment = pixels[row * 8:row * 8 + 8]
            indexed[target:target + 8] = segment
            if transparent:
                alpha[target:target + 8] = bytes(0 if value == 255 else 255 for value in segment)
    result = dict(width=width, height=height, indexed_pixels=bytes(indexed), alpha=bytes(alpha),
                  transparent_strips=transparent_strips)
    try:
        result["masks"] = decode_masks(bitmap[size:], width, height)
    except (ImageDecodeError, ValueError) as exc:
        if not tolerate_mask_error:
            raise
        result.update(masks={}, mask_error=str(exc))
    return result


def decode_masks(tail, width, height):
    masks = {}
    base = 0
    table_end = 2 + width // 8 * 2
    while base < len(tail):
        length = int.from_bytes(tail[base:base + 2], "little")
        if length == 0 and tail[base:] == b"\x00\x00":
            break
        if not table_end <= length <= len(tail) - base:
            raise ValueError("Invalid v4 mask plane length")
        offsets = struct.unpack_from(f"<{width // 8}H", tail, base + 2)
        mask = bytearray(width * height)
        for column, offset in enumerate(offsets):
            if not offset:
                continue
            if not table_end <= offset < length:
                raise ValueError("Invalid v4 mask strip offset")
            rows, _ = decode_mask_strip(tail[base + offset:base + length], height)
            for row, packed in enumerate(rows):
                start = row * width + column * 8
                mask[start:start + 8] = bytes(255 if packed & (128 >> bit) else 0 for bit in range(8))
        masks[f"zp{len(masks) + 1:02d}"] = bytes(mask)
        base += length
    return masks
