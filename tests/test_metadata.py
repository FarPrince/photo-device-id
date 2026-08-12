from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from PIL import Image

from gphotos_dedup.downloader.media_item import MediaItem, MediaKind
from gphotos_dedup.downloader.metadata import read_technical_metadata, write_sidecar


def _item(**overrides) -> MediaItem:
    defaults = dict(
        item_id="abc123",
        base_url="https://example.invalid/abc123",
        kind=MediaKind.PHOTO,
        filename="beach.jpg",
        creation_time=datetime(2024, 6, 1, 12, 0, 0),
        description="A day at the beach",
        uploader_name="Alice",
        album_name="Summer Trip",
        album_share_url="https://photos.app.goo.gl/xyz",
    )
    defaults.update(overrides)
    return MediaItem(**defaults)


def test_write_sidecar_contains_google_metadata(tmp_path: Path):
    media_path = tmp_path / "beach.jpg"
    media_path.write_bytes(b"not a real jpg, just bytes")
    item = _item()

    sidecar_path = write_sidecar(item, media_path)

    assert sidecar_path == media_path.with_suffix(".jpg.json")
    payload = json.loads(sidecar_path.read_text())
    assert payload["uploader_name"] == "Alice"
    assert payload["album_name"] == "Summer Trip"
    assert payload["google_item_id"] == "abc123"
    assert payload["creation_time"] == "2024-06-01T12:00:00"


def test_read_technical_metadata_reads_image_dimensions_and_sidecar(tmp_path: Path):
    media_path = tmp_path / "photo.jpg"
    Image.new("RGB", (640, 480), "blue").save(media_path)
    write_sidecar(_item(filename="photo.jpg"), media_path)

    info = read_technical_metadata(media_path)

    assert info["width"] == 640
    assert info["height"] == 480
    assert info["size_bytes"] == media_path.stat().st_size
    assert info["google_metadata"]["uploader_name"] == "Alice"


def test_read_technical_metadata_handles_missing_sidecar_gracefully(tmp_path: Path):
    media_path = tmp_path / "no_sidecar.jpg"
    Image.new("RGB", (10, 10), "red").save(media_path)

    info = read_technical_metadata(media_path)

    assert "google_metadata" not in info
    assert info["width"] == 10
