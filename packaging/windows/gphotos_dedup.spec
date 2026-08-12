# PyInstaller spec for the Windows build.
#
# Run from the repo root (on Windows) after
# `python packaging\fetch_czkawka.py --os windows`:
#
#   pyinstaller packaging\windows\gphotos_dedup.spec
#
# See packaging/linux/gphotos_dedup.spec for the Linux equivalent -- the two
# are kept separate since Windows vs. Linux bundle a different czkawka_cli
# binary and specs are conventionally run from/for the platform they build.

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

block_cipher = None
repo_root = Path(os.getcwd())

czkawka_binary = repo_root / "packaging" / "vendor" / "windows" / "czkawka_cli.exe"
if not czkawka_binary.exists():
    raise SystemExit(
        f"{czkawka_binary} is missing. Run: python packaging\\fetch_czkawka.py --os windows"
    )

czkawka_license = czkawka_binary.parent / "LICENSE_MIT"
if not czkawka_license.exists():
    raise SystemExit(f"{czkawka_license} is missing (should come from fetch_czkawka.py)")

datas = collect_data_files("PySide6")
datas.append((str(czkawka_license), "licenses/czkawka_cli"))
datas.append((str(repo_root / "LICENSE"), "."))
binaries = [(str(czkawka_binary), ".")]

a = Analysis(
    ["../pyi_entry.py"],
    pathex=[str(repo_root / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="gphotos-dedup",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="gphotos-dedup",
)
