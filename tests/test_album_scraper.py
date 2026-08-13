"""Tests for the plain-HTTP album scraper, using httpx.MockTransport so no
real network access (or Google Photos link) is needed.

The AF_initDataCallback shape used in the fixtures below mirrors what was
confirmed against a real working reference scraper
(github.com/lefuturiste/google-photos-album-crawler): each item is
``[id, [url, width, height]]`` and the album id/name live at ``data[3]``.
"""

from __future__ import annotations

import json

import httpx
import pytest

from gphotos_dedup.downloader.album_scraper import AlbumAccessError, fetch_album

ALBUM_ITEMS = [
    ["item-1", ["https://lh3.googleusercontent.com/photo1", 400, 300]],
    ["item-2", ["https://lh3.googleusercontent.com/photo2", 800, 600]],
]

CONTRIBUTOR_ID = "AF1QipTestContribToken02"
CONTRIBUTOR_GAIA = "114751704137544757005"

# Shape confirmed against a real shared album: [opaque_id, gaia_id_digits,
# ..., [full_name, 1, None, first_name], ...].
CONTRIBUTOR_RECORD = [
    CONTRIBUTOR_ID,
    CONTRIBUTOR_GAIA,
    None,
    None,
    None,
    [CONTRIBUTOR_ID, CONTRIBUTOR_GAIA],
    None,
    None,
    None,
    None,
    None,
    ["Alice Smith", 1, None, "Alice"],
    ["https://example.invalid/pic.jpg"],
    None,
    None,
    None,
    None,
    [2],
]

ALBUM_ITEMS_WITH_UPLOADER = [
    ["item-1", ["https://lh3.googleusercontent.com/photo1", 400, 300], None, [CONTRIBUTOR_ID]],
    ["item-2", ["https://lh3.googleusercontent.com/photo2", 800, 600]],
]


def _page_html(
    items=ALBUM_ITEMS, album_id="album-abc", album_name="Summer Trip", album_meta_tail=None
) -> str:
    album_meta = [album_id, album_name, *(album_meta_tail or [])]
    data = [None, items, None, album_meta]
    return (
        "<html><body>"
        "<script nonce=\"x\">AF_initDataCallback({key: 'ds:1', isError: false, "
        f"hash: '1', data:{json.dumps(data)}, sideChannel: {{}}}});</script>"
        "</body></html>"
    )


def _client_for(html: str, *, url: str = "https://photos.google.com/share/xyz") -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=html, request=request)

    return httpx.Client(transport=httpx.MockTransport(handler), base_url="https://photos.google.com")


def test_parses_items_and_album_name_from_embedded_json():
    client = _client_for(_page_html())

    result = fetch_album(
        "https://photos.google.com/share/xyz", detect_uploaders_flag=False, client=client
    )

    assert result.album_name == "Summer Trip"
    assert len(result.items) == 2
    assert {item.item_id for item in result.items} == {"item-1", "item-2"}
    first = next(i for i in result.items if i.item_id == "item-1")
    assert first.base_url == "https://lh3.googleusercontent.com/photo1"
    assert first.width == 400 and first.height == 300
    assert first.download_url() == "https://lh3.googleusercontent.com/photo1=d"
    assert first.download_url(video_variant=True) == "https://lh3.googleusercontent.com/photo1=dv"


def test_rejects_non_google_photos_url():
    with pytest.raises(AlbumAccessError):
        fetch_album("https://example.com/not-photos", client=_client_for(_page_html()))


def test_raises_when_no_embedded_data_found():
    client = _client_for("<html><body>Sign in to continue</body></html>")
    with pytest.raises(AlbumAccessError):
        fetch_album("https://photos.google.com/share/xyz", client=client)


def test_raises_on_signin_redirect():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="signed out", request=request)

    client = httpx.Client(
        transport=httpx.MockTransport(handler), base_url="https://accounts.google.com"
    )
    with pytest.raises(AlbumAccessError):
        fetch_album("https://photos.google.com/share/xyz", client=client)


def test_ignores_malformed_items_but_keeps_valid_ones():
    items = [
        ["good-1", ["https://lh3.googleusercontent.com/good1", 100, 100]],
        ["bad-missing-url", []],
        "not-even-a-list",
        ["good-2", ["https://lh3.googleusercontent.com/good2", 200, 200]],
    ]
    client = _client_for(_page_html(items=items))

    result = fetch_album(
        "https://photos.google.com/share/xyz", detect_uploaders_flag=False, client=client
    )

    assert {item.item_id for item in result.items} == {"good-1", "good-2"}


def test_parses_creation_time_from_item_timestamp_and_timezone_offset():
    items = [
        # entry[2] = epoch ms, entry[4] = signed tz offset in ms (confirmed
        # shape against a real album; entry[3] is an unrelated hash string).
        ["item-1", ["https://lh3.googleusercontent.com/photo1", 400, 300], 1785409750415, "hash", -14400000],
    ]
    client = _client_for(_page_html(items=items))

    result = fetch_album(
        "https://photos.google.com/share/xyz", detect_uploaders_flag=False, client=client
    )

    creation_time = result.items[0].creation_time
    assert creation_time is not None
    assert creation_time.utcoffset().total_seconds() == -14400
    assert creation_time.year == 2026 and creation_time.month == 7 and creation_time.day == 30


def test_missing_timestamp_leaves_creation_time_none():
    client = _client_for(_page_html())  # default ALBUM_ITEMS has no timestamp field

    result = fetch_album(
        "https://photos.google.com/share/xyz", detect_uploaders_flag=False, client=client
    )

    assert all(item.creation_time is None for item in result.items)


def test_resolves_uploader_name_from_contributor_directory_end_to_end():
    html = _page_html(items=ALBUM_ITEMS_WITH_UPLOADER, album_meta_tail=[None, None, CONTRIBUTOR_RECORD])
    client = _client_for(html)

    result = fetch_album("https://photos.google.com/share/xyz", client=client)

    assert result.uploader_items_found == 1
    item_1 = next(i for i in result.items if i.item_id == "item-1")
    item_2 = next(i for i in result.items if i.item_id == "item-2")
    assert item_1.uploader_name == "Alice Smith"
    assert item_2.uploader_name is None
