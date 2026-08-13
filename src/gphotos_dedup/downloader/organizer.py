"""Decides on-disk destination paths: Downloads/<Album>/<Uploader>/<file>.

Uploader detection is best-effort and may find nothing at all (see
``uploader_detect.py``). We only add the extra directory layer when it's
actually informative:

- No uploader info found for *any* item in the album -> flat
  ``Downloads/<Album>/<file>`` layout, no fake "Unknown" folder for everyone.
- Uploader info found for *some* items -> known uploaders get their own
  folder, the rest land in ``Downloads/<Album>/Unknown Uploader/``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .media_item import MediaItem, MediaKind

UNKNOWN_UPLOADER_FOLDER = "Unknown Uploader"
_DEFAULT_EXTENSIONS = {MediaKind.PHOTO: ".jpg", MediaKind.VIDEO: ".mp4"}
_EXTENSION_BY_CONTENT_TYPE = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/heic": ".heic",
    # Google serves iPhone-originated photos this way even via the "=d"
    # download URL that produces plain JPEGs for everything else --
    # confirmed against a real album's actual Content-Type response.
    "image/heif": ".heic",
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/webm": ".webm",
    "video/x-matroska": ".mkv",
}


@dataclass
class PlannedDownload:
    item: MediaItem
    destination: Path


def plan_album_layout(
    items: list[MediaItem],
    *,
    album_name: str,
    downloads_dir: Path,
) -> list[PlannedDownload]:
    any_uploader_known = any(item.uploader_name for item in items)
    album_dir = downloads_dir / sanitize_name(album_name)

    used_names: set[Path] = set()
    plans: list[PlannedDownload] = []
    for item in items:
        if any_uploader_known:
            subfolder = sanitize_name(item.uploader_name) if item.uploader_name else UNKNOWN_UPLOADER_FOLDER
            target_dir = album_dir / subfolder
        else:
            target_dir = album_dir

        filename = _unique_filename(item, target_dir, used_names)
        plans.append(PlannedDownload(item=item, destination=target_dir / filename))

    return plans


def _unique_filename(item: MediaItem, target_dir: Path, used_names: set[Path]) -> str:
    base_name = sanitize_name(item.filename) if item.filename else None
    if not base_name:
        timestamp = item.creation_time.strftime("%Y%m%d_%H%M%S") if item.creation_time else "item"
        extension = _DEFAULT_EXTENSIONS[item.kind]
        base_name = f"{timestamp}_{item.item_id}{extension}"

    candidate = target_dir / base_name
    stem, suffix = candidate.stem, candidate.suffix
    counter = 1
    while candidate in used_names:
        candidate = target_dir / f"{stem}_{counter}{suffix}"
        counter += 1
    used_names.add(candidate)
    return candidate.name


def sanitize_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().strip(".")
    return name or "untitled"


def reconcile_extension(path: Path, content_type: str | None) -> Path:
    """We only learn a file's real format for certain once the actual bytes
    come back from the download (see downloader.py) -- Google's own
    Content-Type header is ground truth. Whenever it maps to a different
    extension than what's already on disk, rename to match. This isn't only
    about the photo/video boundary (e.g. a video saved as ``.jpg``): Google
    serves some photos (confirmed: iPhone-originated ones) as
    ``image/heif`` even through the same "=d" URL that returns plain JPEG
    bytes for everything else, so a same-category image/image mismatch
    needs exactly the same correction."""
    if not content_type or not path.exists():
        return path
    content_type = content_type.split(";")[0].strip().lower()
    correct_suffix = _EXTENSION_BY_CONTENT_TYPE.get(content_type)
    if correct_suffix is None or path.suffix.lower() == correct_suffix:
        return path

    new_path = path.with_suffix(correct_suffix)
    path.rename(new_path)
    return new_path
