"""Best-effort lookup of "who added this item" for a public shared album.

The lightweight (non-browser) scrape in ``album_scraper.py`` reads each
item as a bare ``[id, [url, width, height]]`` tuple from Google's embedded
page data -- the reference implementation that shape was confirmed against
doesn't expose a contributor/uploader field at all, and neither Google's
docs nor the old Library API's `contributorInfo` (which required the
sharing OAuth scope Google has since removed) suggest it's available to an
anonymous, not-signed-in viewer in the first place.

So this mostly can't find anything, and that's a real, expected outcome --
not a bug. What it does do: scan each item's raw tuple for any extra
elements beyond the three we already understand (id, url, width/height), in
case a future Google page format adds one that happens to be a plain
string that looks like a person's name. That's speculative on purpose, and
logged via ``extra["unrecognized_tuple_tail"]`` on the MediaItem so a human
can inspect what's actually there against a real album and tighten this up
if Google ever does expose it here.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from .media_item import MediaItem

_PLAUSIBLE_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]{1,60}$")

ProgressCallback = Callable[[str], None]


def detect_uploaders(
    raw_items: list,
    items: list[MediaItem],
    *,
    progress: ProgressCallback | None = None,
) -> int:
    """Populate ``item.uploader_name`` in place where a plausible name is
    found in the item's raw data; returns how many items that worked for."""
    found = 0
    for raw_entry, item in zip(raw_items, items, strict=False):
        name = _guess_name_from_tuple_tail(raw_entry)
        if name:
            item.uploader_name = name
            found += 1
        else:
            item.extra["unrecognized_tuple_tail"] = _tail(raw_entry)

    if progress:
        progress(f"Uploader lookup: found a name for {found}/{len(items)} item(s).")
    return found


def _tail(raw_entry) -> list:
    if not isinstance(raw_entry, list) or not isinstance(raw_entry[1], list):
        return []
    return raw_entry[1][3:]


def _guess_name_from_tuple_tail(raw_entry) -> str | None:
    for value in _tail(raw_entry):
        if isinstance(value, str) and _PLAUSIBLE_NAME_RE.match(value):
            return value.strip()
    return None
