#!/usr/bin/env python3
"""Vendors czkawka_cli into packaging/vendor/<os>/ so it can be bundled into
the app instead of requiring the user to install it themselves.

Pinned to a specific numbered czkawka release (not the rolling "Nightly" tag)
for reproducible builds -- asset filenames were confirmed against that
release's actual asset list at https://github.com/qarmin/czkawka/releases.
Bump DEFAULT_TAG deliberately when picking up a new czkawka version, and
re-check the asset names still match (czkawka's CI packaging has changed
shape before).

The Linux asset is the ``heif_raw_avif`` build (dynamically linked against
libheif/libdav1d/libaom/etc., not the ``musl`` static build) so that the
``image`` scan can actually decode HEIC/HEIF photos -- confirmed necessary
by testing: Google Photos serves iPhone-sourced photos as HEIC even when
downloaded with a ``.jpg`` name, and the plain musl build's image scanner
can't open them at all ("the image format could not be determined"),
silently producing zero similar-image groups for any HEIC-heavy album. The
extra shared libraries this build depends on (libheif, libdav1d, libaom,
libSvtAv1Enc, librav1e, libopenh264, libvmaf, libopenjp2, libopenjph, ...)
get bundled automatically by PyInstaller the same way Qt's libraries do --
confirmed self-contained by running the built binary with
``LD_LIBRARY_PATH`` cleared. No such build exists for the Windows CLI (only
Linux/macOS have a heif/raw/avif CLI asset as of czkawka 12.0.1), so the
Windows build stays on the plain CLI for now -- HEIC photos on Windows will
still download fine, just won't get similarity-scanned or previewed.

Usage:
    python packaging/fetch_czkawka.py             # fetch for the current OS
    python packaging/fetch_czkawka.py --all        # fetch both OS builds
    python packaging/fetch_czkawka.py --tag 12.0.0 # pin a different release
"""

from __future__ import annotations

import argparse
import platform
import stat
import sys
import urllib.request
from pathlib import Path

DEFAULT_TAG = "12.0.1"
RELEASE_ASSET_BY_OS = {
    "linux": "linux_czkawka_cli_heif_raw_avif_x86_64",
    "windows": "windows_czkawka_cli.exe",
}
BINARY_NAME_BY_OS = {
    "linux": "czkawka_cli",
    "windows": "czkawka_cli.exe",
}
LICENSE_MIT_TEXT = """MIT License

Copyright (c) 2020-2026 Rafał Mikrut

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

REPO_ROOT = Path(__file__).resolve().parent.parent
VENDOR_DIR = REPO_ROOT / "packaging" / "vendor"


def fetch_one(target_os: str, tag: str) -> None:
    asset = RELEASE_ASSET_BY_OS[target_os]
    binary_name = BINARY_NAME_BY_OS[target_os]
    url = f"https://github.com/qarmin/czkawka/releases/download/{tag}/{asset}"

    dest_dir = VENDOR_DIR / target_os
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / binary_name

    print(f"Downloading {url} -> {dest_path}")
    urllib.request.urlretrieve(url, dest_path)  # fixed https://github.com URL, not user input

    if target_os != "windows":
        dest_path.chmod(dest_path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

    (dest_dir / "LICENSE_MIT").write_text(LICENSE_MIT_TEXT, encoding="utf-8")
    print(f"Vendored czkawka_cli {tag} for {target_os}.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default=DEFAULT_TAG, help="czkawka release tag to fetch")
    parser.add_argument("--all", action="store_true", help="fetch both Linux and Windows builds")
    parser.add_argument(
        "--os",
        choices=sorted(RELEASE_ASSET_BY_OS),
        default="windows" if platform.system() == "Windows" else "linux",
        help="which build to fetch (default: current OS)",
    )
    args = parser.parse_args()

    targets = list(RELEASE_ASSET_BY_OS) if args.all else [args.os]
    for target_os in targets:
        fetch_one(target_os, args.tag)
    return 0


if __name__ == "__main__":
    sys.exit(main())
