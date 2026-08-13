from __future__ import annotations

from pathlib import Path

from PIL import Image

from gphotos_dedup.downloader.device_organizer import (
    UNKNOWN_UPLOADER_FOLDER,
    DeviceGroup,
    organize_by_device,
    read_device_info,
    scan_devices,
)


def _write_jpeg(path: Path, *, make: str | None = None, model: str | None = None) -> None:
    img = Image.new("RGB", (4, 4), color="blue")
    if make is None and model is None:
        img.save(path, format="JPEG")
        return
    exif = Image.Exif()
    if make is not None:
        exif[271] = make  # Make
    if model is not None:
        exif[272] = model  # Model
    img.save(path, format="JPEG", exif=exif)


def test_read_device_info_extracts_make_and_model(tmp_path: Path):
    path = tmp_path / "photo.jpg"
    _write_jpeg(path, make="Apple", model="iPhone 17 Pro Max")

    assert read_device_info(path) == ("Apple", "iPhone 17 Pro Max")


def test_read_device_info_returns_none_none_for_missing_exif(tmp_path: Path):
    path = tmp_path / "photo.jpg"
    _write_jpeg(path)

    assert read_device_info(path) == (None, None)


def test_read_device_info_returns_none_none_for_unreadable_file(tmp_path: Path):
    path = tmp_path / "not_really_an_image.jpg"
    path.write_bytes(b"definitely not a jpeg")

    assert read_device_info(path) == (None, None)


def test_scan_devices_groups_by_make_and_model_largest_first(tmp_path: Path):
    _write_jpeg(tmp_path / "a.jpg", make="Apple", model="iPhone 17 Pro Max")
    _write_jpeg(tmp_path / "b.jpg", make="Apple", model="iPhone 17 Pro Max")
    _write_jpeg(tmp_path / "c.jpg", make="samsung", model="Galaxy S24 Ultra")
    _write_jpeg(tmp_path / "d.jpg")  # no EXIF device
    (tmp_path / "not_media.txt").write_text("ignore me")

    groups = scan_devices(tmp_path)

    assert [g.label for g in groups] == ["Apple iPhone 17 Pro Max", "samsung Galaxy S24 Ultra", "Unknown device"]
    assert len(groups[0].files) == 2
    assert len(groups[1].files) == 1
    assert len(groups[2].files) == 1
    assert groups[0].key == ("Apple", "iPhone 17 Pro Max")


def test_device_group_file_at_wraps_around(tmp_path: Path):
    group = DeviceGroup(make="Apple", model="iPhone 11", files=[Path("a"), Path("b"), Path("c")])

    assert group.file_at(0) == Path("a")
    assert group.file_at(1) == Path("b")
    assert group.file_at(2) == Path("c")
    assert group.file_at(3) == Path("a")
    assert group.file_at(-1) == Path("c")


def test_scan_devices_ignores_non_media_files_and_subdirectories(tmp_path: Path):
    _write_jpeg(tmp_path / "a.jpg", make="Apple", model="iPhone 11")
    (tmp_path / "readme.txt").write_text("not a photo")
    (tmp_path / "subdir").mkdir()

    groups = scan_devices(tmp_path)

    assert len(groups) == 1
    assert sum(len(g.files) for g in groups) == 1


def test_organize_by_device_copies_into_assigned_folders_and_leaves_source_untouched(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    _write_jpeg(source / "a.jpg", make="Apple", model="iPhone 17 Pro Max")
    _write_jpeg(source / "b.jpg", make="Apple", model="iPhone 17 Pro Max")
    _write_jpeg(source / "c.jpg")  # unknown device

    groups = scan_devices(source)
    assignments = {("Apple", "iPhone 17 Pro Max"): "Alice"}
    destination = tmp_path / "dest"

    calls: list[tuple[int, int]] = []
    summary = organize_by_device(
        groups, assignments, destination, progress=lambda c, t: calls.append((c, t))
    )

    assert summary.copied_count == 3
    assert summary.failed_items == []
    alice_files = sorted(p.name for p in (destination / "Alice").iterdir())
    assert alice_files == ["a.jpg", "b.jpg"]
    unknown_files = sorted(p.name for p in (destination / UNKNOWN_UPLOADER_FOLDER).iterdir())
    assert unknown_files == ["c.jpg"]

    # source untouched
    assert sorted(p.name for p in source.iterdir()) == ["a.jpg", "b.jpg", "c.jpg"]

    assert calls == [(1, 3), (2, 3), (3, 3)]


def test_organize_by_device_handles_filename_collisions(tmp_path: Path):
    source_a = tmp_path / "a"
    source_b = tmp_path / "b"
    source_a.mkdir()
    source_b.mkdir()
    _write_jpeg(source_a / "photo.jpg", make="Apple", model="iPhone 11")
    _write_jpeg(source_b / "photo.jpg", make="Apple", model="iPhone 11")

    groups = [
        DeviceGroup(
            make="Apple", model="iPhone 11", files=[source_a / "photo.jpg", source_b / "photo.jpg"]
        )
    ]
    destination = tmp_path / "dest"

    summary = organize_by_device(groups, {("Apple", "iPhone 11"): "Bob"}, destination)

    assert summary.copied_count == 2
    names = sorted(p.name for p in (destination / "Bob").iterdir())
    assert names == ["photo.jpg", "photo_1.jpg"]


def test_organize_by_device_sanitizes_assigned_name(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    _write_jpeg(source / "a.jpg", make="Apple", model="iPhone 11")
    groups = scan_devices(source)
    destination = tmp_path / "dest"

    organize_by_device(groups, {("Apple", "iPhone 11"): "Bob/../etc"}, destination)

    assert [p.name for p in destination.iterdir()] == ["Bob_.._etc"]
