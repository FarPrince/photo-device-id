# PyInstaller spec for the Windows build.
#
# Run from the repo root (on Windows) after
# `python packaging\fetch_czkawka.py --os windows` and
# `python -m playwright install chromium`:
#
#   pyinstaller packaging\windows\gphotos_dedup.spec
#
# See packaging/linux/gphotos_dedup.spec for the Linux equivalent -- the two
# are kept separate (rather than one spec with if/else) since PyInstaller
# specs are usually run from and referenced relative to the platform they
# build for, and Windows vs. Linux bundle a different czkawka_cli binary.

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

block_cipher = None
repo_root = Path(os.getcwd())

playwright_browsers_path = Path(
    os.environ.get(
        "PLAYWRIGHT_BROWSERS_PATH",
        str(Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ms-playwright"),
    )
)

czkawka_binary = repo_root / "packaging" / "vendor" / "windows" / "czkawka_cli.exe"
if not czkawka_binary.exists():
    raise SystemExit(
        f"{czkawka_binary} is missing. Run: python packaging\\fetch_czkawka.py --os windows"
    )
if not playwright_browsers_path.exists():
    raise SystemExit(
        f"{playwright_browsers_path} is missing. Run: python -m playwright install chromium"
    )

datas = collect_data_files("PySide6")
binaries = [(str(czkawka_binary), ".")]

playwright_browser_datas = [
    (str(playwright_browsers_path), "playwright_browsers"),
]

a = Analysis(
    ["../../src/gphotos_dedup/app.py"],
    pathex=[str(repo_root / "src")],
    binaries=binaries,
    datas=datas + playwright_browser_datas,
    hiddenimports=["playwright.sync_api"],
    hookspath=[],
    runtime_hooks=[str(repo_root / "packaging" / "pyi_rthook_playwright.py")],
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
