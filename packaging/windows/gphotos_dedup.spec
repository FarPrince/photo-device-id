# PyInstaller spec for the Windows build.
#
# Run from the repo root (on Windows):
#
#   pyinstaller packaging\windows\gphotos_dedup.spec
#
# See packaging/linux/gphotos_dedup.spec for the Linux equivalent -- kept
# separate since specs are conventionally run from/for the platform they
# build for.

import os
from pathlib import Path

block_cipher = None
repo_root = Path(os.getcwd())

app_icon = repo_root / "packaging" / "icons" / "gphotos-dedup.png"
if not app_icon.exists():
    raise SystemExit(f"{app_icon} is missing.")
app_icon_ico = repo_root / "packaging" / "icons" / "gphotos-dedup.ico"
if not app_icon_ico.exists():
    raise SystemExit(f"{app_icon_ico} is missing.")

# Previously used collect_data_files("PySide6") here, which unconditionally
# bundles PySide6's *entire* Qt6 install (WebEngine/Chromium, Qt3D,
# Quick/QML, Charts, Bluetooth, VirtualKeyboard, ...) regardless of what the
# app actually imports -- confirmed via the Linux build ballooning to ~673
# MiB installed for a QtWidgets-only app, and contributing to a real
# dependency-resolution bug there (see packaging/rpm/README.md). Removing
# it and relying on PyInstaller's normal import-based PySide6 hooks instead
# cut that to ~254 MiB with no loss of functionality.
datas = []
datas.append((str(repo_root / "LICENSE"), "."))
datas.append((str(app_icon), "."))

a = Analysis(
    ["../pyi_entry.py"],
    pathex=[str(repo_root / "src")],
    binaries=[],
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
    icon=str(app_icon_ico),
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
