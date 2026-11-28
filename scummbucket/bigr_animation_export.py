"""Optional ScummBucket-to-BigR M2 animation adapter for verified MI2 Room 7 frames.

ScummBucket owns indexed pixels, engine-observed palettes, route segmentation and
presentation timestamps. BigR receives only resolved RGBA frames and explicit
per-frame durations. The final frame of a complete segment has no captured hold;
an operator must supply one rather than the adapter inventing it.
"""
from __future__ import annotations

from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from .bigr_export import BigR, BackendError, SCHEMA, canonical, digest

ROOM7_SCHEMA = "room7-navigation-native-export/1"
ROOM7_FRAME_COUNT = 1149
ROOM7_MANIFEST_SHA256 = "2c9606a85358da9cf254d7de9c35dbedf8f4a509449099a8188a0ba058ee1974"
ROOM7_ARCHIVES = {
    "MONKEY2.000": "cde7aa8980317e3a750fbb3b49884cdddaf1ff3d4231a0c840b22cceed9033f1",
    "MONKEY2.001": "ad045372e0d49626503bb50fca29a687ec8e01ef75d9b8bca702a366d143819e",
}
WIDTH, HEIGHT = 320, 144
MAX_PACKAGE_BYTES = 512 * 1024 * 1024


def _positive_int(value, label):
    if type(value) is not int or value <= 0:
        raise ValueError(label + " must be a positive integer")
    return value


def _load_source(manifest_path):
    from PIL import Image

    manifest_path = Path(manifest_path).resolve()
    raw_manifest = manifest_path.read_bytes()
    if digest(raw_manifest) != ROOM7_MANIFEST_SHA256:
        raise ValueError("Room 7 animation manifest does not match the accepted source SHA-256")
    manifest = json.loads(raw_manifest)
    if (manifest.get("schema") != ROOM7_SCHEMA
            or manifest.get("edition") != "Monkey Island 2, original DOS VGA"
            or manifest.get("room_id") != 7
            or manifest.get("geometry") != [WIDTH, HEIGHT]
            or manifest.get("frame_count") != ROOM7_FRAME_COUNT
            or manifest.get("all_indexed_comparisons_exact") is not True
            or manifest.get("palette_source") !=
            "engine-observed post-presentation palette; not independently forecast here"
            or manifest.get("timing_source") != "engine-associated SDL presentation milliseconds"
            or manifest.get("archive_sha256") != ROOM7_ARCHIVES
            or manifest.get("room12_frames_included") is not False
            or manifest.get("gap_policy") != "separate playbacks, never interpolate skipped engine ticks"):
        raise ValueError("Room 7 manifest provenance or acceptance boundary is unexpected")
    segments = manifest.get("segments")
    if not isinstance(segments, list) or len(segments) != 2:
        raise ValueError("Expected the two independently observed Room 7 exterior segments")
    return manifest_path, raw_manifest, manifest, segments


def _read_frame(path, row):
    from PIL import Image

    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Room 7 frame must be a regular file: " + path.name)
    raw = path.read_bytes()
    if (len(raw) < 26 or raw[0:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR"
            or raw[24] != 8 or raw[25] != 3 or digest(raw) != row.get("png_sha256")):
        raise ValueError("Room 7 PNG format or source hash mismatch: " + path.name)
    with Image.open(BytesIO(raw)) as image:
        if (image.format != "PNG" or image.mode != "P" or image.size != (WIDTH, HEIGHT)
                or "transparency" in image.info):
            raise ValueError("Expected an opaque 320x144 indexed Room 7 PNG: " + path.name)
        image.load()
        indices = image.tobytes()
        palette = bytes(image.getpalette() or [])
        if (len(palette) != 768 or digest(indices) != row.get("indexed_sha256")
                or digest(palette) != row.get("palette_sha256")):
            raise ValueError("Room 7 index/palette evidence mismatch: " + path.name)
        rgba = image.convert("RGBA").tobytes()
    if len(rgba) != WIDTH * HEIGHT * 4 or any(rgba[i] != 255 for i in range(3, len(rgba), 4)):
        raise ValueError("Room 7 source must resolve to fully opaque RGBA8")
    return rgba


def build_room7_segment_package(
    manifest_path, segment_number, directory, *, asset_id=None,
    start_frame=None, frame_count=None, final_hold_ms=None,
):
    """Build one continuous verified segment; no source gap is ever joined."""
    _positive_int(segment_number, "segment")
    manifest_path, raw_manifest, manifest, segments = _load_source(manifest_path)
    matches = [segment for segment in segments if segment.get("segment") == segment_number]
    if len(matches) != 1:
        raise ValueError("Unknown or ambiguous Room 7 segment")
    segment = matches[0]
    source_frames = segment.get("frames")
    first = segment.get("first_frame")
    last = segment.get("last_frame")
    first_tick = segment.get("first_tick")
    last_tick = segment.get("last_tick")
    if (not isinstance(source_frames, list) or not source_frames
            or type(first) is not int or type(last) is not int
            or type(first_tick) is not int or type(last_tick) is not int
            or len(source_frames) != last - first + 1
            or last_tick - first_tick + 1 != len(source_frames)):
        raise ValueError("Room 7 segment frame/tick continuity evidence is invalid")

    start_frame = first if start_frame is None else _positive_int(start_frame, "start-frame")
    if start_frame < first or start_frame > last:
        raise ValueError("start-frame must fall inside the selected continuous segment")
    start_index = start_frame - first
    available = len(source_frames) - start_index
    count = available if frame_count is None else _positive_int(frame_count, "frame-count")
    if count > available:
        raise ValueError("frame-count extends beyond the selected continuous segment")
    selected = source_frames[start_index:start_index + count]
    if len(selected) != count:
        raise ValueError("Incomplete selected frame range")
    selection_ends_segment = start_index + count == len(source_frames)
    if final_hold_ms is not None and not selection_ends_segment:
        raise ValueError("final-hold-ms is only valid when the selection includes the segment's last captured frame")
    if selection_ends_segment and final_hold_ms is None:
        raise ValueError("The selected range ends at the last captured frame; supply --final-hold-ms explicitly")

    rows = []
    for offset, row in enumerate(selected):
        expected_number = start_frame + offset
        if (not isinstance(row, dict) or row.get("frame") != expected_number
                or row.get("file") != f"frame-{expected_number:04d}.png"
                or type(row.get("present_ms")) is not int or row["present_ms"] < 0
                or any(not isinstance(row.get(key), str)
                       or not re.fullmatch(r"[0-9a-f]{64}", row[key])
                       for key in ("png_sha256", "indexed_sha256", "palette_sha256"))):
            raise ValueError("Invalid or reordered source frame row: " + str(expected_number))
        if offset and row["present_ms"] <= selected[offset - 1]["present_ms"]:
            raise ValueError("Non-positive SDL presentation interval at frame " + str(expected_number))
        rows.append(row)

    frame_records = []
    payloads = {}
    frame_info = []
    total_bytes = 0
    directory = Path(directory)
    directory.mkdir()
    data_dir = directory / "data"
    data_dir.mkdir()
    manifest_hash = digest(raw_manifest)
    for offset, row in enumerate(rows):
        next_index = start_index + offset + 1
        if next_index < len(source_frames):
            next_row = source_frames[next_index]
            if (next_row.get("frame") != row["frame"] + 1
                    or type(next_row.get("present_ms")) is not int
                    or next_row["present_ms"] <= row["present_ms"]):
                raise ValueError("Missing or non-monotonic next-frame timing at " + str(row["frame"]))
            duration = next_row["present_ms"] - row["present_ms"]
            duration_source = "next-frame SDL presentation timestamp delta"
        else:
            if final_hold_ms is None:
                raise ValueError(
                    "The selected range ends at the last captured frame; supply --final-hold-ms explicitly"
                )
            duration = _positive_int(final_hold_ms, "final-hold-ms")
            duration_source = "operator-specified final hold; not present in source capture"
        rgba = _read_frame(manifest_path.parent / row["file"], row)
        payload_path = f"data/frame-{row['frame']:04d}-pixels.bin"
        total_bytes += len(rgba)
        if total_bytes > MAX_PACKAGE_BYTES:
            raise ValueError("Animation package exceeds the existing 512 MiB BigR package limit")
        (directory / payload_path).write_bytes(rgba)
        payloads[payload_path] = {"byteLength": len(rgba), "sha256": digest(rgba)}
        frame_id = f"room7-frame-{row['frame']:04d}"
        engine_tick = first_tick + start_index + offset
        metadata = {
            "sourceFrame": row["frame"],
            "engineTick": engine_tick,
            "presentationMs": row["present_ms"],
            "durationSource": duration_source,
            "sourcePngSha256": row["png_sha256"],
            "sourceIndexedSha256": row["indexed_sha256"],
            "sourcePaletteSha256": row["palette_sha256"],
        }
        frame_records.append({
            "x": 0, "y": 0, "durationMs": duration,
            "sourcePlacement": {"x": 0, "y": 0, "width": WIDTH, "height": HEIGHT},
            "id": frame_id, "metadata": metadata,
            "raster": {
                "width": WIDTH, "height": HEIGHT, "format": "rgba8",
                "pixels": payload_path,
            },
        })
        frame_info.append({
            "id": frame_id, "sourceFrame": row["frame"], "engineTick": engine_tick,
            "presentMs": row["present_ms"], "durationMs": duration,
            "durationSource": duration_source, "payload": payload_path,
        })

    if asset_id is None:
        asset_id = f"room7-segment-{segment_number}-frames-{start_frame}-{start_frame + count - 1}"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", asset_id) or ".." in asset_id:
        raise ValueError("asset-id must be 1-128 safe ASCII characters")
    archive_evidence = {key: ROOM7_ARCHIVES[key] for key in sorted(ROOM7_ARCHIVES)}
    provenance = {
        "extractor": "ScummBucket",
        "sourceEdition": "Monkey Island 2, original DOS VGA",
        "sourceRoom": 7,
        "sourceManifestSha256": manifest_hash,
        "sourceArchiveSha256": archive_evidence,
        "sourcePalette": "engine-observed post-presentation palette",
        "sourceTiming": "engine-associated SDL presentation milliseconds",
        "continuousSegment": segment_number,
        "segmentFirstFrame": first,
        "segmentLastFrame": last,
        "selectedFirstFrame": start_frame,
        "selectedLastFrame": start_frame + count - 1,
        "sourceGapPolicy": "segments remain separate; no missing ticks interpolated",
        "finalFrameHoldPolicy": "operator-specified and explicitly marked when the source segment ends",
        **({"finalFrameHoldMs": final_hold_ms} if selection_ends_segment else {}),
    }
    asset_manifest = {
        "schema": SCHEMA,
        "assetId": asset_id,
        "kind": "animation",
        "animation": {
            "canvas": {"width": WIDTH, "height": HEIGHT},
            "frames": frame_records,
            "provenance": provenance,
        },
        "payloads": payloads,
        "provenance": provenance,
    }
    manifest_bytes = canonical(asset_manifest)
    (directory / "manifest.json").write_bytes(manifest_bytes)
    return {
        "manifestSha256": digest(manifest_bytes),
        "sourceManifestSha256": manifest_hash,
        "assetId": asset_id,
        "frameCount": count,
        "sourceDurationMs": sum(frame["durationMs"] for frame in frame_info),
        "frames": frame_info,
        "provenance": provenance,
    }


def _verify_gif(rendered, report, package, package_info, scale):
    from PIL import Image

    try:
        if rendered.is_symlink() or not rendered.is_dir():
            raise ValueError("Missing BigR GIF output directory")
        if set(path.name for path in rendered.iterdir()) != {"animation.gif", "result.json"}:
            raise ValueError("Unexpected BigR GIF output files")
        if any(path.is_symlink() or not path.is_file() for path in rendered.iterdir()):
            raise ValueError("GIF output must contain regular files only")
        disk = json.loads((rendered / "result.json").read_bytes())
        if disk != report or report.get("status") != "complete":
            raise ValueError("BigR result manifest/stdout disagreement")
        expected_source = {
            "assetId": package_info["assetId"],
            "packageSchema": SCHEMA,
            "manifestSha256": package_info["manifestSha256"],
        }
        expected_rendering = {"method": "nearest", "scaleX": scale, "scaleY": scale}
        width, height = WIDTH * scale, HEIGHT * scale
        gif_bytes = (rendered / "animation.gif").read_bytes()
        output = report.get("output", {})
        animation = report.get("animation", {})
        if (report.get("source") != expected_source
                or report.get("rendering") != expected_rendering
                or output.get("path") != "animation.gif"
                or output.get("format") != "gif"
                or output.get("width") != width or output.get("height") != height
                or output.get("frameCount") != package_info["frameCount"]
                or output.get("durationMs") != animation.get("encodedDurationMs")
                or output.get("sha256") != digest(gif_bytes)
                or animation.get("sourceDurationMs") != package_info["sourceDurationMs"]
                or not isinstance(animation.get("frames"), list)
                or len(animation["frames"]) != package_info["frameCount"]
                or not isinstance(report.get("warnings"), list)):
            raise ValueError("BigR GIF result provenance or output properties mismatch")
        for source, encoded in zip(package_info["frames"], animation["frames"]):
            if (encoded.get("id") != source["id"]
                    or encoded.get("sourceDurationMs") != source["durationMs"]
                    or encoded.get("x") != 0 or encoded.get("y") != 0
                    or encoded.get("width") != WIDTH * scale
                    or encoded.get("height") != HEIGHT * scale
                    or encoded.get("sourcePlacement") != {"x": 0, "y": 0, "width": WIDTH, "height": HEIGHT}):
                raise ValueError("BigR GIF frame timing/order/geometry mismatch")
        compared_pixels = 0
        with Image.open(BytesIO(gif_bytes)) as gif:
            if (gif.format != "GIF" or gif.size != (width, height)
                    or getattr(gif, "n_frames", 1) != package_info["frameCount"]
                    or gif.info.get("loop") != 0):
                raise ValueError("Unexpected GIF dimensions, frame count or loop setting")
            for index, (source, encoded) in enumerate(zip(package_info["frames"], animation["frames"])):
                gif.seek(index)
                if gif.info.get("duration") != encoded["encodedDurationMs"]:
                    raise ValueError("GIF frame delay differs from BigR timing manifest")
                actual = gif.convert("RGBA").tobytes()
                source_bytes = (package / source["payload"]).read_bytes()
                if len(source_bytes) != WIDTH * HEIGHT * 4:
                    raise ValueError("Staged RGBA frame payload length mismatch")
                expected = Image.frombytes("RGBA", (WIDTH, HEIGHT), source_bytes).resize(
                    (width, height), Image.Resampling.NEAREST
                ).tobytes()
                if actual != expected:
                    raise ValueError("GIF decoded RGBA differs from independent nearest-neighbour reference at frame "
                                     + str(index))
                compared_pixels += width * height
        return {
            "frameCount": package_info["frameCount"],
            "comparedPixels": compared_pixels,
            "pixelMismatches": 0,
            "timingMismatches": 0,
            "gifSha256": digest(gif_bytes),
            "sourceManifestSha256": package_info["sourceManifestSha256"],
        }
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise BackendError("OUTPUT_VERIFICATION_FAILED", str(exc)) from exc


def export_room7_segment(
    manifest_path, output, *, segment=1, start_frame=None, frame_count=None,
    final_hold_ms=None, asset_id=None, scale=1, cli=None, node="node",
):
    """Render one Room 7 continuous segment/range through BigR M2 GIF."""
    if type(scale) is not int or scale < 1:
        raise ValueError("scale must be a positive integer")
    output = Path(output).absolute()
    if os.path.lexists(output):
        raise FileExistsError(str(output))
    if not output.parent.is_dir():
        raise ValueError("Output parent must already exist")
    with tempfile.TemporaryDirectory(prefix=".scummbucket-bigr-m2-", dir=output.parent) as temp:
        root = Path(temp)
        package, rendered = root / "package", root / "rendered"
        info = build_room7_segment_package(
            manifest_path, segment, package, asset_id=asset_id,
            start_frame=start_frame, frame_count=frame_count, final_hold_ms=final_hold_ms,
        )
        backend = BigR(cli, node, timeout=300)
        caps = backend.capabilities()
        try:
            render_caps = caps["render"]
            animation_caps = render_caps["animation"]
            if ("animation" not in render_caps["supportedKinds"]
                    or "gif" not in render_caps["outputFormats"]
                    or animation_caps["format"] != "GIF89a"
                    or animation_caps["timingResolutionMs"] != 10):
                raise ValueError("BigR does not advertise the required M2 GIF animation contract")
            output_pixels = WIDTH * HEIGHT * scale * scale
            if output_pixels > animation_caps["maxCanvasPixels"]:
                raise ValueError("Scaled Room 7 canvas exceeds BigR GIF canvas limit")
            if output_pixels * info["frameCount"] > animation_caps["maxTotalFramePixels"]:
                raise ValueError("Selected frame range exceeds BigR GIF total-frame-pixel limit; reduce frame-count or scale")
        except (KeyError, TypeError, ValueError) as exc:
            raise BackendError("INCOMPATIBLE", str(exc)) from exc

        checked = backend.run("validate", "--input", package)
        if (checked.get("valid") is not True or checked.get("kind") != "animation"
                or checked.get("assetId") != info["assetId"]
                or checked.get("packageSchema") != SCHEMA
                or checked.get("sourceManifestSha256") != info["manifestSha256"]
                or checked.get("payloadCount") != info["frameCount"]):
            raise BackendError("INVALID_VALIDATION", "BigR did not validate the exact animation package")
        report = backend.run("render", "--input", package, "--output", rendered,
                             "--scale", scale, "--format", "gif")
        verification = _verify_gif(rendered, report, package, info, scale)
        if (digest((package / "manifest.json").read_bytes()) != info["manifestSha256"]
                or len(list((package / "data").glob("*.bin"))) != info["frameCount"]):
            raise BackendError("INPUT_MUTATED", "BigR changed the staged animation package")

        summary = {
            "status": "complete",
            "backend": "BigR",
            "format": "gif",
            "requestedScale": scale,
            "actualScale": scale,
            "validation": checked,
            "capabilities": caps,
            "verification": verification,
            "provenance": info["provenance"],
            "timing": {
                "sourceDurationMs": info["sourceDurationMs"],
                "encodedDurationMs": report["animation"]["encodedDurationMs"],
                "totalQuantizationErrorMs": report["animation"]["totalQuantizationErrorMs"],
                "finalFrameHold": next(
                    (frame["durationSource"] for frame in info["frames"]
                     if "operator-specified" in frame["durationSource"]), None
                ),
            },
        }
        output.mkdir()
        try:
            shutil.copy2(rendered / "animation.gif", output / "animation.gif")
            shutil.copy2(rendered / "result.json", output / "result.json")
            (output / "adapter.json").write_bytes(canonical(summary))
            shutil.copytree(package, output / "package")
        except BaseException:
            shutil.rmtree(output)
            raise
        return summary


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--segment", type=int, default=1)
    parser.add_argument("--start-frame", type=int)
    parser.add_argument("--frame-count", type=int)
    parser.add_argument("--final-hold-ms", type=int)
    parser.add_argument("--asset-id")
    parser.add_argument("--scale", type=int, default=1)
    parser.add_argument("--bigr-cli", type=Path)
    parser.add_argument("--node", default="node")
    args = parser.parse_args(argv)
    try:
        summary = export_room7_segment(
            args.manifest, args.output, segment=args.segment,
            start_frame=args.start_frame, frame_count=args.frame_count,
            final_hold_ms=args.final_hold_ms, asset_id=args.asset_id,
            scale=args.scale, cli=args.bigr_cli, node=args.node,
        )
    except (BackendError, OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        import sys
        print(json.dumps({
            "status": "failed",
            "error": {"code": getattr(exc, "code", "SOURCE_OR_IO"),
                      "message": str(exc), "diagnostic": getattr(exc, "diagnostic", None)},
        }), file=sys.stderr)
        return 1
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
