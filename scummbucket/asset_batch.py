"""Run native graphics exports and validate a combined portable catalogue."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import wave

from .asset_catalogue import build_catalogue
from .asset_coverage import make_media_manifest, requested_exports, sweep
from .asset_media import confined_path, media_inventory, pack_media_manifests, publish_file
from .audio_media import export_audio_manifest
from .inspector import inspect_archive


CATEGORIES = ("room", "object", "font")


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def snapshot(directory, name, value):
    payload = json_bytes(value)
    checksum = sha256(payload).hexdigest()
    path = directory / f"{name}-{checksum}.json"
    publish_file(path, BytesIO(payload), checksum)
    return path


def capture_manifests(catalogue, output, captures, problems, counts):
    manifests = []
    results = []
    seen = set()
    for index, capture in enumerate(captures, 1):
        row = {"directory": str(capture)}
        try:
            directory = confined_path(output, f"captures/{index}")
            exported = export_audio_manifest(catalogue, [capture], directory)
            manifest = json.loads((directory / exported["media_manifest"]).read_bytes())
            entries = manifest["media"]
            kind = "verified_wav" if any(Path(ref["path"]).suffix == ".wav" for ref in entries) else "trace_only"
            details, = exported["captures"]
        except (EOFError, KeyError, OSError, TypeError, ValueError, wave.Error) as exc:
            counts["failed"] += 1
            row.update(status="failed", reason=str(exc))
            problems.append(dict(row, category="audio_capture"))
        else:
            counts[kind] += 1
            row.update(status=kind, key=details["key"], hardware=details["hardware"])
            # Copies of a capture may describe the same link. Keep different
            # hashes so the packer can still flag conflicting roles.
            manifest["media"] = []
            for ref in entries:
                identity = ref["key"], ref["role"], ref["sha256"]
                if identity not in seen:
                    seen.add(identity)
                    manifest["media"].append(ref)
            manifests.append((manifest, directory))
        results.append(row)
    return manifests, results


def run_batch(archive, output, *, categories=CATEGORIES, media_manifests=(), script_audit=None,
              sampled=(), captures=(), resume=False):
    selected = sorted(set(categories))
    if not selected or not set(selected).issubset(CATEGORIES):
        raise ValueError("Select at least one supported export category")
    samples = sorted((int(sound), Path(wav)) for sound, wav in sampled)
    sound_ids = [sound for sound, _ in samples]
    if any(sound < 1 for sound in sound_ids) or len(sound_ids) != len(set(sound_ids)):
        raise ValueError("Supply each positive Sound Blaster sound ID only once")
    archive, output = Path(archive), Path(output).resolve()
    inspection = inspect_archive(archive)
    inventory, data = inspection
    if data is None or inventory["status"] != "success":
        raise ValueError("Archive inspection failed: " + json.dumps(inventory["diagnostics"]))
    extra = []
    manifest_hashes = []
    for path in media_manifests:
        path = Path(path).resolve()
        payload = path.read_bytes()
        extra.append((json.loads(payload), path.parent))
        manifest_hashes.append(sha256(payload).hexdigest())
    script_payload = Path(script_audit).read_bytes() if script_audit else None
    plan = {"schema": "scummbucket-asset-batch/1", "sources": inventory["sources"],
            "categories": selected, "external_manifest_sha256": sorted(manifest_hashes),
            "script_audit_sha256": sha256(script_payload).hexdigest() if script_payload is not None else None}
    if sound_ids:
        plan["sampled_sound_ids"] = sound_ids
    captures = sorted({Path(path).resolve() for path in captures})
    if captures:
        plan["capture_directories"] = [str(path) for path in captures]
    plan_path = confined_path(output, "batch-plan.json")
    if resume:
        if not plan_path.is_file() or json.loads(plan_path.read_bytes()) != plan:
            raise ValueError("Batch plan differs or is absent. Choose a new output directory.")
    else:
        output.mkdir(parents=True, exist_ok=False)
        payload = json_bytes(plan)
        publish_file(plan_path, BytesIO(payload), sha256(payload).hexdigest())

    directories = [confined_path(output, kind) if kind in selected else None for kind in CATEGORIES]
    checkpoints = confined_path(output, "checkpoints")
    report = sweep(archive, directories[0], checkpoints, resume_room_images=resume,
                   object_images=directories[1], resume_object_images=resume, room_masks=directories[0] is not None,
                   font_images=directories[2], resume_font_images=resume, individual_glyphs=directories[2] is not None,
                   inspection=inspection)
    exports = list(requested_exports(report, *directories, directories[0] is not None))
    graphics = make_media_manifest(exports, plan_path)
    graphics["sources"] = report["sources"]
    reports = confined_path(output, "reports")
    reports.mkdir(exist_ok=True)
    audit_path = snapshot(reports, "coverage", report)
    graphics_path = snapshot(output, "graphics-media", graphics)

    counts = {kind: {"verified": 0, "failed": 0} for kind in selected}
    problems = []
    for key, _, export in exports:
        kind = key.split(":", 1)[0]
        if export is None or export["status"] != "verified":
            counts[kind]["failed"] += 1
            problems.append({"category": kind, "key": key, "role": export["role"] if export else None,
                             "reason": export["reason"] if export else "See coverage report for decoding failure"})
        else:
            counts[kind]["verified"] += 1
    for manifest, _ in extra:
        if isinstance(manifest, dict) and manifest.get("failed_exports", 0):
            problems.append({"category": "external_media", "reason": "Input manifest reports failed exports"})
    result = {"status": "incomplete", "categories": counts, "failures": problems,
              "coverage_report": audit_path.relative_to(output).as_posix(),
              "graphics_manifest": graphics_path.name}
    try:
        catalogue = build_catalogue(report, script_audit=json.loads(script_payload) if script_payload is not None else None)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        problems.append({"category": "catalogue", "reason": str(exc)})
    else:
        if samples:
            counts["sound"] = {"verified": 0, "failed": 0}
        for sound, wav in samples:
            try:
                directory = confined_path(output, f"sound/{sound}")
                manifest = export_audio_manifest(catalogue, [], directory, sampled=[(sound, wav)],
                                                 inspection=inspection)
                extra.append((json.loads((directory / manifest["media_manifest"]).read_bytes()), directory))
            except (EOFError, KeyError, OSError, TypeError, ValueError, wave.Error) as exc:
                counts["sound"]["failed"] += 1
                problems.append({"category": "sound", "key": f"sound:{sound}", "reason": str(exc)})
            else:
                counts["sound"]["verified"] += 1
        if captures:
            counts["audio_capture"] = {"verified_wav": 0, "trace_only": 0, "failed": 0}
            manifests, result["audio_captures"] = capture_manifests(
                catalogue, output, captures, problems, counts["audio_capture"])
            extra.extend(manifests)
    if not problems:
        try:
            package = confined_path(output, "portable")
            packed = pack_media_manifests(catalogue, [(graphics, output), *extra], package)
            if packed["status"] == "failed":
                problems.extend(dict(row, category=row["key"].split(":", 1)[0])
                                for row in packed["media"] if row["status"] == "failed")
            else:
                path = package / "catalogue.json"
                coverage = media_inventory(json.loads(path.read_bytes()), package)
                inventory_path = snapshot(reports, "media-inventory", coverage)
                result.update(status="success", catalogue=path.relative_to(output).as_posix(),
                              validation=coverage["validation"], media_counts=coverage["counts"],
                              media_gaps=coverage["gaps"],
                              media_inventory=inventory_path.relative_to(output).as_posix())
        except (KeyError, OSError, TypeError, ValueError) as exc:
            problems.append({"category": "package", "reason": str(exc)})
    result_path = snapshot(reports, "batch", result)
    return dict(result, batch_report=result_path.relative_to(output).as_posix())
