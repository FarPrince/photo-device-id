"""Organizes an already-downloaded folder of photos/videos by camera device.

For albums too large for the anonymous share-link scraper to see in full
(see ``album_scraper.py``'s module docstring for the confirmed ~300-item
cap and why a headless browser or Google sign-in don't help), the only
reliable way to get every item is Google's own "Download all" while
signed in -- the same way a user would do by hand. This module takes it
from there: given that flat folder, cluster files by their own embedded
EXIF camera Make/Model (no network, no scraping, no dependency on the
album not having changed since the download) and let the user assign a
name to each detected device, then copy files into per-person folders.

Confirmed against a real 637-file album (using ``exifread``, already a
dependency -- it reads HEIC correctly, unlike plain Pillow, which failed
to open every one of the 304 HEIC files in the same test with "image file
is truncated"): 0 read errors, 5 clean device clusters for a 6-person
family album (most adults carry exactly one phone). A cross-referencing
approach (matching local EXIF timestamps against the scraper's
uploader-attributed items) was tried first and dropped: the album is a
live, growing collection, so a scrape taken now isn't the same set of
items that existed when an earlier manual download happened, making any
timestamp-based cross-reference between the two fundamentally unreliable.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import exifread

from .organizer import UNKNOWN_UPLOADER_FOLDER, sanitize_name

_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".heic"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_MEDIA_EXTENSIONS = _IMAGE_EXTENSIONS | _VIDEO_EXTENSIONS

DeviceKey = tuple[str | None, str | None]
"""(make, model); (None, None) means no EXIF device info was found."""

ItemProgressCallback = Callable[[int, int], None]
"""(items_completed_so_far, total_items)."""


@dataclass
class DeviceGroup:
    make: str | None
    model: str | None
    files: list[Path]

    @property
    def key(self) -> DeviceKey:
        return (self.make, self.model)

    @property
    def representative_file(self) -> Path:
        """The file to preview in the GUI -- just the first one found."""
        return self.files[0]

    @property
    def label(self) -> str:
        if self.make or self.model:
            return " ".join(part for part in (self.make, self.model) if part)
        return "Unknown device"


@dataclass
class OrganizeSummary:
    copied_count: int
    failed_items: list[str]


def read_device_info(path: Path) -> tuple[str | None, str | None]:
    """Best-effort EXIF Make/Model read. Never raises -- an unreadable file
    (a video, a screenshot with no EXIF, a corrupt file) just falls into
    the "Unknown device" bucket rather than aborting the whole scan."""
    try:
        with open(path, "rb") as f:
            tags = exifread.process_file(f, details=False)
    except Exception:  # noqa: BLE001 - one bad file shouldn't abort the scan
        return None, None
    make = str(tags["Image Make"]).strip() if "Image Make" in tags else None
    model = str(tags["Image Model"]).strip() if "Image Model" in tags else None
    return (make or None), (model or None)


def scan_devices(source_dir: Path) -> list[DeviceGroup]:
    """Groups every photo/video directly inside ``source_dir`` by its own
    embedded camera Make/Model. Groups are sorted largest-first so the
    devices most likely to matter (most files) surface first in the GUI."""
    groups: dict[DeviceKey, list[Path]] = {}
    for path in sorted(p for p in source_dir.iterdir() if p.is_file()):
        if path.suffix.lower() not in _MEDIA_EXTENSIONS:
            continue
        key = read_device_info(path)
        groups.setdefault(key, []).append(path)

    return sorted(
        (DeviceGroup(make=make, model=model, files=files) for (make, model), files in groups.items()),
        key=lambda group: len(group.files),
        reverse=True,
    )


def organize_by_device(
    groups: list[DeviceGroup],
    assignments: dict[DeviceKey, str],
    destination_dir: Path,
    *,
    progress: ItemProgressCallback | None = None,
) -> OrganizeSummary:
    """Copies (never moves -- the source folder is always left untouched)
    every file in each group into ``destination_dir/<assigned name>/``. A
    group with no assignment (blank, or missing from ``assignments``) goes
    to ``organizer.UNKNOWN_UPLOADER_FOLDER``, matching the same convention
    the download pipeline already uses for unattributed items."""
    progress = progress or (lambda _current, _total: None)
    total = sum(len(group.files) for group in groups)
    completed = 0
    copied_count = 0
    failed_items: list[str] = []

    for group in groups:
        name = assignments.get(group.key, "").strip()
        target_dir = destination_dir / (sanitize_name(name) if name else UNKNOWN_UPLOADER_FOLDER)
        used_names: set[Path] = set()
        for src in group.files:
            completed += 1
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
                dest = _unique_destination(target_dir, src.name, used_names)
                shutil.copy2(src, dest)
                copied_count += 1
            except OSError as exc:
                failed_items.append(f"{src.name}: {exc}")
            progress(completed, total)

    return OrganizeSummary(copied_count=copied_count, failed_items=failed_items)


def _unique_destination(target_dir: Path, filename: str, used_names: set[Path]) -> Path:
    candidate = target_dir / sanitize_name(filename)
    stem, suffix = candidate.stem, candidate.suffix
    counter = 1
    while candidate in used_names or candidate.exists():
        candidate = target_dir / f"{stem}_{counter}{suffix}"
        counter += 1
    used_names.add(candidate)
    return candidate
