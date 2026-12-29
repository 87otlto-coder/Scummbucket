"""Command-line tools for read-only inspection and selective raw chunk export."""
import argparse
import os
import shutil
from pathlib import Path
import json
import sys

from .extraction import extract
from .descumm_verification import verify_descumm
from .inspector import inspect
from .music import inventory as music_inventory
from .object_images import export_object_images
from .palette_probe import palette_probe
from .palette_trace import verify_palette_trace
from .palette_coverage import export_cycle_coverage
from .palette_sequence import export_palette_sequence
from .palette_gif import export_palette_gif
from .palette_events import export_palette_events
from .palette_bundle_render import render_palette_event_bundle
from .palette_event_gif import export_palette_event_gif
from .engine_trace_import import import_scummvm_palette_log
from .room23_capture_research import analyze_room23_capture


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="scummbucket", description="SCUMM resource investigation (initial MI2 DOS scope)")
    sub = parser.add_subparsers(dest="command", required=True)
    font = sub.add_parser("font-studio", help="Export native glyphs, preview text and create an OpenType font")
    font.add_argument("archive", type=Path)
    font.add_argument("--font", type=int, required=True)
    font.add_argument("--output-dir", type=Path, required=True)
    font.add_argument("--format", action="append", choices=("ttf", "otf"), default=[])
    font.add_argument("--mapping", type=Path, help="JSON map from decimal source codes to Unicode characters")
    font.add_argument("--preview-codes", type=int, nargs="+", default=[])
    winfonts = sub.add_parser("windows-fonts", help="Every game font as a Windows-installable TrueType (.ttf) file")
    winfonts.add_argument("archive", type=Path)
    winfonts.add_argument("--output-dir", type=Path, required=True, help="New folder for the .ttf files")
    winfonts.add_argument("--private-use-only", action="store_true",
                          help="Do not apply the suggested ASCII map (glyphs stay at U+E000 + code)")
    batch = sub.add_parser("batch", help="Resume native exports and build a verified portable catalogue")
    batch.add_argument("archive", type=Path)
    batch.add_argument("--output-dir", type=Path, required=True)
    batch.add_argument("--category", action="append", choices=("room", "object", "font"))
    batch.add_argument("--media-manifest", action="append", type=Path, default=[])
    batch.add_argument("--script-audit", type=Path)
    batch.add_argument("--soundblaster", nargs=2, action="append", default=[], metavar=("SOUND_ID", "WAV"),
                       help="Verify a supplied WAV against its native Sound Blaster rendition")
    batch.add_argument("--audio-capture", action="append", type=Path, default=[],
                       help="Verify an existing native WAV or trace-only capture directory")
    batch.add_argument("--resume", action="store_true")
    scene = sub.add_parser("scene", help="Validate or render a compiled scene package")
    actions = scene.add_subparsers(dest="scene_action", required=True)
    actions.add_parser("validate").add_argument("input", type=Path)
    audit = actions.add_parser("audit", help="Measure entity visibility across a scene")
    audit.add_argument("input", type=Path)
    audit.add_argument("--fps", default="20")
    verify_scene_args = actions.add_parser("verify-pixels", help="Compare timed scene frames with reference PNGs")
    verify_scene_args.add_argument("input", type=Path)
    verify_scene_args.add_argument("--references", type=Path, required=True)
    costume_scene = actions.add_parser("inspect-costume", help="List compilable COST animations")
    costume_scene.add_argument("input", type=Path)
    costume_scene.add_argument("--costume", type=int, required=True)
    actor_trace = actions.add_parser("verify-actor-trace", help="Compare sampled COST limb cursors")
    actor_trace.add_argument("input", type=Path)
    trace_input = actor_trace.add_mutually_exclusive_group(required=True)
    trace_input.add_argument("--trace", type=Path)
    trace_input.add_argument("--scummvm-log", type=Path)
    for selector in ("room", "actor", "animation"):
        actor_trace.add_argument(f"--{selector}", type=int)
    actor_trace.add_argument("--timeline", action="store_true", help="Replay consecutive selections from a ScummVM log")
    compile_scene_args = actions.add_parser("compile", help="Compile supported archive room assets")
    compile_scene_args.add_argument("input", type=Path)
    compile_scene_args.add_argument("--recipe", type=Path, required=True)
    compile_scene_args.add_argument("--output-dir", type=Path, required=True)
    scene_media = actions.add_parser("media-manifest", help="Package a scene and link its room and costumes")
    scene_media.add_argument("input", type=Path)
    scene_media.add_argument("--catalogue", type=Path, required=True)
    scene_media.add_argument("--output-dir", type=Path, required=True)
    render_scene = actions.add_parser("render")
    render_scene.add_argument("input", type=Path)
    render_scene.add_argument("--output-dir", type=Path, required=True)
    render_scene.add_argument("--fps", default="24")
    gif_scene = actions.add_parser("gif", help="Export an animated scene preview")
    gif_scene.add_argument("input", type=Path)
    gif_scene.add_argument("--output", type=Path, required=True)
    gif_scene.add_argument("--fps", default="12")
    gif_scene.add_argument("--loop", action="store_true")

    pano = sub.add_parser("panorama", help="Export native indexed room background and separate layers")
    pano.add_argument("input")
    pano.add_argument("--room", type=int, required=True)
    pano.add_argument("--output", required=True)
    pak_list = sub.add_parser("pak-list", help="List a Special Edition KAPL pak: entry counts and classic files")
    pak_list.add_argument("pak", type=Path, help="A .pak file, or the Steam game folder that holds it")
    pak_list.add_argument("--no-hash", action="store_true", help="Skip the SHA-256 of the classic files")
    pak_list.add_argument("--output", type=Path, help="Also write the JSON report to this new file")
    pak_list.add_argument("--json", action="store_true", help="Print the complete JSON report")
    pak_extract = sub.add_parser("pak-extract", help="Copy the MI2 classic DOS files out of a KAPL pak")
    pak_extract.add_argument("pak", type=Path, help="A .pak file, or the Steam game folder that holds it")
    pak_extract.add_argument("--output-dir", type=Path, required=True, help="New folder; an existing one is refused")
    pak_extract.add_argument("--language", help="Classic language folder (default: en, or the only one)")
    pak_extract.add_argument("--file", action="append", help="MONKEY2.000 or MONKEY2.001 (default: both)")
    wad = sub.add_parser("wad", help="Inventory a Doom WAD: decode every entry and list what is unsupported or damaged")
    wad.add_argument("wad", type=Path, help="A .wad file, or a folder or ZIP that holds one")
    wad.add_argument("--json", action="store_true", help="Print the complete JSON report")
    wad.add_argument("--output", type=Path, help="Write the JSON report to this new file")
    command = sub.add_parser("inspect", help="Inspect a ZIP, game folder, MONKEY2.000 file or SE .pak")
    command.add_argument("input")
    command.add_argument("--json", action="store_true", help="Print complete JSON report")
    command.add_argument("--output", help="Write complete JSON report to a new file")
    export = sub.add_parser("extract", help="Export *uninterpreted* SCUMM chunks from a single room")
    export.add_argument("input", help="ZIP, folder or MONKEY2.000 input")
    export.add_argument("--room", type=int, required=True, help="Room ID (0..255)")
    export.add_argument("--tag", help="Optional four-character SCUMM chunk tag, e.g. CYCL")
    export.add_argument("--output-dir", required=True, help="Destination for new chunk files and manifest.json")
    export.add_argument("--representation", choices=("decoded", "stored"), default="decoded",
                        help="decoded removes XOR 0x69; stored preserves exact archive bytes")
    export.add_argument("--json", action="store_true", help="Print full JSON result")

    by_id = sub.add_parser("extract-id", help="Export one verified resource by directory type and ID")
    by_id.add_argument("input", help="ZIP, folder or MONKEY2.000 input")
    by_id.add_argument("--directory", choices=("DROO", "DSCR", "DSOU", "DCOS", "DCHR"),
                       required=True, help="Resource category using the established directory name")
    by_id.add_argument("--id", type=int, required=True, help="Resource ID within the chosen directory")
    by_id.add_argument("--output-dir", required=True, help="New output directory for chunk and manifest")
    by_id.add_argument("--representation", choices=("decoded", "stored"), default="decoded")
    by_id.add_argument("--json", action="store_true", help="Print full JSON result")
    music = sub.add_parser("music", help="Inventory and preserve native MI2 DOS sound renditions")
    music.add_argument("input", help="ZIP, game folder or MONKEY2.000 input")
    music.add_argument("--output-dir", required=True, help="New output directory")
    music.add_argument("--export", type=int, nargs="+", default=[], metavar="SOUND_ID")
    music.add_argument("--woodtick-trace", action="store_true",
                       help="Include the original archive's static Woodtick-to-Bar trace")
    labels = sub.add_parser("music-labels",
                            help="Name MI2 sounds from Special Edition cue tables and DOS scripts for the Workbench; "
                                 "for MI1, convert its MT-32/AdLib music to MIDI and add script context")
    labels.add_argument("input", help="MI2 or MI1 DOS game folder or ZIP")
    labels.add_argument("--output-dir", help="Index folder (default: the Workbench settings folder)")
    labels.add_argument("--edition", default="dos-vga", help="Catalogue edition the labels apply to")
    labels.add_argument("--cue-map", help="Special Edition cue map CSV (Bank, Stream, CueName)")
    labels.add_argument("--implementation", help="Special Edition MI2_MUSIC_IMPLEMENTATION.csv")
    labels.add_argument("--scripts", help="Script relationship catalogue JSON (for example the M4 room-script catalogue)")
    labels.add_argument("--descumm", help="descumm executable, to disassemble scripts instead of --scripts")
    labels.add_argument("--remaster-folder", help="Folder holding MusicOriginal.xwb and MusicNew.xwb")
    labels.add_argument("--vgmstream", help="vgmstream-cli executable for Special Edition playback")
    labels.add_argument("--special-edition-root",
                        help="MI1 only: folder to search (read-only) for MI1 Special Edition files")
    states = sub.add_parser("object-states",
                            help="Find object states the scripts set (descumm-aligned) for the Workbench")
    states.add_argument("input", help="MI2 or MI1 DOS game folder (or ZIP)")
    states.add_argument("--descumm", required=True, help="ScummVM Tools descumm executable")
    states.add_argument("--output-dir", help="Evidence folder (default: the Workbench settings folder)")
    states.add_argument("--workers", type=int, default=4, help="Parallel descumm processes")
    transparency = sub.add_parser("transparency-audit",
                                  help="Count transparent-index and see-through pixels of every object state")
    transparency.add_argument("input", help="MI1 or MI2 DOS game folder (or ZIP)")
    transparency.add_argument("--output", required=True, help="New JSON report (never overwritten)")
    transparency.add_argument("--markdown", help="New Markdown report (never overwritten)")
    transparency.add_argument("--room", type=int, action="append", default=[],
                              help="List every object state of this room in the Markdown report (repeatable)")
    kit_audit = sub.add_parser("room-kit-audit",
                               help="Audit every room's compiled kit against the scripts (resting pieces, "
                                    "conditional objects, overlapping sequences, stacked pieces)")
    kit_audit.add_argument("input", help="MI1 or MI2 DOS game folder (or ZIP)")
    kit_audit.add_argument("--evidence", required=True, help="object-states.json built for these game files")
    kit_audit.add_argument("--transparency", help="JSON from transparency-audit, to list its outliers per room")
    kit_audit.add_argument("--output", required=True, help="New Markdown report (never overwritten)")
    render_music = sub.add_parser("render-music", help="Render music-only MI2 DOS AdLib WAVs")
    render_music.add_argument("input", help="Directory containing MONKEY2.000 and MONKEY2.001")
    render_music.add_argument("--preset", choices=("woodtick",), default="woodtick")
    render_music.add_argument("--renderer", required=True, help="Instrumented Woodtick ScummVM executable")
    render_music.add_argument("--save", required=True, help="Verified room-7 ScummVM save")
    render_music.add_argument("--runtime-bin", help="Directory containing SDL2 and compiler runtime DLLs")
    render_music.add_argument("--output-dir", required=True, help="New destination directory")
    scene = sub.add_parser("scenes", help="Inspect per-room animation resource candidates (not playback)")
    scene.add_argument("input", help="Original DOS Monkey Island 2 ZIP, folder, or index file")
    scene.add_argument("--room", type=int, help="Show one room ID; omit for all rooms")
    scene.add_argument("--json", action="store_true", help="Print complete scene relationship JSON")
    scene.add_argument("--output", help="Write JSON report to a new file, without overwriting")
    verifier = sub.add_parser("verify-descumm",
        help="Verify SCUMM v5 object-state candidate offsets with external descumm")
    verifier.add_argument("input", help="Original DOS MI2 ZIP, folder, or MONKEY2.000 file")
    verifier.add_argument("--room", type=int, required=True, help="Room ID (0..255)")
    verifier.add_argument("--script", type=int, required=True, help="Room-local LSCR script ID (0..255)")
    verifier.add_argument("--object", type=int, required=True, help="Object ID (0..65535)")
    verifier.add_argument("--descumm", help="Path to official ScummVM Tools descumm executable; defaults to PATH")
    verifier.add_argument("--json", action="store_true", help="Print machine-readable report")
    verifier.add_argument("--output", help="Write report to a new JSON file; never overwrite")
    pictures = sub.add_parser("images", help="Decode one DOS MI2 OBIM object's image states (P2 experimental)")
    pictures.add_argument("input", help="ZIP, game folder or MONKEY2.000 input")
    pictures.add_argument("--room", type=int, required=True, help="Room ID")
    pictures.add_argument("--object", type=int, required=True, help="Object ID")
    pictures.add_argument("--output-dir", required=True, help="Folder for RGBA PNG states and separate mask PNGs")
    pictures.add_argument("--no-masks", action="store_true", help="Skip separate Z-plane mask PNG exports")
    pictures.add_argument("--json", action="store_true", help="Print complete JSON report")
    palette = sub.add_parser(
        "palette-probe",
        help="Export hypothetical room palette-cycle snapshots, NOT observed animation")
    palette.add_argument("input", help="Original DOS MI2 ZIP or game folder")
    palette.add_argument("--room", type=int, required=True)
    palette.add_argument("--ticks", nargs="+", type=int, required=True,
                         help="Synthetic update indices, e.g. 0 35 71 107; NOT milliseconds")
    palette.add_argument("--counter-increment", type=int, default=1,
                         help="Simulated timer counter units added on each update (default 1, not a real runtime measurement)")
    palette.add_argument("--output-dir", required=True, help="New non-overwriting PNG output folder")
    palette.add_argument("--json", action="store_true", help="Print JSON report")
    trace = sub.add_parser("verify-palette-trace",
        help="Compare externally recorded SCUMM palette state to source-based cycle simulation")
    trace.add_argument("input", help="Authorized MI2 archive, folder or index file")
    trace.add_argument("--room", type=int, required=True, help="Room ID 0..255")
    trace.add_argument("--trace", required=True, help="JSON trace captured after engine cyclePalette")
    trace.add_argument("--output", help="Write a new JSON verification report; never overwrite")
    trace.add_argument("--json", action="store_true", help="Print complete JSON")
    coverage = sub.add_parser(
        "palette-map",
        help="Export native-coordinate PNG masks for room CYCL palette-index coverage")
    coverage.add_argument("input", help="Original DOS MI2 game archive or directory")
    coverage.add_argument("--room", type=int, required=True, help="Room ID (0..255)")
    coverage.add_argument("--output-dir", required=True,
                          help="New folder for combined overlay, per-cycle masks and manifest")
    coverage.add_argument("--json", action="store_true", help="Print full JSON report")
    sequence = sub.add_parser(
        "palette-sequence",
        help="Export native indexed PNG frames using modeled palette rotations (not engine-verified timing)")
    sequence.add_argument("input", help="Original MI2 archive, game directory or index file")
    sequence.add_argument("--room", type=int, required=True)
    sequence.add_argument("--output-dir", required=True,
                          help="New folder for indexed frames, original CLUT and manifest")
    sequence.add_argument("--fps", type=int, default=30, help="Output playback FPS (1..60; default 30)")
    sequence.add_argument("--duration-seconds", type=int, default=4,
                          help="Whole-second duration; maximum 240 frames total")
    sequence.add_argument("--counter-rate", type=int, default=60,
                          help="ASSUMED palette counter units/second (default 60, room23 video estimate)")
    sequence.add_argument("--json", action="store_true", help="Print complete JSON export report")
    gif = sub.add_parser(
        "palette-gif",
        help="Export a play-once GIF preview from modeled room CYCL palette changes")
    gif.add_argument("input", help="Authorized original MI2 archive or game directory")
    gif.add_argument("--room", type=int, required=True, help="Room ID (0..255)")
    gif.add_argument("--output", required=True, help="New .gif output (JSON manifest written beside it)")
    gif.add_argument("--fps", type=int, default=30, help="Source sampling FPS (default 30)")
    gif.add_argument("--duration-seconds", type=int, default=4, help="Duration (default 4 seconds)")
    gif.add_argument("--counter-rate", type=int, default=60,
                     help="ASSUMED palette counter units/second; 60 derived from room-23 video")
    gif.add_argument("--json", action="store_true", help="Print detailed result as JSON")
    events = sub.add_parser(
        "palette-events",
        help="Export synthetic counter-unit palette events, original indexed PNG and CLUT")
    events.add_argument("input", help="Authorized original MI2 archive or game directory")
    events.add_argument("--room", type=int, required=True)
    events.add_argument("--counter-rate", type=int, default=60,
                        help="Assumed counter units per second (default 60, video-derived room 23)")
    events.add_argument("--duration-seconds", type=int, default=4)
    events.add_argument("--output-dir", required=True,
                        help="New folder for source PNG, original CLUT and timeline.json")
    events.add_argument("--json", action="store_true", help="Print complete JSON report")
    event_render = sub.add_parser(
        "render-events",
        help="Render native indexed PNG frames from a saved palette event bundle, no game archive")
    event_render.add_argument("bundle", help="Folder containing timeline.json and original indexed source")
    event_render.add_argument("--fps", type=int, default=30,
                              help="Sample existing event timeline at 1..60 frames/second")
    event_render.add_argument("--output-dir", required=True,
                              help="New folder for indexed PNG frames and render manifest")
    event_render.add_argument("--json", action="store_true",
                              help="Print complete result as JSON")
    event_gif = sub.add_parser(
        "render-event-gif",
        help="Export play-once GIF from saved palette event boundaries, no archive")
    event_gif.add_argument("bundle", help="Folder containing timeline.json and indexed source")
    event_gif.add_argument("--output", required=True,
                           help="New .gif path; .manifest.json is written beside it")
    event_gif.add_argument("--json", action="store_true",
                           help="Print complete result as JSON")
    engine_log = sub.add_parser(
        "import-scummvm-palette-log",
        help="Import a privately instrumented real-engine palette log to trace schema")
    engine_log.add_argument("raw_log", help="Completed SBP4 raw log from patched ScummVM")
    engine_log.add_argument("--resource-file", required=True,
                            help="The exact original MONKEY2.001 file used during capture")
    engine_log.add_argument("--engine-commit", required=True,
                            help="Full 40-character lowercase git rev-parse HEAD from ScummVM")
    engine_log.add_argument("--expected-source-sha256",
                            help="Optional expected fingerprint to prevent edition mixing")
    engine_log.add_argument("--output", required=True,
                            help="New trace JSON file; existing output is never overwritten")
    engine_log.add_argument("--json", action="store_true",
                            help="Print detailed import report")
    forensic = sub.add_parser(
        "analyze-room23-palette-log",
        help="Forensic phase-aware analysis of a Room 23 raw SBP4 log, including incomplete captures")
    forensic.add_argument("input", help="Authorized original DOS VGA MI2 ZIP, game folder or index file")
    forensic.add_argument("--raw-log", required=True, help="Actual unmodified SBP4 log from patched ScummVM")
    forensic.add_argument("--output", required=True, help="New JSON forensic report; no overwrites")
    forensic.add_argument("--json", action="store_true", help="Print entire forensic report")
    native = sub.add_parser("export-room23-capture", help="Export native background PNGs at SBP4 sample times")
    native.add_argument("input")
    native.add_argument("--raw-log", required=True)
    native.add_argument("--output-dir", required=True, help="New directory for frames, player and manifest")
    args = parser.parse_args(argv)
    if args.command == "wad":
        return _wad_command(args)
    if args.command in ("pak-list", "pak-extract"):
        return _pak_command(args)
    args.pak_source = None
    for field in ("input", "archive"):
        value = getattr(args, field, None)
        if isinstance(value, (str, Path)):
            from .kapl_pak import PakError
            from .pak_source import pak_input, resolve_source

            try:
                if pak_input(value) is None:
                    continue
                resolved, args.pak_source = resolve_source(value)
            except (PakError, OSError) as exc:
                print(f"ERROR {getattr(exc, 'code', 'PAK_OPEN_FAILED')}: {exc}", file=sys.stderr)
                return 2
            print(f"Using the classic files from {args.pak_source['pak']} "
                  f"({args.pak_source['language']}), copied to {resolved}", file=sys.stderr)
            setattr(args, field, type(value)(resolved) if isinstance(value, Path) else str(resolved))
    if args.command == "font-studio":
        from .font_studio import export_font

        try:
            mapping = json.loads(args.mapping.read_bytes()) if args.mapping else None
            report = export_font(args.archive, args.font, args.output_dir, formats=args.format,
                                 supplied_mapping=mapping, preview_codes=args.preview_codes)
        except (OSError, ValueError) as exc:
            print(f"Font Studio export failed: {exc}", file=sys.stderr)
            return 2
        print(f"Wrote {len(report['files'])} files to {args.output_dir}")
        return 0

    if args.command == "windows-fonts":
        from .font_package import export_windows_fonts
        from .game_archive import open_archive

        try:
            manifest = export_windows_fonts(open_archive(args.archive), args.output_dir,
                                            suggest_ascii=not args.private_use_only)
        except (OSError, ValueError) as exc:
            print(f"Windows font export failed: {exc}", file=sys.stderr)
            return 2
        for row in manifest["fonts"]:
            if row["status"] == "success":
                print(f"font {row['font_id']}: {row['file']} ({row['characters']} characters, "
                      f"{row['ascii_characters']} ASCII, crisp at {row['line_height_px']} px)")
            else:
                print(f"font {row['font_id']}: FAILED {row['error']}", file=sys.stderr)
        print(f"Wrote {manifest['summary']['success']} fonts to {args.output_dir}; "
              "right-click the .ttf files in Explorer and choose Install")
        return 0 if not manifest["summary"]["failed"] else 1

    if args.command == "batch":
        from .asset_batch import CATEGORIES, run_batch

        try:
            result = run_batch(args.archive, args.output_dir, categories=args.category or CATEGORIES,
                               media_manifests=args.media_manifest, script_audit=args.script_audit,
                               sampled=args.soundblaster, captures=args.audio_capture, resume=args.resume)
        except (KeyError, OSError, TypeError, ValueError) as exc:
            print(f"Batch failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "success" else 2
    if args.command == "scene":
        from .compiled_scene import load_scene
        from .inspector import InspectionError
        from .object_images import ImageDecodeError
        from .palette_probe import PaletteProbeError
        from .scene_compile import compile_scene, inspect_costume

        try:
            if args.scene_action == "verify-pixels":
                from .scene_verify import verify_scene

                comparison = verify_scene(args.input, args.references)
                print(json.dumps(comparison, indent=2))
                return 2 if comparison["mismatches"] else 0
            if args.scene_action == "verify-actor-trace":
                from .actor_trace import compare_actor_timeline, compare_actor_trace, parse_actor_log

                if args.timeline:
                    if args.scummvm_log is None or None in (args.room, args.actor) or args.animation is not None:
                        raise ValueError("--timeline requires --scummvm-log, --room and --actor without --animation")
                    log = args.scummvm_log.read_text(encoding="utf-8", errors="replace")
                    comparison = compare_actor_timeline(args.input, log, room=args.room, actor=args.actor)
                    print(json.dumps(comparison, indent=2))
                    return 2 if comparison["mismatches"] else 0

                if args.scummvm_log:
                    if None in (args.room, args.actor, args.animation):
                        raise ValueError("--scummvm-log requires --room, --actor and --animation")
                    trace = parse_actor_log(args.scummvm_log.read_text(encoding="utf-8", errors="replace"),
                                            room=args.room, actor=args.actor, animation=args.animation)
                else:
                    trace = json.loads(args.trace.read_text(encoding="utf-8"))
                comparison = compare_actor_trace(args.input, trace)
                print(json.dumps(comparison, indent=2))
                return 2 if comparison["mismatches"] else 0
            if args.scene_action == "inspect-costume":
                print(json.dumps(inspect_costume(args.input, args.costume), indent=2))
                return 0
            if args.scene_action == "compile":
                recipe = json.loads(args.recipe.read_text(encoding="utf-8"))
                manifest = compile_scene(args.input, recipe, args.output_dir)
                print(json.dumps({"status": "success", "manifest": str(manifest)}))
                return 0
            if args.scene_action == "media-manifest":
                from .scene_media import package_scene

                catalogue = json.loads(args.catalogue.read_bytes())
                print(json.dumps(package_scene(args.input, catalogue, args.output_dir), indent=2))
                return 0
            scene = load_scene(args.input)
            result = {"status": "success", "size": scene.size, "duration_ms": scene.duration_ms}
            if args.scene_action == "render":
                result["frames"] = scene.export_png(args.output_dir, args.fps)
            elif args.scene_action == "audit":
                from .scene_audit import audit_scene

                result.update(audit_scene(scene, args.fps))
            elif args.scene_action == "gif":
                from .scene_gif import export_scene_gif

                result.update(export_scene_gif(scene, args.output, args.fps, loop=args.loop))
        except (OSError, ValueError, TypeError, KeyError, ZeroDivisionError, ImportError,
                InspectionError, ImageDecodeError, PaletteProbeError) as exc:
            print(f"Scene failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result))
        return 0

    if args.command == "render-music":
        from .woodtick_render import render_woodtick

        try:
            report = render_woodtick(
                args.input, args.output_dir, renderer=args.renderer, save=args.save,
                runtime_bin=args.runtime_bin,
            )
        except (OSError, ValueError) as exc:
            print(f"Music rendering failed: {exc}", file=sys.stderr)
            return 1
        print(f"Rendered {report['seconds']:.2f}s of music-only AdLib audio to {args.output_dir}")
        return 0

    if args.command == "room-kit-audit":
        from .game_archive import open_archive
        from .room_objects import object_inventory
        from .room_kit_audit import audit_game, markdown as kit_markdown

        output = Path(args.output)
        if output.exists():
            print(f"Refusing to overwrite {output}", file=sys.stderr)
            return 1
        try:
            archive = open_archive(args.input)
            document = json.loads(Path(args.evidence).read_bytes())
            if (document.get("game"), document.get("edition")) != (archive.game, archive.edition):
                raise ValueError("The evidence file was built for another game or edition")
            transparency = json.loads(Path(args.transparency).read_bytes()) if args.transparency else None
            audit = audit_game(archive.game, archive.edition, object_inventory(archive, Path(args.input)),
                               document, transparency)
        except (ValueError, OSError, KeyError) as exc:
            print(f"Room kit audit failed: {exc}", file=sys.stderr)
            return 1
        output.write_text(kit_markdown(audit) + "\n", encoding="utf-8")
        print(f"{len(audit['rooms'])} rooms with findings; wrote {output}")
        return 0
    if args.command == "transparency-audit":
        from .game_archive import open_archive
        from .object_transparency_audit import audit_archive, markdown

        outputs = [Path(args.output)] + ([Path(args.markdown)] if args.markdown else [])
        existing = [str(path) for path in outputs if path.exists()]
        if existing:
            print(f"Refusing to overwrite {', '.join(existing)}", file=sys.stderr)
            return 1
        try:
            audit = audit_archive(open_archive(args.input))
        except (ValueError, OSError, KeyError) as exc:
            print(f"Transparency audit failed: {exc}", file=sys.stderr)
            return 1
        outputs[0].write_text(json.dumps(audit, indent=1) + "\n", encoding="utf-8")
        if args.markdown:
            outputs[1].write_text(markdown(audit, rooms=args.room) + "\n", encoding="utf-8")
        summary = audit["summary"]
        print(f"{summary['states']} object states: {summary['decoded']} decoded, {summary['failed']} failed; "
              f"flags {summary['flags'] or 'none'}")
        return 1 if summary["failed"] else 0
    if args.command == "object-states":
        from .object_states import build_evidence, default_folder, write_evidence

        exe = shutil.which(args.descumm) or (args.descumm if Path(args.descumm).is_file() else None)
        if exe is None:
            print(f"descumm was not found: {args.descumm}", file=sys.stderr)
            return 1
        try:
            document = build_evidence(args.input, exe, workers=max(1, args.workers))
            folder = args.output_dir or default_folder(document["game"], document["edition"])
            if folder is None:
                print("Pass --output-dir (no Workbench settings folder on this system)", file=sys.stderr)
                return 1
            path = write_evidence(document, folder)
        except (ValueError, OSError, KeyError) as exc:
            print(f"Object states failed: {exc}", file=sys.stderr)
            return 1
        summary = document["summary"]
        failed = summary["statuses"].get("failed", 0)
        print(f"Wrote {path}: {sum(summary['scripts'].values())} scripts ({failed} failed), "
              f"{summary['objects_referenced']} objects referenced, "
              f"{summary['entry_rooms_with_settled_states']} rooms with entry states, "
              f"{summary['sequences']} suggested sequences")
        loops = summary["counted_loops"]
        print(f"Counted loops: {loops['sequences']} loop sequences in {len(loops['rooms_with_sequences'])} rooms; "
              f"{loops['timed_variable_object_loops_resolved']} of {loops['timed_variable_object_loops']} timed "
              f"variable-object loops resolved, {loops['timed_variable_object_loops_unknown']} UNKNOWN")
        return 1 if failed else 0

    if args.command == "music-labels" and _is_mi1(args.input):
        from . import mi1_music
        from .object_states import build_evidence

        output = args.output_dir
        if output is None:
            root = os.environ.get("LOCALAPPDATA")
            if not root:
                print("Pass --output-dir (no Workbench settings folder on this system)", file=sys.stderr)
                return 1
            output = Path(root) / "ScummBucket" / "music-labels" / f"{mi1_music.GAME}-{mi1_music.EDITION}"
        try:
            evidence = build_evidence(args.input, args.descumm) if args.descumm else None
            search = None
            if args.special_edition_root:
                from .special_edition_labels import find_special_edition  # parked, opt-in only

                search = find_special_edition(args.special_edition_root)
            document = mi1_music.build_labels(args.input, output, evidence=evidence, special_edition_search=search)
        except (ValueError, OSError, KeyError) as exc:
            print(f"Music labels failed: {exc}", file=sys.stderr)
            return 1
        summary = document["summary"]
        print(f"Wrote {output}: {summary['midi_files']} MIDI previews, {summary['script_context']} sounds started "
              f"by scripts, pairs {summary['pairs']}, {len(document['midi_failures'])} MIDI failures")
        return 1 if document["midi_failures"] else 0

    if args.command == "music-labels":
        from .music_labels import audit_script_starts, build_labels

        output = args.output_dir
        if output is None:
            root = os.environ.get("LOCALAPPDATA")
            if not root:
                print("Pass --output-dir (no Workbench settings folder on this system)", file=sys.stderr)
                return 1
            output = Path(root) / "ScummBucket" / "music-labels" / f"monkey2-{args.edition}"
        try:
            starts = (audit_script_starts(args.input, args.descumm)
                      if args.scripts is None and args.descumm else None)
            document = build_labels(args.input, output, cue_map=args.cue_map, implementation=args.implementation,
                                    scripts=args.scripts, script_starts=starts, edition=args.edition,
                                    remaster_folder=args.remaster_folder, vgmstream=args.vgmstream)
        except (ValueError, OSError, KeyError) as exc:
            print(f"Music labels failed: {exc}", file=sys.stderr)
            return 1
        summary = document["summary"]
        print(f"Wrote {output}: {summary.get('named', 0)} named cues, {summary.get('script_context', 0)} "
              f"with script context, {summary.get('midi_files', 0)} MIDI previews")
        return 0

    if args.command == "music":
        try:
            report = music_inventory(args.input, args.output_dir, set(args.export), args.woodtick_trace)
        except (ValueError, OSError, StopIteration) as exc:
            print(f"Music extraction failed: {exc}", file=sys.stderr)
            return 1
        print(f"Wrote {len(report['sounds'])} sound slots to {args.output_dir}")
        return 0

    if args.command == "panorama":
        from .panorama import export_panorama
        report = export_panorama(args.input, args.output, args.room)
        print(f"{report['width']} x {report['height']}, {len(report['files'])} files in {args.output}")
        for diagnostic in report["diagnostics"]:
            print(diagnostic, file=sys.stderr)
        return 2 if report["diagnostics"] else 0

    if args.command == "export-room23-capture":
        from .room23_export import export_room23
        try:
            manifest = export_room23(args.input, args.raw_log, args.output_dir)
        except Exception as exc:
            print(f"Room 23 export failed: {exc}", file=sys.stderr)
            return 2
        print(f"Exported {len(manifest['frames'])} samples into {args.output_dir}")
        return 0

    if args.command == "analyze-room23-palette-log":
        report = analyze_room23_capture(args.input, args.raw_log)
        try:
            with open(args.output, "x", encoding="utf-8") as output_file:
                json.dump(report, output_file, indent=2)
                output_file.write("\n")
        except OSError as exc:
            print(f"ERROR OUTPUT_WRITE_FAILED: {type(exc).__name__}: {exc}",
                  file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            evidence = report.get("evidence") or {}
            print(f"Room 23 raw palette research: {report['status']}")
            print(f"Clock-segment cycle samples matching: {evidence.get('samples_matching_cycling', 0)} "
                  f"/ {evidence.get('sample_count', 0)}; "
                  f"held-out full-palette matches: {evidence.get('heldout_samples_matching', 0)}")
            replay = evidence.get("continuous_scheduler")
            if replay:
                print(f"Continuous scheduler: {replay['status']}, "
                      f"{replay.get('heldout_matches', 0)} / {replay['heldout_samples']} "
                      "held-out full palettes match")
            print("Capture completion is reported separately. An incomplete trace "
                  "never becomes a complete capture through phase alignment.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "import-scummvm-palette-log":
        report = import_scummvm_palette_log(
            args.raw_log, args.resource_file, args.output,
            engine_commit=args.engine_commit,
            expected_source_sha256=args.expected_source_sha256)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"ScummVM palette log import: {report['status']}")
            print(f"Samples: {report['samples']}; output: {report['output']}")
            print("Captured palette/timer values are external evidence, not "
                  "an authenticated engine execution or completed fidelity test.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "render-event-gif":
        report = export_palette_event_gif(args.bundle, args.output)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            summary = report.get("summary", {})
            print(f"Palette event GIF: {report['status']} ({args.bundle})")
            print(f"GIF frames: {summary.get('gif_frames_written', 0)} "
                  f"from {summary.get('original_event_ticks', 'unknown')} saved event ticks; "
                  f"visible boundaries: {summary.get('visible_event_boundaries', 'unknown')}")
            print(f"Output: {report['output']}")
            print(f"Manifest: {report['manifest']}")
            print("Source data: saved event bundle only; no game archive reopened.")
            print("Timing: synthetic palette events, not an observed engine clock; "
                  "GIF plays once.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "render-events":
        report = render_palette_event_bundle(
            args.bundle, args.output_dir, fps=args.fps)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            sampling = report.get("sampling", {})
            print(f"Palette event rendering: {report['status']} ({args.bundle})")
            print(f"Frames: {report['frames_written']} at {args.fps} fps; "
                  f"intermediate states not sampled: "
                  f"{sampling.get('event_states_not_sampled', 'unknown')}")
            print(f"Output: {report['output_dir']}")
            print("Source data: event bundle only; no original archive reopened.")
            print("Timing is replayed from the synthetic event model, "
                  "not an observed ScummVM engine clock.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "palette-events":
        report = export_palette_events(
            args.input, args.output_dir, room_id=args.room,
            counter_rate=args.counter_rate,
            duration_seconds=args.duration_seconds)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            summary = ((report.get("timeline") or {}).get("summary") or {})
            print(f"Palette event bundle: {report['status']} ({args.input})")
            print(f"Room {args.room}: {summary.get('event_ticks', 0)} model event ticks, "
                  f"{summary.get('modeled_cycle_rotations', 0)} rotations, "
                  f"{summary.get('background_pixels_in_cycled_index_ranges', 0)} "
                  "source pixel positions in cycle ranges")
            print(f"Timing: {report['timing']['model']}; "
                  "engine update cadence unverified, not a playback recording")
            print(f"Output: {report['output_dir']}")
            print("Indexed PNG, original RGB CLUT and replayable JSON timeline; "
                  "other scene mechanisms excluded.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "palette-gif":
        report = export_palette_gif(
            args.input, args.output, room_id=args.room,
            fps=args.fps, duration_seconds=args.duration_seconds,
            counter_rate=args.counter_rate)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            summary = report["summary"]
            print(f"Palette GIF: {report['status']} ({args.input})")
            print(f"Room {args.room}: {summary['gif_frames_written']} GIF frames "
                  f"from {summary['source_frames_sampled']} sampled frames; "
                  f"{summary['unique_visual_states']} unique visual states")
            print(f"{summary['palette_rotation_events']} modeled rotation events; "
                  f"{summary['cycle_definitions']} source CYCL definitions; "
                  f"{summary['unique_source_cycle_pixels']} covered background pixels")
            print(f"Output: {report['output']}")
            print(f"Manifest: {report['manifest']}")
            print(f"Timing: {report['timing']['model']}; no verified engine clock "
                  "or seamless loop. GIF plays once.")
            print("GIF is a preview; indexed background, masks and game scripts "
                  "remain separate source mechanisms.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "palette-sequence":
        report = export_palette_sequence(
            args.input, args.output_dir, room_id=args.room,
            fps=args.fps, duration_seconds=args.duration_seconds,
            counter_rate=args.counter_rate)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Palette animation sequence: {report['status']} ({args.input})")
            summary = report["summary"]
            print(f"Room {args.room}: {summary['frames_written']}/"
                  f"{summary['frames_requested']} frames at {args.fps} fps, "
                  f"{summary['cycle_records']} cycles, "
                  f"{summary['unique_cycled_source_pixels']} source pixel positions")
            print(f"Timing: {report['timing']['model']}; "
                  f"assumed {args.counter_rate} counter units/second")
            print("Frames are lossless indexed PNGs with changing PLTE chunks. "
                  "The original indexed background and CLUT are exported separately.")
            print("Not engine-clock verified; actor/object overlays, scene masks "
                  "and script changes are not included.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "palette-map":
        report = export_cycle_coverage(
            args.input, args.output_dir, room_id=args.room)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Palette-cycle pixel map: {report['status']} ({args.input})")
            summary = report["summary"]
            print(f"Room {args.room}: {summary.get('cycle_records', 0)} cycle definitions, "
                  f"{summary.get('union_pixel_count', 0)} unique indexed-background "
                  "pixel positions covered")
            for cycle in summary.get("cycles", []):
                print(f"  Cycle {cycle['id']}: colors "
                      f"{cycle['start_color']}-{cycle['end_color']}, "
                      f"pixels={cycle['native_pixel_count']}, "
                      f"bounds={cycle['native_bounds_xyxy_inclusive']}")
            print("Coordinate coverage only; runtime behavior, timing and "
                  "other animation mechanisms remain unverified.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "verify-palette-trace":
        report = verify_palette_trace(args.input, args.trace, room_id=args.room)
        if args.output:
            try:
                with open(args.output, "x", encoding="utf-8") as f:
                    json.dump(report, f, indent=2)
                    f.write("\n")
            except OSError as exc:
                print(f"ERROR OUTPUT_WRITE_FAILED: {type(exc).__name__}: {exc}",
                      file=sys.stderr)
                return 2
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            summary = report.get("result") or {}
            print(f"External palette trace comparison: {report['status']} ({args.input})")
            print(f"Room {args.room}: {summary.get('samples_checked', 0)} samples, "
                  f"{summary.get('samples_matched', 0)} matches, "
                  f"{summary.get('samples_mismatched', 0)} mismatches")
            print("This checks user-supplied palette state, not screenshot pixels, "
                  "trace authenticity, or playback timing.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: "
                      f"{issue['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "palette-probe":
        report = palette_probe(
            args.input, args.output_dir, room_id=args.room, ticks=args.ticks,
            counter_increment=args.counter_increment)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Palette probe: {report['status']} ({args.input})")
            print(f"Room {args.room}, counter increment {args.counter_increment} per update: "
                  f"{report['summary']['snapshots']} hypothetical PNG snapshots, "
                  f"{report['summary']['cycle_records']} cycle records, "
                  f"{report['summary']['visible_cycle_pixels']} background pixel positions "
                  "using cycled palette indices")
            for snapshot in report["snapshots"]:
                print(f"  Synthetic update {snapshot['synthetic_update_index']} "
                      f"(cumulative counter units {snapshot['cumulative_counter_units']}): "
                      f"{snapshot['visible_changed_pixels_vs_initial']} visually changed "
                      f"pixel positions vs initial, {snapshot['cycle_rotation_events']} "
                      "cycle rotation events")
            print("These are synthetic palette updates; real gameplay execution "
                  "and timing remain unverified.")
            for issue in report["diagnostics"]:
                print(f"{issue['severity'].upper()} {issue['code']}: {issue['message']}",
                      file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "images":
        report = export_object_images(
            args.input, args.output_dir, room_id=args.room,
            object_id=args.object, include_masks=not args.no_masks)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Image-state export: {report['status']} ({args.input})")
            print("State outcomes: " + ", ".join(
                f"{k}={v}" for k, v in report["summary"].items()))
            print("Output: RGBA state images and separate Z-plane masks; "
                  "pixel fidelity vs ScummVM NOT verified")
            for diag in report["diagnostics"]:
                print(f"{diag['severity'].upper()} {diag['code']}: {diag['message']}",
                      file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "verify-descumm":
        report = verify_descumm(args.input, room_id=args.room, script_id=args.script,
                                object_id=args.object, descumm=args.descumm)
        if args.output:
            try:
                with open(args.output, "x", encoding="utf-8") as f:
                    json.dump(report, f, indent=2)
                    f.write("\n")
            except OSError as exc:
                print(f"ERROR OUTPUT_WRITE_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
                return 2
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            counts = report["summary"]
            print(f"External disassembly verification: {report['status']} ({args.input})")
            print(f"Room {args.room}, LSCR {args.script}, object {args.object}: "
                  f"patterns={counts['candidates']}, "
                  f"confirmed instruction starts={counts['confirmed_opcode_starts']}, "
                  f"not emitted={counts['not_emitted']}, conflicts={counts['opcode_conflicts']}")
            print("This verifies instruction boundaries only, not runtime execution or animation timing.")
            for item in report["candidates"]:
                print(f"  0x{item['source_offset']:08X} {item['operation_candidate']}: "
                      f"{item['disassembly_status']}")
            for d in report["diagnostics"]:
                print(f"{d['severity'].upper()} {d['code']}: {d['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command in ("extract", "extract-id"):
        if args.command == "extract-id":
            report = extract(args.input, args.output_dir, directory=args.directory,
                             resource_id=args.id, representation=args.representation)
        else:
            report = extract(args.input, args.output_dir, room_id=args.room,
                             tag=args.tag, representation=args.representation)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Extraction: {report['status']} ({args.input})")
            print("Chunk outcomes: " + ", ".join(f"{k}={v}" for k, v in report["summary"].items()))
            print("Decoded images / animations / audio: 0 (raw chunk export only)")
            for d in report["diagnostics"]:
                print(f"{d['severity'].upper()} {d['code']}: {d['message']}", file=sys.stderr)
        return 0 if report["status"] == "success" else 2

    if args.command == "scenes":
        report = inspect(args.input)
        if args.room is not None and not 0 <= args.room <= 255:
            report["diagnostics"].append(
                {"severity": "error", "code": "SCENE_ROOM_INVALID",
                 "message": "Room must be in 0..255", "source": str(args.input),
                 "offset": None, "tag": None, "resource_id": args.room})
            report["status"] = "failed"
        scenes = report.get("scene_inventory", {}).get("rooms", [])
        if args.room is not None and report["status"] != "failed":
            scenes = [r for r in scenes if r["room_id"] == args.room]
            if not scenes:
                report["diagnostics"].append(
                    {"severity": "error", "code": "SCENE_ROOM_NOT_FOUND",
                     "message": f"No scene inventory for room {args.room}",
                     "source": str(args.input), "offset": None, "tag": "ROOM",
                     "resource_id": args.room})
                report["status"] = "failed"
        result = {"schema_version": "0.1", "operation": "scene_candidates",
                  "status": report["status"], "input": report["input"],
                  "selection": {"room_id": args.room},
                  "summary": report.get("scene_inventory", {}).get("summary", {}),
                  "rooms": scenes, "diagnostics": report["diagnostics"],
                  "interpretation": "Resource relationships only; no script control or animation playback verified"}
        if args.output:
            try:
                with open(args.output, "x", encoding="utf-8") as f:
                    json.dump(result, f, indent=2)
                    f.write("\n")
            except OSError as exc:
                print(f"ERROR OUTPUT_WRITE_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
                return 2
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"Scene inventory: {result['status']} ({args.input})")
            for room in scenes:
                pairs = sum(o["status"] == "paired" for o in room["objects"])
                candidates = sum(o["background_animation_candidate"] for o in room["objects"])
                hit_count = len(room.get("script_state_candidates", []))
                print(f"Room {room['room_id']:03d}: objects={pairs} paired, "
                      f"multistate candidates={candidates}, "
                      f"palette cycle records={len(room['palette_cycles'])}, "
                      f"local script chunks={len(room['local_script_chunks'])}, "
                      f"state opcode byte-pattern candidates={hit_count}")
                if args.room is not None:
                    for obj in room["objects"]:
                        hits = [hit for hit in room.get("script_state_candidates", [])
                                if hit["object_id"] == obj["object_id"]]
                        if hits:
                            draws = sum(x["operation_candidate"] == "drawObject" for x in hits)
                            sets = sum(x["operation_candidate"] == "setState" for x in hits)
                            scripts = sorted({x["script_id"] for x in hits if x["script_id"] is not None})
                            print(f"  Object {obj['object_id']}: drawObject={draws}, "
                                  f"setState={sets}, local scripts={scripts} "
                                  f"(byte patterns only; instruction alignment unverified)")
            print("Note: candidates do not establish active animation or script control.")
            for d in report["diagnostics"]:
                print(f"{d['severity'].upper()} {d['code']}: {d['message']}", file=sys.stderr)
        return 0 if result["status"] == "success" else 2

    from .game_archive import inspect_game

    report = inspect_game(args.input)
    if args.pak_source:
        report["pak_source"] = args.pak_source
    if args.output:
        try:
            with open(args.output, "x", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
                f.write("\n")
        except OSError as exc:
            print(f"ERROR OUTPUT_WRITE_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Inspection: {report['status']} ({args.input})")
        if report["detected_game"] and report["detected_game"]["id"] == "monkey":
            print("Game: monkey; edition: dos-vga-floppy; SCUMM v4")
            for label in ("counts", "statuses"):
                print(label.capitalize() + ": " + ", ".join(
                    f"{key}={value}" for key, value in report["resources"][label].items()))
        elif report["detected_game"]:
            r = report["resources"]
            print(f"Game: {report['detected_game']['id']}; rooms: {r['room_count']}; "
                  f"cycles: {r['cycle_count']} in {r['rooms_with_cycles']} rooms; "
                  f"multi-state OBIM: {r['multistate_object_images']}")
            links = report.get("directory_links", {}).get("summary")
            if links:
                print("Directory references: " + ", ".join(f"{k}={v}" for k, v in links.items()))
            print("Decoded/exported assets: 0 (inventory only)")
        for d in report["diagnostics"]:
            print(f"{d['severity'].upper()} {d['code']}: {d['message']}", file=sys.stderr)
    return 0 if report["status"] == "success" else 2


def _wad_command(args):
    from .doom_wad import Wad, inventory

    try:
        report = inventory(Wad.open(args.wad))
        if args.output:
            with open(args.output, "x", encoding="utf-8") as handle:
                json.dump(report, handle, indent=2)
    except (OSError, ValueError) as exc:
        print(f"ERROR WAD_READ_FAILED: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        source = report["sources"][0]
        print(f"WAD: {source['label']} ({source['size']:,} bytes, SHA-256 {source['sha256']})")
        print(f"Game: {report['title']}; edition: {report['edition']}"
              + ("" if report["recognised_edition"] else " (this exact file is not in the list of known releases)"))
        for row in report["counts"]:
            print(f"  {row['kind']}: {row['count']:,} {row['status']}")
    for row in report["problems"]:
        if row["status"] == "failed":
            print(f"FAILED {row['name']} (entry {row['index']}): {row['reason']}", file=sys.stderr)
    return 0 if report["status"] == "success" else 2


def _pak_command(args):
    from .kapl_pak import PakError, file_sha256, read_pak
    from .pak_source import classic_report, extract_classic, find_pak

    try:
        path = args.pak
        if path.is_dir():
            path = find_pak(path)
            if path is None:
                raise PakError("PAK_NOT_FOUND", f"No monkey1.pak or monkey2.pak directly inside {args.pak}")
        pak = read_pak(path)
        if args.command == "pak-list":
            report = classic_report(pak, hashes=not args.no_hash)
            if args.output:
                with open(args.output, "x", encoding="utf-8") as handle:
                    json.dump(report, handle, indent=2)
            if args.json:
                print(json.dumps(report, indent=2))
                return 0
            print(f"Pak: {pak.path} ({pak.file_size:,} bytes, KAPL {pak.header.version}, {len(pak.entries)} entries)")
            print("Entries by top-level folder: " + ", ".join(f"{k}={v}" for k, v in report["by_top_level"].items()))
            print(f"Classic languages: {', '.join(report['languages']) or 'none'}")
            for row in report["classic_files"]:
                match = {True: "matches the verified DOS VGA file", False: "differs from the verified DOS VGA file",
                         None: "no verified reference"}[row["matches_verified_dos_vga"]]
                print(f"  {row['entry']}: {row['size']:,} bytes at offset {row['offset']}, "
                      f"{'compressed' if row['compressed'] else 'stored'}"
                      + (f", SHA-256 {row['sha256']}" if "sha256" in row else "") + f" ({match})")
                if row.get("matches_owner_mi1_floppy") is not None:
                    print("    " + ("matches" if row["matches_owner_mi1_floppy"] else "differs from")
                          + " the owner's MI1 DOS VGA floppy file of that name")
                for found in row.get("probe", {}).get("plausible", []):
                    print(f"    XOR {found['xor_key']}, {found['layout']} blocks: "
                          + ", ".join(f"{b['tag']}({b['size']})" for b in found["first_blocks"][:8]))
                if "probe" in row and not row["probe"]["plausible"]:
                    print(f"    no SCUMM block layout recognised; first bytes {row['probe']['first_bytes']}")
            return 0
        before = file_sha256(pak.path)
        language, records = extract_classic(pak, args.output_dir, language=args.language, files=args.file)
        after = file_sha256(pak.path)
    except (PakError, OSError) as exc:
        print(f"ERROR {getattr(exc, 'code', 'PAK_OPEN_FAILED')}: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {len(records)} classic file(s) ({language}) to {args.output_dir}")
    for row in records:
        print(f"  {row['file']}: {row['size']:,} bytes from offset {row['offset']}, SHA-256 {row['sha256']}"
              + (" (matches the verified DOS VGA file)" if row["matches_verified_dos_vga"] else ""))
    print(f"Pak SHA-256 before and after: {before} / {after}")
    if before != after:
        print("ERROR PAK_CHANGED: the pak changed while it was read", file=sys.stderr)
        return 2
    return 0


def _is_mi1(source):
    from .archive_v4 import V4Archive

    try:
        return V4Archive.open(Path(source)) is not None
    except (OSError, ValueError):
        return False
