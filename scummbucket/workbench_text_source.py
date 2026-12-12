"""Font packages as Create layer sources (no Tk; tested).

A text layer's ``source`` is the SHA-256 of its font package file, the same way other layers name
the catalogue they come from. Projects save ``{"kind": "font-package", "path", "sha256", "game",
"edition"}`` and find the file again at its saved path or beside the project.
"""

from dataclasses import dataclass, field
import json
from pathlib import Path

from .asset_library import AssetId
from .font_package import read_package
from .text_layer import sequence as text_sequence

KIND = "font-package"
ROLE = "text"


@dataclass
class FontPackageSource:
    path: Path
    package: dict
    digest: str
    sequences: dict = field(default_factory=dict)
    records: dict = field(default_factory=dict)
    library = None

    @classmethod
    def open(cls, path):
        package, digest = read_package(path)
        return cls(Path(path).resolve(), package, digest)

    @property
    def identity(self):
        origin = self.package["provenance"]
        return origin["game"], origin["edition"]

    @property
    def asset(self):
        origin = self.package["provenance"]
        return AssetId(origin["game"], origin["edition"], f"font:{origin['font_id']}")

    def descriptor(self):
        game, edition = self.identity
        return {"kind": KIND, "game": game, "edition": edition, "sha256": self.digest}

    def project_ref(self):
        return {"path": str(self.path), **self.descriptor()}

    def record(self, asset):
        return {"kind": "font", "metadata": {"name": self.package.get("name")}, "media": [],
                "semantics": {"display_name": self.package.get("name") or asset.key}}

    def has_role(self, asset, role):
        return role == ROLE

    def selection(self, asset, role):
        raise ValueError("Text layers are drawn from their own text settings")

    def text_selection(self, layer):
        key = json.dumps(layer.text, sort_keys=True)
        if key not in self.sequences:
            origin = {"kind": "text layer", "evidence": "AUTHORED text, timing and colour; glyphs from the "
                                                        f"font package ({self.package['provenance']['glyphs']})",
                      "font_package": self.descriptor(), "font": self.package["provenance"],
                      "text": layer.text}
            self.sequences[key] = text_sequence(self.package, layer.text), origin
        return self.sequences[key]


def resolve_font_package(reference, project_path):
    """Find the saved font package (saved path, then beside the project) with the saved hash."""
    saved = Path(reference["path"])
    candidates = dict.fromkeys((saved, Path(project_path).resolve().parent / saved.name))
    changed = []
    for candidate in candidates:
        if candidate.is_file():
            source = FontPackageSource.open(candidate)
            if source.digest == reference["sha256"]:
                return source
            changed.append(str(candidate))
    if changed:
        raise ValueError(f"Font package {saved.name} changed at {', '.join(changed)}; text layers need the "
                         "exact saved file. Place the original beside the project and reopen it.")
    raise FileNotFoundError(f"Font package {saved.name} is missing at {saved}. Place it beside the project "
                            "and reopen it.")
