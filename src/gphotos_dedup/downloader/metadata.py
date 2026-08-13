"""Metadata handling for downloaded media.

The downloaded file's bytes are the original Google Photos upload untouched,
so any EXIF/XMP the uploader's camera or app embedded is preserved for free
-- we never re-encode. ``write_sidecar`` can additionally record what
Google's page tells us that *isn't* embedded in the file (album name, share
URL, Google's internal item id, uploader if found, description) as a
same-named ``.json`` file, the same approach Google Takeout itself uses --
but the download pipeline doesn't call it by default, since a JSON file
next to every photo turned out to be more clutter than value for most
users. ``read_technical_metadata`` still picks one up if it happens to be
there (e.g. from a version that did write it), it just doesn't require one.
"""

from __future__ import annotations

import json
from pathlib import Path

from .media_item import MediaItem


def write_sidecar(item: MediaItem, media_path: Path) -> Path:
    sidecar_path = media_path.with_suffix(media_path.suffix + ".json")
    payload = {
        "google_item_id": item.item_id,
        "kind": item.kind.value,
        "filename": item.filename,
        "width": item.width,
        "height": item.height,
        "mime_type": item.mime_type,
        "creation_time": item.creation_time.isoformat() if item.creation_time else None,
        "description": item.description,
        "uploader_name": item.uploader_name,
        "album_name": item.album_name,
        "album_share_url": item.album_share_url,
        "source_content_url": item.base_url,
        "extra": item.extra,
    }
    sidecar_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return sidecar_path


def read_technical_metadata(file_path: Path) -> dict[str, object]:
    """Best-effort technical metadata for the GUI's file-details panel.

    Kept dependency-light and defensive: any single extractor failing must
    not prevent the rest of the details (size, path) from showing.
    """
    info: dict[str, object] = {
        "path": str(file_path),
        "filename": file_path.name,
        "size_bytes": file_path.stat().st_size if file_path.exists() else None,
    }

    suffix = file_path.suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png", ".heic", ".webp", ".tif", ".tiff"}:
        info.update(_read_image_metadata(file_path))
    elif suffix in {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}:
        info.update(_read_video_metadata(file_path))

    sidecar_path = file_path.with_suffix(file_path.suffix + ".json")
    if sidecar_path.exists():
        try:
            info["google_metadata"] = json.loads(sidecar_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass

    return info


def _read_image_metadata(file_path: Path) -> dict[str, object]:
    try:
        from PIL import ExifTags, Image
    except ImportError:
        return {}

    try:
        with Image.open(file_path) as image:
            width, height = image.size
            exif_raw = image.getexif()
    except Exception:
        return {}

    exif: dict[str, object] = {}
    for tag_id, value in exif_raw.items():
        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
        if isinstance(value, bytes):
            continue
        exif[tag_name] = value

    return {
        "width": width,
        "height": height,
        "camera_make": exif.get("Make"),
        "camera_model": exif.get("Model"),
        "date_taken": exif.get("DateTimeOriginal") or exif.get("DateTime"),
        "gps": _extract_gps(exif_raw),
        "exif": exif,
    }


def _extract_gps(exif_raw) -> dict[str, object] | None:
    try:
        from PIL import ExifTags
    except ImportError:
        return None

    gps_tag_id = next((k for k, v in ExifTags.TAGS.items() if v == "GPSInfo"), None)
    if gps_tag_id is None:
        return None
    gps_ifd = exif_raw.get_ifd(gps_tag_id) if hasattr(exif_raw, "get_ifd") else None
    if not gps_ifd:
        return None
    return {ExifTags.GPSTAGS.get(k, str(k)): v for k, v in gps_ifd.items()}


def _read_video_metadata(file_path: Path) -> dict[str, object]:
    import shutil
    import subprocess

    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {}

    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(file_path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
        probe = json.loads(result.stdout)
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return {}

    video_stream = next(
        (s for s in probe.get("streams", []) if s.get("codec_type") == "video"), {}
    )
    fmt = probe.get("format", {})
    return {
        "width": video_stream.get("width"),
        "height": video_stream.get("height"),
        "codec": video_stream.get("codec_name"),
        "duration_seconds": float(fmt["duration"]) if fmt.get("duration") else None,
        "bit_rate": fmt.get("bit_rate"),
        "ffprobe_format": fmt,
    }
