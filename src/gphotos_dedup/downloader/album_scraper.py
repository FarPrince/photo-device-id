"""Extracts the media items of a *public* Google Photos shared album.

There is no supported API for this anymore (Google removed third-party
shared-album access from the Photos Library API in March 2025, and the
replacement Picker API is a manual per-run picker, not a bulk-read endpoint
for a share link). This module instead drives a real, bundled Chromium
through Playwright and reads the rendered page the same way a human viewing
the link would see it -- which is inherently more fragile than a documented
API and can break if Google changes the album page's markup.

Everything Google-page-shape-specific is kept in this one module (plus
``uploader_detect.py``) so a future fix only has to touch here.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

from playwright.sync_api import Page, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from .media_item import MediaItem, MediaKind
from .uploader_detect import detect_uploaders

logger = logging.getLogger(__name__)

# Google's photo/video CDN always serves content from a *.googleusercontent.com
# host with a size/quality suffix appended after "=", e.g.
#   https://lh3.googleusercontent.com/pw/AP1...XYZ=w1200-h800-no
# Stripping everything from the last "=" onward gives the bare content URL we
# can re-append our own "=d" / "=dv" suffix to for an original-quality fetch.
_CDN_IMG_RE = re.compile(
    r"https://[\w.-]*googleusercontent\.com/[\w\-./]+?(?==w\d|=s\d|=d\b|=dv\b|=[a-zA-Z]\d|$)"
)
_SCROLL_PAUSE_MS = 900
_MAX_SCROLL_ROUNDS_WITHOUT_GROWTH = 6


@dataclass
class AlbumFetchResult:
    album_name: str
    share_url: str
    items: list[MediaItem]
    uploader_items_found: int


ProgressCallback = Callable[[str], None]


def _noop_progress(_message: str) -> None:
    return None


def fetch_album(
    share_url: str,
    *,
    detect_uploaders_flag: bool = True,
    headless: bool = True,
    progress: ProgressCallback | None = None,
) -> AlbumFetchResult:
    """Fetch every media item visible on a public shared-album page.

    Raises ``AlbumAccessError`` if the page looks like it requires sign-in or
    the URL doesn't resolve to a Google Photos share page at all -- both are
    real possibilities since this only supports public link-shared albums.
    """
    progress = progress or _noop_progress
    _validate_share_url(share_url)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=headless)
        try:
            page = browser.new_page(viewport={"width": 1400, "height": 1000})
            progress("Opening album page...")
            _open_album(page, share_url)

            album_name = _extract_album_name(page)
            progress(f"Album: {album_name!r} -- scrolling to load all items...")

            _scroll_until_stable(page, progress)

            items = _extract_items(page, album_name=album_name, share_url=share_url)
            if not items:
                raise AlbumAccessError(
                    "No photos or videos were found on that page. The album may be "
                    "empty, private, or Google may have changed the page layout."
                )
            progress(f"Found {len(items)} item(s).")

            uploader_items_found = 0
            if detect_uploaders_flag:
                progress("Looking up uploader names (this can be slow for big albums)...")
                uploader_items_found = detect_uploaders(page, items, progress=progress)

            return AlbumFetchResult(
                album_name=album_name,
                share_url=share_url,
                items=items,
                uploader_items_found=uploader_items_found,
            )
        finally:
            browser.close()


class AlbumAccessError(RuntimeError):
    """The share link couldn't be read as a public shared album."""


def _validate_share_url(share_url: str) -> None:
    host = urlparse(share_url).netloc.lower()
    allowed_hosts = {"photos.app.goo.gl", "photos.google.com", "goo.gl"}
    if not any(host == h or host.endswith("." + h) for h in allowed_hosts):
        raise AlbumAccessError(
            f"{share_url!r} doesn't look like a Google Photos share link "
            "(expected photos.app.goo.gl or photos.google.com/share/...)."
        )


def _open_album(page: Page, share_url: str) -> None:
    try:
        page.goto(share_url, wait_until="networkidle", timeout=30_000)
    except PlaywrightTimeoutError:
        # Album grids can keep long-polling in the background forever; a
        # "domcontentloaded" page is still usable for our purposes.
        pass

    _dismiss_known_overlays(page)

    if _looks_like_signin_wall(page):
        raise AlbumAccessError(
            "This link required signing in to view. Only public, "
            "link-shared albums (viewable by anyone with the link) are supported."
        )


def _dismiss_known_overlays(page: Page) -> None:
    for text in ("Accept all", "I agree", "Not now", "No thanks", "Reject all"):
        try:
            button = page.get_by_role("button", name=text, exact=False)
            if button.count() > 0:
                button.first.click(timeout=2000)
        except Exception:
            continue


def _looks_like_signin_wall(page: Page) -> bool:
    url = page.url.lower()
    if "accounts.google.com" in url or "/signin" in url or "servicelogin" in url:
        return True
    try:
        body_text = page.inner_text("body", timeout=2000).lower()
    except Exception:
        body_text = ""
    return "sign in" in body_text and "photos" not in body_text[:200]


def _extract_album_name(page: Page) -> str:
    for selector in ("h1", "[role='heading']"):
        try:
            heading = page.locator(selector).first
            text = heading.inner_text(timeout=3000).strip()
            if text:
                return _sanitize_folder_name(text)
        except Exception:
            continue
    return _sanitize_folder_name(urlparse(page.url).path.strip("/") or "Shared Album")


def _sanitize_folder_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().strip(".")
    return name or "Shared Album"


def _scroll_until_stable(page: Page, progress: ProgressCallback) -> None:
    previous_count = -1
    rounds_without_growth = 0
    while rounds_without_growth < _MAX_SCROLL_ROUNDS_WITHOUT_GROWTH:
        page.mouse.wheel(0, 15_000)
        page.wait_for_timeout(_SCROLL_PAUSE_MS)
        current_count = len(_CDN_IMG_RE.findall(page.content()))
        if current_count <= previous_count:
            rounds_without_growth += 1
        else:
            rounds_without_growth = 0
            progress(f"...{current_count} item(s) loaded so far")
        previous_count = current_count


def _extract_items(page: Page, *, album_name: str, share_url: str) -> list[MediaItem]:
    seen_urls: set[str] = set()
    items: list[MediaItem] = []

    thumbnails = page.locator("a[href*='/photo/'], a[href*='/share/']")
    thumb_count = thumbnails.count()
    for index in range(thumb_count):
        anchor = thumbnails.nth(index)
        try:
            img = anchor.locator("img").first
            src = img.get_attribute("src", timeout=1000)
        except Exception:
            src = None
        if not src:
            continue
        match = _CDN_IMG_RE.match(src)
        if not match:
            continue
        base_url = match.group(0)
        if base_url in seen_urls:
            continue
        seen_urls.add(base_url)

        is_video = _anchor_looks_like_video(anchor)
        width, height = _parse_dimensions_from_src(src)
        item_id = base_url.rsplit("/", 1)[-1][:40]

        items.append(
            MediaItem(
                item_id=item_id,
                base_url=base_url,
                kind=MediaKind.VIDEO if is_video else MediaKind.PHOTO,
                width=width,
                height=height,
                album_name=album_name,
                album_share_url=share_url,
            )
        )

    if not items:
        # Fallback: some album layouts don't wrap thumbnails in an <a>; scan
        # every <img> on the page instead.
        for src in _CDN_IMG_RE.findall(page.content()):
            if src in seen_urls:
                continue
            seen_urls.add(src)
            items.append(
                MediaItem(
                    item_id=src.rsplit("/", 1)[-1][:40],
                    base_url=src,
                    kind=MediaKind.PHOTO,
                    album_name=album_name,
                    album_share_url=share_url,
                )
            )

    return items


def _anchor_looks_like_video(anchor) -> bool:
    try:
        return anchor.locator(
            "[aria-label*='ideo' i], [class*='video' i], svg[class*='play' i]"
        ).count() > 0
    except Exception:
        return False


def _parse_dimensions_from_src(src: str) -> tuple[int | None, int | None]:
    match = re.search(r"=w(\d+)-h(\d+)", src)
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2))
