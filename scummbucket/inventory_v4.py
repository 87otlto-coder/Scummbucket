"""Link MI1 inventory-art candidates using bounded, disassembled pickup operands."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .archive_v4 import V4Archive
from .asset_media import publish_file
from .descumm_verification import _parse_instruction_starts


SCRIPT_HEADERS = {"SC": 6, "LS": 7, "EN": 6, "EX": 6, "OC": 0}


def audit_inventory(archive, descumm, catalogue, output):
    if catalogue["sources"] != archive.sources:
        raise ValueError("Catalogue and archive provenance differ")
    descumm = descumm.resolve(strict=True)
    output.mkdir(parents=True, exist_ok=True)
    targets = {row["key"]: row for row in catalogue["assets"] if row["kind"] == "object"}
    evidence = defaultdict(list)
    failures = []
    considered = 0

    def audit(item, root):
        index, entry = item
        start = entry["offset"]
        raw = archive.data[entry["source"]][start:start + entry["size"]]
        body_base = SCRIPT_HEADERS[entry["tag"]]
        body = raw[body_base:]
        if not any(opcode in body for opcode in (0x50, 0xd0)):
            return False, [], None
        path = root / f"{index}.bin"
        path.write_bytes(raw)
        try:
            result = subprocess.run([descumm, "-4", "-o", "-h", "-i", path], capture_output=True,
                                    text=True, encoding="utf-8", errors="replace", timeout=10)
            starts, anomalies = _parse_instruction_starts(result.stdout)
            if (result.returncode or not result.stdout.strip().endswith("END") or anomalies or
                    any(at >= len(body) or body[at] != opcode for at, opcode in starts.items())):
                raise ValueError("descumm could not establish v4 instruction boundaries")
            rows = []
            ordered = sorted(starts)
            for at, end in zip(ordered, ordered[1:] + [len(body)]):
                opcode = starts[at]
                if opcode not in (0x50, 0xd0) or end - at < 3:
                    continue
                operand = int.from_bytes(body[at + 1:at + 3], "little")
                if opcode == 0xd0 and (entry["tag"] != "OC" or operand != 7):
                    continue
                number = entry["id"] if opcode == 0xd0 else operand
                key = f"object:{entry['room']}:{number}"
                if key in targets:
                    rows.append((key, dict(script=entry, instruction_offset=body_base + at,
                                           opcode=opcode, runtime_verified=False)))
            return True, rows, None
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            return True, [], dict(script=entry, reason=str(exc))

    scripts = [entry for entry in archive.entries if entry.get("tag") in SCRIPT_HEADERS and "room" in entry]
    with TemporaryDirectory(prefix="scummbucket-mi1-inventory-") as temporary:
        root = Path(temporary)
        with ThreadPoolExecutor(max_workers=8) as pool:
            for attempted, rows, failure in pool.map(lambda item: audit(item, root), enumerate(scripts)):
                considered += attempted
                for key, row in rows:
                    evidence[key].append(row)
                if failure:
                    failures.append(failure)

    media = []
    for key, rows in sorted(evidence.items()):
        image = next((ref for ref in targets[key].get("media", []) if ref["role"] == "im01"), None)
        if image is None:
            continue
        data = json.dumps({"key": key, "art_role": image["role"], "art_sha256": image["sha256"],
                           "pickup_evidence": rows, "runtime_verified": False}, indent=2).encode()
        digest = sha256(data).hexdigest()
        name = f"inventory-{digest}.json"
        publish_file(output / name, BytesIO(data), digest)
        media.append(dict(key=key, role="inventory_art", path=name, sha256=digest))
    report = {"scripts_disassembled": considered, "candidates": len(evidence), "linked_art": len(media),
              "failures": failures, "descumm_sha256": sha256(descumm.read_bytes()).hexdigest()}
    for name, content in (("report.json", report), ("media.json", {
            "schema": "scummbucket-media-input/1", "sources": archive.sources, "media": media})):
        data = json.dumps(content, indent=2).encode()
        publish_file(output / name, BytesIO(data), sha256(data).hexdigest())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "descumm", "catalogue", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        archive = V4Archive.open(args.archive)
        if archive is None:
            raise ValueError("Expected a supported v4 archive")
        report = audit_inventory(archive, args.descumm, json.loads(args.catalogue.read_bytes()), args.output)
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"Inventory audit failed: {exc}\n")
    print(json.dumps({key: value for key, value in report.items() if key != "failures"}))
    return 2 if report["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
