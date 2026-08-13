"""Locates bundled GUI resources (currently just the app icon).

Mirrors ``dedup/czkawka_cli.py``'s ``resolve_binary()``: PyInstaller sets
``sys.frozen``/``sys._MEIPASS`` for the running bundle, so a frozen app looks
next to itself for data files added via the ``.spec``'s ``datas``; a
dev-mode run falls back to the repo's own ``packaging/icons/`` copy.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon

_ICON_FILENAME = "gphotos-dedup.png"


def icon_path() -> Path | None:
    if getattr(sys, "frozen", False):
        bundle_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidate = bundle_dir / _ICON_FILENAME
    else:
        repo_root = Path(__file__).resolve().parents[3]
        candidate = repo_root / "packaging" / "icons" / _ICON_FILENAME

    return candidate if candidate.is_file() else None


def app_icon() -> QIcon:
    path = icon_path()
    return QIcon(str(path)) if path else QIcon()
