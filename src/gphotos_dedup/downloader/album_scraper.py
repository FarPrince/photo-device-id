"""Extracts the media items of a *public* Google Photos shared album.

There is no supported API for this anymore (Google removed third-party
shared-album access from the Photos Library API in March 2025, and the
replacement Picker API is a manual per-run picker, not a bulk-read endpoint
for a share link). This module instead does a single plain HTTP GET of the
share URL and reads the same JSON blob the page itself embeds to render --
Google's shared-album page (like most of their web apps) server-renders its
initial state into a ``<script>AF_initDataCallback({...})</script>`` block
rather than fetching it client-side, so a real browser isn't needed to read
it. This was confirmed by inspecting a working reference implementation
(github.com/lefuturiste/google-photos-album-crawler) rather than guessed.

**Confirmed limitation, not a bug**: for a large album, Google's public
share page only embeds the first ~300 items server-side -- confirmed
against a real 637-item album where this consistently returned exactly
300. The rest load client-side via an internal, undocumented
``batchexecute`` RPC (``rpcids=snAcKc``) that a real browser's JS
constructs when the user scrolls -- confirmed by inspecting live network
traffic. This was tried: even a real headless browser, scrolled
programmatically all the way to the bottom of the loaded grid, does not
trigger it to load more, because the RPC apparently requires a signed-in
session -- an anonymous share-link viewer (browser or not) is capped at
whatever Google embeds up front. Google's own supported APIs don't help
either: the Photos Library API's shared-album listing has returned `403`
since March 2025 (signed in or not), and its replacement (the Picker API)
is a manual, one-item-at-a-time picker with no bulk "list this album"
call. The only way to get everything is Google's own "Download all" while
signed in, the same way a user would by hand -- see
``downloader/device_organizer.py`` for organizing a folder downloaded that
way.

One more thing that's still genuinely unverified (only one real album has
been checked):

- Per-item uploader/contributor info was assumed absent (the reference
  implementation's tuple shape only exposed id/url/width/height), but a
  real album fetch confirmed it IS present: the same ``data[3]`` block read
  here for the album id/name also holds a contributor directory, and each
  item's raw tuple carries a back-reference into it. See
  ``uploader_detect.py`` for the confirmed shapes.
- The reference tuple shape also didn't expose a creation timestamp, but a
  real fetch showed ``entry[2]`` is a millisecond Unix timestamp (checked
  against several items: all landed on plausible recent dates, not epoch-0
  or nonsense) and ``entry[4]`` a signed timezone offset in milliseconds
  matching it -- used for ``MediaItem.creation_time`` so downloaded files
  get sensible date-based names (Google doesn't expose original camera
  filenames to anonymous viewers at all -- verified by searching the raw
  page for IMG_/DSC_-style patterns and finding none). Only confirmed for
  photos in one real album; unverified whether it means "taken" vs.
  "added to album" vs. something else, or whether it holds for videos too.

We also don't get to look at anchor tags or icon overlays anymore to tell
photos from videos apart the way a browser-driven scrape could -- see
``MediaItem.kind``'s docstring for how that gets resolved instead.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import httpx

from .media_item import MediaItem
from .uploader_detect import build_contributor_directory, detect_uploaders

# We don't know up front which `AF_initDataCallback({key: 'ds:N', ...})`
# block on the page holds the album data, so every one is tried until one
# parses into the expected shape. The `data:` value itself is a JSON array
# containing further nested arrays (items-within-items), so a regex can't
# reliably capture it end-to-end -- `_iter_af_init_data_blocks` below finds
# the start of each block and then scans forward tracking bracket depth
# (and string literals, so a `[` or `]` inside a quoted string, e.g. an
# album name, doesn't throw off the count) to find its true end.
_AF_INIT_START_RE = re.compile(r"AF_initDataCallback\(\{")
_DATA_KEY_RE = re.compile(r"data\s*:\s*")

ProgressCallback = Callable[[str], None]


@dataclass
class AlbumFetchResult:
    album_name: str
    share_url: str
    items: list[MediaItem]
    uploader_items_found: int


class AlbumAccessError(RuntimeError):
    """The share link couldn't be read as a public shared album."""


def fetch_album(
    share_url: str,
    *,
    detect_uploaders_flag: bool = True,
    progress: ProgressCallback | None = None,
    client: httpx.Client | None = None,
) -> AlbumFetchResult:
    """Fetch every media item listed on a public shared-album page."""
    progress = progress or (lambda _msg: None)
    _validate_share_url(share_url)

    owns_client = client is None
    client = client or httpx.Client(
        follow_redirects=True,
        timeout=30.0,
        headers={"User-Agent": "Mozilla/5.0 (compatible; gphotos-dedup/0.1)"},
    )
    try:
        progress("Fetching album page...")
        response = client.get(share_url)
        response.raise_for_status()
        _check_not_a_signin_or_consent_wall(response)

        album_id, album_name, raw_items, album_meta = _extract_album_data(response.text)
        progress(f"Album: {album_name!r} -- {len(raw_items)} item(s) listed on the page.")

        # Keep raw/parsed entries paired while dropping unparseable ones, so
        # detect_uploaders() (which reads the raw tuple per parsed item)
        # can't drift out of alignment with items.
        pairs = [
            (entry, _parse_item(entry, album_name=album_name, share_url=share_url)) for entry in raw_items
        ]
        pairs = [(entry, item) for entry, item in pairs if item is not None]
        if not pairs:
            raise AlbumAccessError(
                "No photos or videos were found on that page. The album may be "
                "empty or private, or Google may have changed the page layout "
                "since this was written."
            )
        raw_items = [entry for entry, _item in pairs]
        items = [item for _entry, item in pairs]

        uploader_items_found = 0
        if detect_uploaders_flag:
            contributor_directory = build_contributor_directory(album_meta)
            uploader_items_found = detect_uploaders(
                raw_items, items, contributor_directory, progress=progress
            )

        return AlbumFetchResult(
            album_name=album_name,
            share_url=share_url,
            items=items,
            uploader_items_found=uploader_items_found,
        )
    finally:
        if owns_client:
            client.close()


def _validate_share_url(share_url: str) -> None:
    host = urlparse(share_url).netloc.lower()
    allowed_hosts = {"photos.app.goo.gl", "photos.google.com", "goo.gl"}
    if not any(host == h or host.endswith("." + h) for h in allowed_hosts):
        raise AlbumAccessError(
            f"{share_url!r} doesn't look like a Google Photos share link "
            "(expected photos.app.goo.gl or photos.google.com/share/...)."
        )


def _check_not_a_signin_or_consent_wall(response: httpx.Response) -> None:
    final_host = response.url.host or ""
    if "accounts.google.com" in final_host:
        raise AlbumAccessError(
            "This link required signing in to view. Only public, "
            "link-shared albums (viewable by anyone with the link) are supported."
        )
    if "consent.google.com" in final_host:
        raise AlbumAccessError(
            "Google redirected to a cookie-consent page instead of the album "
            "(this happens for some regions/IPs) -- this lightweight fetch "
            "doesn't handle that interstitial. Try again, or from a different "
            "network."
        )


def _extract_album_data(html: str) -> tuple[str | None, str, list, list]:
    for data_json in _iter_af_init_data_blocks(html):
        try:
            data = json.loads(data_json)
        except json.JSONDecodeError:
            continue

        raw_items = _get(data, 1)
        album_meta = _get(data, 3)
        if not isinstance(raw_items, list) or not raw_items:
            continue
        if not isinstance(album_meta, list) or len(album_meta) < 2:
            continue
        # A plausible album-items array: each entry is [id, [url, width, height, ...]].
        first = raw_items[0]
        if not (isinstance(first, list) and len(first) >= 2 and isinstance(first[1], list)):
            continue

        album_id = _get(album_meta, 0)
        album_name = _get(album_meta, 1) or "Shared Album"
        return album_id, _sanitize_folder_name(str(album_name)), raw_items, album_meta

    raise AlbumAccessError(
        "Couldn't find the album's embedded data on that page. Either the "
        "link requires signing in, the album is empty, or Google has "
        "changed the page's internal data format since this was written."
    )


def _iter_af_init_data_blocks(html: str):
    for start_match in _AF_INIT_START_RE.finditer(html):
        key_match = _DATA_KEY_RE.search(html, start_match.end())
        if key_match is None:
            continue
        value_start = key_match.end()
        if value_start >= len(html) or html[value_start] not in "[{":
            continue
        value_end = _find_balanced_end(html, value_start)
        if value_end is not None:
            yield html[value_start:value_end]


def _find_balanced_end(text: str, start: int) -> int | None:
    """Returns the index just past the bracket matching ``text[start]``,
    treating quoted-string contents as opaque (so a stray ``[``/``]``/``{``/
    ``}`` inside e.g. an album name doesn't throw the depth count off)."""
    closing = {"[": "]", "{": "}"}[text[start]]
    opening = text[start]
    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == opening:
            depth += 1
        elif ch == closing:
            depth -= 1
            if depth == 0:
                return i + 1
    return None


def _parse_item(entry: list, *, album_name: str, share_url: str) -> MediaItem | None:
    try:
        item_id = str(entry[0])
        url_info = entry[1]
        base_url = url_info[0]
        width = _as_int(_get(url_info, 1))
        height = _as_int(_get(url_info, 2))
    except (IndexError, TypeError):
        return None

    if not isinstance(base_url, str) or not base_url.startswith("http"):
        return None

    return MediaItem(
        item_id=item_id,
        base_url=base_url,
        width=width,
        height=height,
        creation_time=_parse_creation_time(_get(entry, 2), _get(entry, 4)),
        album_name=album_name,
        album_share_url=share_url,
        extra={"raw_tuple_length": len(entry) if isinstance(entry, list) else None},
    )


def _sanitize_folder_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().strip(".")
    return name or "Shared Album"


def _get(sequence, index):
    try:
        return sequence[index]
    except (IndexError, TypeError, KeyError):
        return None


def _as_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_creation_time(epoch_ms, tz_offset_ms) -> datetime | None:
    if not isinstance(epoch_ms, (int, float)):
        return None
    tz = timezone(timedelta(milliseconds=tz_offset_ms)) if isinstance(tz_offset_ms, (int, float)) else timezone.utc
    try:
        return datetime.fromtimestamp(epoch_ms / 1000, tz=tz)
    except (OverflowError, OSError, ValueError):
        return None
