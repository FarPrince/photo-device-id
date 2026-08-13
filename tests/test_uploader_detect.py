"""Fixtures below mirror the shapes confirmed against a real shared album:
a contributor record is ``[opaque_id, gaia_id_digits, ..., [full_name, 1,
None, first_name], ...]`` living somewhere in the album-metadata block, and
an item's raw tuple carries a back-reference to that same id somewhere in
its own extra fields (position varies below on purpose, to prove the
lookup is structural rather than tied to one exact index)."""

from __future__ import annotations

from gphotos_dedup.downloader.media_item import MediaItem
from gphotos_dedup.downloader.uploader_detect import build_contributor_directory, detect_uploaders

_OWNER_ID = "AF1QipTestOwnerToken001x"
_OWNER_GAIA = "110787436294244648913"
_CONTRIB_ID = "AF1QipTestContribToken02"
_CONTRIB_GAIA = "114751704137544757005"


def _record(id_token: str, gaia_id: str, full_name: str, first_name: str) -> list:
    return [
        id_token,
        gaia_id,
        None,
        None,
        None,
        [id_token, gaia_id],
        None,
        None,
        None,
        None,
        None,
        [full_name, 1, None, first_name],
        ["https://example.invalid/pic.jpg"],
        None,
        None,
        None,
        None,
        [2],
    ]


def _album_meta() -> list:
    owner = _record(_OWNER_ID, _OWNER_GAIA, "Jeevaa Vijay", "Jeevaa")
    contributor = _record(_CONTRIB_ID, _CONTRIB_GAIA, "Renée Müller", "Renée")
    return ["album-abc", "USA", None, None, None, owner, None, None, None, [contributor]]


def _item(item_id: str) -> MediaItem:
    return MediaItem(item_id=item_id, base_url=f"https://example.invalid/{item_id}")


def test_build_contributor_directory_keys_by_both_token_and_gaia_id():
    directory = build_contributor_directory(_album_meta())

    assert directory[_OWNER_ID] == "Jeevaa Vijay"
    assert directory[_OWNER_GAIA] == "Jeevaa Vijay"
    assert directory[_CONTRIB_ID] == "Renée Müller"
    assert directory[_CONTRIB_GAIA] == "Renée Müller"


def test_build_contributor_directory_returns_empty_for_meta_without_records():
    assert build_contributor_directory(["album-abc", "Summer Trip"]) == {}


def test_detect_uploaders_resolves_bare_token_reference_anywhere_in_tuple():
    directory = build_contributor_directory(_album_meta())
    # Reference is a bare string, not wrapped in a list -- proves the lookup
    # doesn't depend on the exact index/nesting seen in the real album.
    raw_items = [["item-1", ["https://x/1", 100, 100], _OWNER_ID]]
    items = [_item("item-1")]

    found = detect_uploaders(raw_items, items, directory)

    assert found == 1
    assert items[0].uploader_name == "Jeevaa Vijay"


def test_detect_uploaders_resolves_list_wrapped_reference():
    directory = build_contributor_directory(_album_meta())
    raw_items = [["item-2", ["https://x/2", 100, 100], None, [None, _CONTRIB_ID]]]
    items = [_item("item-2")]

    found = detect_uploaders(raw_items, items, directory)

    assert found == 1
    assert items[0].uploader_name == "Renée Müller"


def test_detect_uploaders_resolves_via_gaia_id_reference():
    directory = build_contributor_directory(_album_meta())
    raw_items = [["item-3", ["https://x/3", 100, 100], _CONTRIB_GAIA]]
    items = [_item("item-3")]

    found = detect_uploaders(raw_items, items, directory)

    assert found == 1
    assert items[0].uploader_name == "Renée Müller"


def test_detect_uploaders_falls_back_to_tuple_tail_scan_when_no_directory_match():
    raw_items = [
        ["1", ["https://x/1", 100, 100, "Alice Smith"]],
        ["2", ["https://x/2", 100, 100]],
    ]
    items = [_item("1"), _item("2")]

    found = detect_uploaders(raw_items, items, contributor_directory=None)

    assert found == 1
    assert items[0].uploader_name == "Alice Smith"
    assert items[1].uploader_name is None
    assert items[1].extra["unrecognized_tuple_tail"] == []


def test_detect_uploaders_does_not_mistake_a_number_or_hash_for_a_name():
    raw_items = [["1", ["https://x/1", 100, 100, 1786557102, "a1b2c3"]]]
    items = [_item("1")]

    found = detect_uploaders(raw_items, items, contributor_directory=None)

    assert found == 0
    assert items[0].extra["unrecognized_tuple_tail"] == [1786557102, "a1b2c3"]


def test_detect_uploaders_prefers_directory_over_tail_scan():
    directory = build_contributor_directory(_album_meta())
    # Both a directory reference AND a plausible bare-name tail are present;
    # the directory-backed name should win since it's the confirmed source.
    raw_items = [["item-4", ["https://x/4", 100, 100, "Fake Name", _OWNER_ID]]]
    items = [_item("item-4")]

    found = detect_uploaders(raw_items, items, directory)

    assert found == 1
    assert items[0].uploader_name == "Jeevaa Vijay"


def test_detect_uploaders_records_unmatched_items():
    directory = build_contributor_directory(_album_meta())
    raw_items = [["item-5", ["https://x/5", 100, 100, "AF1QipUnmatchedToken999x"]]]
    items = [_item("item-5")]

    found = detect_uploaders(raw_items, items, directory)

    assert found == 0
    assert items[0].uploader_name is None
