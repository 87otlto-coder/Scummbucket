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


def json_payload(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def export_audio_manifest(catalogue, captures, output, *, evidence_only=False):
    validate_catalogue(catalogue)
    sounds = {asset["key"]: asset["metadata"] for asset in catalogue["assets"] if asset["kind"] == "sound"}
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    links = {}
    results = []
    for directory in captures:
        directory = Path(directory).resolve()
        manifest = json.loads((directory / "manifest.json").read_bytes())
        if manifest["archive_sources"] != catalogue["sources"]:
            raise ValueError("Audio capture and catalogue archive provenance differ")
        renderer = manifest["renderer_sha256"]
        if not DIGEST.fullmatch(renderer):
            raise ValueError("Capture renderer SHA-256 is invalid")
        wav = None
        if not evidence_only and manifest.get("mode") != "trace-only":
            wav = confined_path(directory, manifest["wav"])
            wav_hash = digest_file(wav)
        evidence = audit_capture(directory)
        key = asset_key("sound", evidence["sound"])
        matches = [r for r in sounds.get(key, {}).get("renditions", []) if r["tag"] == evidence["rendition_tag"]]
        if len(matches) != 1 or not DIGEST.fullmatch(matches[0]["sha256"]):
            raise ValueError(f"Capture has no unique native rendition in {key}")
        driver = evidence["hardware"]
        evidence.update(schema="scummbucket-audio-evidence/1", renderer_sha256=renderer,
                        console_sha256=digest_file(directory / "console.log"),
                        catalogue_rendition_sha256=matches[0]["sha256"])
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
    media = {"schema": "scummbucket-media-input/1", "media": [links[key] for key in sorted(links)]}
    manifest = json_payload(media)
    status = publish_file(output / "media.json", BytesIO(manifest), sha256(manifest).hexdigest())
    return {"media_manifest": "media.json", "manifest_status": status, "captures": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("capture", type=Path, nargs="+")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--evidence-only", action="store_true")
    args = parser.parse_args()
    try:
        result = export_audio_manifest(json.loads(args.catalogue.read_bytes()), args.capture,
                                       args.output_dir, evidence_only=args.evidence_only)
    except (KeyError, OSError, TypeError, ValueError, wave.Error) as exc:
        parser.exit(2, f"Audio media export failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
