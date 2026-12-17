"""Release consistency checks and notes, from CHANGELOG.md and scummbucket/__init__.py.

  python -I packaging/windows/release_notes.py check [--tag v0.1.0] [--released]
  python -I packaging/windows/release_notes.py notes --output notes.md

`check` fails when the version is malformed, the changelog has no section for it, a tag does not
equal `v<version>`, or (with --released, used for tag builds) the section has no release date.
Standard library only.
"""
import argparse
import ast
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)((a|b|rc)\d+)?$")
HEADING = re.compile(r"^## \[(?P<version>[^\]]+)\](?: - (?P<date>.+))?\s*$")


def read_version(root=ROOT):
    """The version string assigned in scummbucket/__init__.py, read without importing it."""
    tree = ast.parse((Path(root) / "scummbucket" / "__init__.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "__version__" for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("scummbucket/__init__.py assigns no __version__")


def changelog_section(text, version):
    """Return (date or None, body) of the changelog section for version; None if there is none."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = HEADING.match(line)
        if match and match["version"] == version:
            body = []
            for following in lines[index + 1:]:
                if HEADING.match(following):
                    break
                body.append(following)
            return match["date"], "\n".join(body).strip()
    return None


def problems(version, changelog_text, *, tag=None, released=False):
    found = []
    if not VERSION.match(version):
        found.append(f"version {version!r} is not X.Y.Z or X.Y.Z(a|b|rc)N")
    section = changelog_section(changelog_text, version)
    if section is None:
        found.append(f"CHANGELOG.md has no '## [{version}]' section")
    elif released and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", (section[0] or "").strip()):
        found.append(f"CHANGELOG.md section {version} has no release date (## [{version}] - YYYY-MM-DD)")
    if tag is not None and tag != f"v{version}":
        found.append(f"tag {tag!r} does not match version {version!r} (expected v{version})")
    return found


def is_prerelease(version):
    match = VERSION.match(version)
    return bool(match and match[4])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check")
    check.add_argument("--tag")
    check.add_argument("--released", action="store_true")
    notes = sub.add_parser("notes")
    notes.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    version = read_version()
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if args.command == "check":
        found = problems(version, changelog, tag=args.tag, released=args.released)
        for problem in found:
            print(f"ERROR {problem}", file=sys.stderr)
        if not found:
            print(f"ScummBucket {version}: version, changelog" + (" and tag" if args.tag else "") + " agree"
                  + (" (pre-release)" if is_prerelease(version) else ""))
        return 1 if found else 0
    section = changelog_section(changelog, version)
    if section is None:
        print(f"ERROR CHANGELOG.md has no '## [{version}]' section", file=sys.stderr)
        return 1
    args.output.write_text(section[1] + "\n", encoding="utf-8")
    print(f"Wrote release notes for {version} to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
