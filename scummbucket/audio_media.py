"""Link verified playback-boundary evidence and optional WAVs to sound records."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import wave

from .asset_catalogue import asset_key, validate_catalogue
from .asset_media import DIGEST, confined_path, digest_file, publish_file
from .audio_runtime_audit import audit_capture
from .music import parse_sbl, sound_rendition_chunks
from .scene_compile import read_archive


def json_payload(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def audit_soundblaster(data, entry, wav_path):
    start = entry["source_offset"]
    _, chunks = sound_rendition_chunks(data, start, start + entry["byte_length"])
    samples = [(first, last) for tag, first, last in chunks if tag == b"SBL "]
    if len(samples) != 1:
        raise ValueError("Expected exactly one native Sound Blaster rendition")
    first, last = samples[0]
    metadata, pcm = parse_sbl(data, first, last)
    with wave.open(str(wav_path), "rb") as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes(), wav.getcomptype()) != (
                1, 1, metadata["sample_rate"], len(pcm), "NONE"):
            raise ValueError("Sound Blaster WAV geometry differs from native PCM")
        if wav.readframes(len(pcm)) != pcm:
            raise ValueError("Sound Blaster WAV sample bytes differ from native PCM")
    return {"sound": entry["id"], "hardware": "soundblaster", "rendition_tag": "SBL ",
            "sample_rate": metadata["sample_rate"], "sample_count": len(pcm),
            "pcm_sha256": metadata["pcm_sha256"], "archive_sample_offset": metadata["sample_offset"],
            "archive_rendition_sha256": sha256(data[first:last]).hexdigest(),
            "signal_evidence": "archive_sample_bytes", "natural_end_verified": False,
            "capture_kind": "native_sample"}


def capture_kind(evidence):
    if evidence.get("capture_context") == "saved":
        return "contextual_preview"
    if evidence["natural_end_verified"] and evidence["trailing_zero_pcm_frames"]:
        return "complete_track"
    if evidence["loop_traversals"]:
        return "loop"
    return "default_path_preview"


def same_archives(first, second):
    """True when two provenance lists describe the same original files, wherever each copy lies."""
    from .asset_library import source_fingerprints

    if first == second:
        return True
    try:
        return source_fingerprints(first) == source_fingerprints(second)
    except ValueError:
        return False


def verified_capture(directory, sources, *, evidence_only=False):
    directory = Path(directory).resolve()
    manifest = json.loads((directory / "manifest.json").read_bytes())
    if not same_archives(manifest["archive_sources"], sources):
        raise ValueError("Audio capture and catalogue archive provenance differ")
    renderer = manifest["renderer_sha256"]
    if not DIGEST.fullmatch(renderer):
        raise ValueError("Capture renderer SHA-256 is invalid")
    wav = wav_hash = None
    if not evidence_only and manifest.get("mode") != "trace-only":
        wav = confined_path(directory, manifest["wav"])
        wav_hash = digest_file(wav)
    evidence = audit_capture(directory)
    evidence.update(renderer_sha256=renderer, console_sha256=digest_file(directory / "console.log"))
    if "rendition_recovery" in manifest:
        evidence["rendition_recovery"] = manifest["rendition_recovery"]
    if wav is not None:
        evidence["capture_context"] = "saved" if manifest.get("save_sha256") else "standalone"
        evidence["capture_kind"] = capture_kind(evidence)
    return evidence, wav, wav_hash


def export_audio_manifest(catalogue, captures, output, *, evidence_only=False, archive=None, sampled=(),
                          inspection=None):
    validate_catalogue(catalogue)
    sounds = {asset["key"]: asset["metadata"] for asset in catalogue["assets"] if asset["kind"] == "sound"}
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    links = {}
    results = []

    def record(evidence, wav, wav_hash):
        key = asset_key("sound", evidence["sound"])
        matches = [r for r in sounds.get(key, {}).get("renditions", []) if r["tag"] == evidence["rendition_tag"]]
        if len(matches) != 1 or not DIGEST.fullmatch(matches[0]["sha256"]):
            raise ValueError(f"Capture has no unique native rendition in {key}")
        checksum = matches[0]["sha256"]
        if evidence.get("rendition_recovery") != matches[0].get("recovery"):
            raise ValueError(f"Capture recovery provenance differs from {key}")
        if evidence.get("archive_rendition_sha256", checksum) != checksum:
            raise ValueError(f"Sound Blaster rendition checksum differs from {key}")
        driver = evidence["hardware"]
        evidence.update(schema="scummbucket-audio-evidence/1", catalogue_rendition_sha256=checksum)
        token = sha256(json_payload(evidence)).hexdigest()[:16]
        written = {}
        if wav is not None:
            role = f"audio_{driver}_{token}"
            name = f"{key.replace(':', '-')}-{role}.wav"
            with wav.open("rb") as stream:
                written[role] = publish_file(output / name, stream, wav_hash)
            links[key, role] = {"key": key, "role": role, "path": name, "sha256": wav_hash}
            evidence["audio"] = {"role": role, "sha256": wav_hash}
        role = f"audio_evidence_{driver}_{token}"
        name = f"{key.replace(':', '-')}-{role}.json"
        payload = json_payload(evidence)
        expected = sha256(payload).hexdigest()
        written[role] = publish_file(output / name, BytesIO(payload), expected)
        links[key, role] = {"key": key, "role": role, "path": name, "sha256": expected}
        results.append({"key": key, "hardware": driver, "files": written})

    for directory in captures:
        evidence, wav, wav_hash = verified_capture(directory, catalogue["sources"], evidence_only=evidence_only)
        record(evidence, wav, wav_hash)
    if sampled:
        if archive is None and inspection is None:
            raise ValueError("Sound Blaster verification requires an archive")
        report, data = inspection if inspection is not None else read_archive(archive)
        if report["sources"] != catalogue["sources"]:
            raise ValueError("Sound Blaster archive and catalogue provenance differ")
        entries = {entry["id"]: entry for entry in report["directory_links"]["entries"]
                   if entry["directory"] == "DSOU" and entry["status"] == "linked"}
        for sound, wav in sampled:
            wav = Path(wav).resolve()
            wav_hash = None if evidence_only else digest_file(wav)
            sound_id = int(sound)
            if sound_id not in entries:
                raise ValueError(f"No linked sound resource {sound_id}")
            evidence = audit_soundblaster(data, entries[sound_id], wav)
            record(evidence, None if evidence_only else wav, wav_hash)
    media = {"schema": "scummbucket-media-input/1", "sources": catalogue["sources"],
             "media": [links[key] for key in sorted(links)]}
    manifest = json_payload(media)
    status = publish_file(output / "media.json", BytesIO(manifest), sha256(manifest).hexdigest())
    return {"media_manifest": "media.json", "manifest_status": status, "captures": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("capture", type=Path, nargs="*")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--evidence-only", action="store_true")
    parser.add_argument("--archive", type=Path, help="Archive used to verify Sound Blaster samples")
    parser.add_argument("--soundblaster", nargs=2, action="append", metavar=("SOUND_ID", "WAV"), default=[])
    args = parser.parse_args()
    if not args.capture and not args.soundblaster:
        parser.error("Supply a capture directory or --soundblaster SOUND_ID WAV")
    if args.soundblaster and args.archive is None:
        parser.error("--soundblaster requires --archive")
    try:
        result = export_audio_manifest(json.loads(args.catalogue.read_bytes()), args.capture,
                                       args.output_dir, evidence_only=args.evidence_only,
                                       archive=args.archive, sampled=args.soundblaster)
    except (KeyError, OSError, TypeError, ValueError, wave.Error) as exc:
        parser.exit(2, f"Audio media export failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
