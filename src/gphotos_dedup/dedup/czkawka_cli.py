"""Locates and runs the bundled ``czkawka_cli`` binary.

The app ships its own copy of czkawka_cli (see ``packaging/fetch_czkawka.py``)
so end users never have to install anything themselves. ``resolve_binary()``
looks next to the running executable first (where PyInstaller places bundled
data files, and where the dev-mode ``packaging/vendor/<os>/`` copy lives) and
only falls back to searching PATH as a developer convenience.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .models import Group, ScanKind, ScanResult
from .options import DuplicateOptions, SimilarImagesOptions, SimilarVideosOptions
from .parser import parse_czkawka_json

_BINARY_NAME = "czkawka_cli.exe" if platform.system() == "Windows" else "czkawka_cli"


class CzkawkaNotFoundError(RuntimeError):
    pass


class CzkawkaRunError(RuntimeError):
    def __init__(self, argv: list[str], returncode: int, stderr: str):
        super().__init__(
            f"czkawka_cli exited with code {returncode} for {argv!r}:\n{stderr}"
        )
        self.argv = argv
        self.returncode = returncode
        self.stderr = stderr


def resolve_binary() -> Path:
    candidates: list[Path] = []

    if getattr(sys, "frozen", False):
        # PyInstaller sets sys._MEIPASS to the bundle's extraction dir.
        bundle_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidates.append(bundle_dir / _BINARY_NAME)
        candidates.append(Path(sys.executable).parent / _BINARY_NAME)

    repo_root = Path(__file__).resolve().parents[3]
    os_dir = "windows" if platform.system() == "Windows" else "linux"
    candidates.append(repo_root / "packaging" / "vendor" / os_dir / _BINARY_NAME)

    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK | os.R_OK):
            return candidate

    on_path = shutil.which("czkawka_cli")
    if on_path:
        return Path(on_path)

    raise CzkawkaNotFoundError(
        "czkawka_cli was not found bundled with this app or on PATH. "
        "Run packaging/fetch_czkawka.py to vendor it, or install czkawka "
        "yourself and make sure czkawka_cli is on PATH."
    )


def run_duplicate_scan(directories: list[Path], options: DuplicateOptions) -> ScanResult:
    return _run(ScanKind.DUPLICATE_FILES, options.to_args(directories))


def run_similar_images_scan(directories: list[Path], options: SimilarImagesOptions) -> ScanResult:
    return _run(ScanKind.SIMILAR_IMAGES, options.to_args(directories))


def run_similar_videos_scan(directories: list[Path], options: SimilarVideosOptions) -> ScanResult:
    return _run(ScanKind.SIMILAR_VIDEOS, options.to_args(directories))


def _run(kind: ScanKind, subcommand_args: list[str]) -> ScanResult:
    binary = resolve_binary()
    with tempfile.TemporaryDirectory(prefix="gphotos_dedup_czkawka_") as tmp_dir:
        output_path = Path(tmp_dir) / "result.json"
        # -W: czkawka_cli otherwise exits nonzero whenever it *finds*
        # duplicates/similar files -- that's a deliberate "grep-like" exit
        # code for shell scripts, not a failure, so we normalize it away and
        # treat any remaining nonzero exit as a genuine error.
        argv = [str(binary), *subcommand_args, "-p", str(output_path), "-W", "-N", "-M"]

        process = subprocess.run(argv, capture_output=True, text=True, timeout=None, check=False)
        if process.returncode != 0:
            raise CzkawkaRunError(argv, process.returncode, process.stderr)

        if not output_path.exists():
            # No results is a valid outcome (nothing found); czkawka may
            # skip creating the file in that case.
            return ScanResult(kind=kind, groups=[])

        raw = json.loads(output_path.read_text(encoding="utf-8"))
        groups: list[Group] = parse_czkawka_json(kind, raw)
        return ScanResult(kind=kind, groups=groups)
