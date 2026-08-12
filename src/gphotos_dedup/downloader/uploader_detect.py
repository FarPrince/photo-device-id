"""Best-effort lookup of "who added this item" for a public shared album.

Google does not document or guarantee this information is exposed to
anonymous (not-signed-in) viewers of a public share link, and the existing
open-source album scrapers we looked at while building this tool do not
capture it. This module tries anyway, opening each item's detail view and
reading whatever byline text is rendered -- but it must never invent a name,
and callers must treat ``None`` as "genuinely unknown", not "bug".

If this comes back empty for the whole album, the downloader falls back to a
flat folder layout instead of a fake "Unknown Uploader" folder for everyone.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from playwright.sync_api import Page

from .media_item import MediaItem

_ADDED_BY_RE = re.compile(r"(?:added|uploaded|shared)\s+by\s+(.+)", re.IGNORECASE)
_PER_ITEM_TIMEOUT_MS = 2500

ProgressCallback = Callable[[str], None]


def detect_uploaders(
    page: Page,
    items: list[MediaItem],
    *,
    progress: ProgressCallback | None = None,
) -> int:
    """Populate ``item.uploader_name`` in place where possible.

    Returns how many items an uploader name was actually found for, so the
    caller can show the user an honest "found for X/Y items" summary rather
    than silently guessing.
    """
    found = 0
    total = len(items)
    for index, item in enumerate(items):
        name = _detect_one(page, item)
        if name:
            item.uploader_name = name
            found += 1
        if progress and (index % 10 == 0 or index == total - 1):
            progress(f"Uploader lookup: {index + 1}/{total} (found {found})")
    return found


def _detect_one(page: Page, item: MediaItem) -> str | None:
    locator = page.locator(f"img[src^='{item.base_url}']").first
    try:
        if locator.count() == 0:
            return None
        locator.click(timeout=_PER_ITEM_TIMEOUT_MS)
    except Exception:
        return None

    name = _read_byline(page)

    for close_selector in ("[aria-label='Close' i]", "[aria-label='Back' i]"):
        try:
            close_button = page.locator(close_selector).first
            if close_button.count() > 0:
                close_button.click(timeout=1000)
                break
        except Exception:
            continue
    else:
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass

    return name


def _read_byline(page: Page) -> str | None:
    for selector in ("[aria-label*='info' i]", "[data-tooltip*='info' i]"):
        try:
            info_button = page.locator(selector).first
            if info_button.count() > 0:
                info_button.click(timeout=1500)
                break
        except Exception:
            continue

    try:
        text = page.inner_text("body", timeout=_PER_ITEM_TIMEOUT_MS)
    except Exception:
        return None

    match = _ADDED_BY_RE.search(text)
    if not match:
        return None
    name = match.group(1).strip().splitlines()[0].strip(" .")
    return name or None
