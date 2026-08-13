from __future__ import annotations

from pathlib import Path

from gphotos_dedup.downloader.media_item import MediaItem, MediaKind
from gphotos_dedup.downloader.organizer import plan_album_layout, reconcile_extension


def _item(item_id: str, uploader: str | None = None, filename: str | None = None) -> MediaItem:
    return MediaItem(
        item_id=item_id,
        base_url=f"https://example.invalid/{item_id}",
        kind=MediaKind.PHOTO,
        uploader_name=uploader,
        filename=filename,
    )


def test_flat_layout_when_no_uploader_known(tmp_path: Path):
    items = [_item("1"), _item("2")]
    plans = plan_album_layout(items, album_name="Summer Trip", downloads_dir=tmp_path)

    for plan in plans:
        assert plan.destination.parent == tmp_path / "Summer Trip"


def test_uploader_subfolders_when_some_known(tmp_path: Path):
    items = [_item("1", uploader="Alice"), _item("2", uploader=None)]
    plans = plan_album_layout(items, album_name="Summer Trip", downloads_dir=tmp_path)

    by_id = {p.item.item_id: p for p in plans}
    assert by_id["1"].destination.parent == tmp_path / "Summer Trip" / "Alice"
    assert by_id["2"].destination.parent == tmp_path / "Summer Trip" / "Unknown Uploader"


def test_filename_collisions_get_unique_names(tmp_path: Path):
    items = [
        _item("1", filename="beach.jpg"),
        _item("2", filename="beach.jpg"),
        _item("3", filename="beach.jpg"),
    ]
    plans = plan_album_layout(items, album_name="Album", downloads_dir=tmp_path)

    names = [p.destination.name for p in plans]
    assert len(set(names)) == 3
    assert "beach.jpg" in names
    assert "beach_1.jpg" in names
    assert "beach_2.jpg" in names


def test_album_name_and_uploader_name_are_sanitized(tmp_path: Path):
    items = [_item("1", uploader="Bob/../etc")]
    plans = plan_album_layout(items, album_name="My:Album?", downloads_dir=tmp_path)

    destination = plans[0].destination
    assert ".." not in destination.parts
    assert "/" not in destination.parent.name
    assert destination.parent.parent.name == "My_Album_"


def test_reconcile_extension_renames_video_saved_with_image_extension(tmp_path: Path):
    path = tmp_path / "clip.jpg"
    path.write_bytes(b"not really a jpeg")

    new_path = reconcile_extension(path, "video/mp4")

    assert new_path == tmp_path / "clip.mp4"
    assert new_path.exists()
    assert not path.exists()


def test_reconcile_extension_leaves_matching_extension_alone(tmp_path: Path):
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"fake jpeg bytes")

    new_path = reconcile_extension(path, "image/jpeg")

    assert new_path == path
    assert path.exists()


def test_reconcile_extension_handles_missing_content_type(tmp_path: Path):
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"fake jpeg bytes")

    assert reconcile_extension(path, None) == path


def test_reconcile_extension_renames_heic_saved_with_jpg_extension(tmp_path: Path):
    # Confirmed against a real album: Google serves iPhone-originated
    # photos as image/heif even through the "=d" URL, while the app's
    # default guess for a photo is always .jpg.
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"not really a jpeg, actually heic bytes")

    new_path = reconcile_extension(path, "image/heif")

    assert new_path == tmp_path / "photo.heic"
    assert new_path.exists()
    assert not path.exists()


def test_reconcile_extension_does_nothing_for_missing_file(tmp_path: Path):
    path = tmp_path / "gone.jpg"
    assert reconcile_extension(path, "image/heif") == path
