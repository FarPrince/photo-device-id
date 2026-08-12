from __future__ import annotations

from gphotos_dedup.downloader.media_item import MediaItem
from gphotos_dedup.downloader.uploader_detect import detect_uploaders


def _item(item_id: str) -> MediaItem:
    return MediaItem(item_id=item_id, base_url=f"https://example.invalid/{item_id}")


def test_finds_no_names_when_tuple_has_no_tail():
    raw_items = [["1", ["https://x/1", 100, 100]], ["2", ["https://x/2", 100, 100]]]
    items = [_item("1"), _item("2")]

    found = detect_uploaders(raw_items, items)

    assert found == 0
    assert all(item.uploader_name is None for item in items)


def test_finds_plausible_name_in_tuple_tail():
    raw_items = [
        ["1", ["https://x/1", 100, 100, "Alice Smith"]],
        ["2", ["https://x/2", 100, 100]],
    ]
    items = [_item("1"), _item("2")]

    found = detect_uploaders(raw_items, items)

    assert found == 1
    assert items[0].uploader_name == "Alice Smith"
    assert items[1].uploader_name is None


def test_does_not_mistake_a_number_or_hash_for_a_name():
    raw_items = [["1", ["https://x/1", 100, 100, 1786557102, "a1b2c3"]]]
    items = [_item("1")]

    found = detect_uploaders(raw_items, items)

    assert found == 0
    assert items[0].extra["unrecognized_tuple_tail"] == [1786557102, "a1b2c3"]
