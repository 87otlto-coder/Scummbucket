# PyInstaller spec for the ScummBucket Windows release (docs/RELEASING.md).
# Run through packaging/windows/build_release.ps1, which pins the toolchain and checks the result.
# One folder, two programs sharing it: ScummBucket.exe (Workbench, no console) and
# scummbucket-cli.exe (command line, self-check).
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

HERE = Path(SPECPATH)
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))  # freeze this checkout, never an installed copy

# Every scummbucket module (many are imported lazily), plus the package's .py files and
# curated_semantics.json as data: workbench_palette.compiler_digest keys the compiled-room
# cache on the package's .py sources, so they must exist beside the frozen modules.
hidden = collect_submodules("scummbucket")
datas = collect_data_files("scummbucket", include_py_files=True)
datas += [(str(ROOT / "LICENSE"), ".")] if (ROOT / "LICENSE").exists() else []

common = dict(pathex=[str(ROOT)], hiddenimports=hidden + collect_submodules("fontTools"),
              datas=datas, excludes=["pytest", "unittest.mock"], noarchive=False)

workbench = Analysis([str(HERE / "workbench_entry.py")], **common)
cli = Analysis([str(HERE / "cli_entry.py")], **common)

workbench_exe = EXE(PYZ(workbench.pure), workbench.scripts, [], exclude_binaries=True,
                    name="ScummBucket", console=False, upx=False,
                    version=os.environ.get("SCUMMBUCKET_VERSION_FILE"))
cli_exe = EXE(PYZ(cli.pure), cli.scripts, [], exclude_binaries=True,
              name="scummbucket-cli", console=True, upx=False,
              version=os.environ.get("SCUMMBUCKET_VERSION_FILE"))

COLLECT(workbench_exe, workbench.binaries, workbench.datas,
        cli_exe, cli.binaries, cli.datas,
        name="ScummBucket", upx=False)
