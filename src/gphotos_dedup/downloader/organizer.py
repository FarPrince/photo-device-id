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

_UNKNOWN_UPLOADER_FOLDER = "Unknown Uploader"
_DEFAULT_EXTENSIONS = {MediaKind.PHOTO: ".jpg", MediaKind.VIDEO: ".mp4"}
_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".heic"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_EXTENSION_BY_CONTENT_TYPE = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/heic": ".heic",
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
    album_dir = downloads_dir / _sanitize(album_name)

    used_names: set[Path] = set()
    plans: list[PlannedDownload] = []
    for item in items:
        if any_uploader_known:
            subfolder = _sanitize(item.uploader_name) if item.uploader_name else _UNKNOWN_UPLOADER_FOLDER
            target_dir = album_dir / subfolder
        else:
            target_dir = album_dir

        filename = _unique_filename(item, target_dir, used_names)
        plans.append(PlannedDownload(item=item, destination=target_dir / filename))

    return plans


def _unique_filename(item: MediaItem, target_dir: Path, used_names: set[Path]) -> str:
    base_name = _sanitize(item.filename) if item.filename else None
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


def _sanitize(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().strip(".")
    return name or "untitled"


def reconcile_extension(path: Path, content_type: str | None) -> Path:
    """We only learn photo-vs-video for certain once the actual bytes come
    back from the download (see downloader.py); if the extension chosen
    ahead of time (from a filename Google gave us, or our own guessed
    default) doesn't match what was actually downloaded, rename the file so
    it doesn't end up mislabeled -- e.g. a video saved as ``.jpg``."""
    if not content_type:
        return path
    content_type = content_type.split(";")[0].strip().lower()
    is_video_content = content_type.startswith("video/")
    is_image_content = content_type.startswith("image/")
    suffix = path.suffix.lower()

    mismatched = (is_video_content and suffix in _IMAGE_EXTENSIONS) or (
        is_image_content and suffix in _VIDEO_EXTENSIONS
    )
    if not mismatched or not path.exists():
        return path

    new_suffix = _EXTENSION_BY_CONTENT_TYPE.get(content_type) or (".mp4" if is_video_content else ".jpg")
    new_path = path.with_suffix(new_suffix)
    path.rename(new_path)
    return new_path
