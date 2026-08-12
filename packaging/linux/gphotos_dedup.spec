# PyInstaller spec for the Fedora/Linux build.
#
# Run from the repo root after `python packaging/fetch_czkawka.py --os linux`:
#
#   pyinstaller packaging/linux/gphotos_dedup.spec
#
# The vendored czkawka_cli binary is pulled in as an extra binary so the
# resulting bundle in dist/gphotos-dedup/ needs nothing installed on the
# target machine for duplicate/similarity scanning. The album downloader
# itself is plain HTTP (see downloader/album_scraper.py) so there's no
# bundled browser to worry about here.

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

block_cipher = None
repo_root = Path(os.getcwd())

czkawka_binary = repo_root / "packaging" / "vendor" / "linux" / "czkawka_cli"
if not czkawka_binary.exists():
    raise SystemExit(
        f"{czkawka_binary} is missing. Run: python packaging/fetch_czkawka.py --os linux"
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
