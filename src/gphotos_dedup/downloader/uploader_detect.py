"""Best-effort lookup of "who added this item" for a public shared album.

Confirmed against a real shared album (300 items, 5 contributors, all
matched) that the page's embedded album-metadata block -- the same
``data[3]`` list ``album_scraper.py`` already reads for ``album_id``/
``album_name`` -- also contains a contributor directory: entries shaped
like ``[opaque_id, gaia_id_digits, ..., [full_name, 1, None, first_name],
...]``, one for the album owner and one per contributor. Each item's raw
tuple in turn carries a back-reference to that same ``opaque_id`` somewhere
in its extra fields.

Only one real album has been checked, so instead of hard-coding the exact
indices seen there (owner at ``data[3][5]``, contributor list at
``data[3][9]``, item back-reference at ``entry[6]``), both
``build_contributor_directory`` and the item-side lookup recognize these
shapes structurally (by content, not position) so a future Google layout
change that merely moves things around still works.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from .media_item import MediaItem

ProgressCallback = Callable[[str], None]

_MAX_RECURSION_DEPTH = 8
_ID_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{15,60}$")
_GAIA_ID_RE = re.compile(r"^\d{5,25}$")


def detect_uploaders(
    raw_items: list,
    items: list[MediaItem],
    contributor_directory: dict[str, str] | None = None,
    *,
    progress: ProgressCallback | None = None,
) -> int:
    """Populate ``item.uploader_name`` in place; returns how many items that
    worked for. Prefers looking up each item's contributor back-reference in
    ``contributor_directory`` (see ``build_contributor_directory``); falls
    back to scanning the item's raw tuple for a bare name-shaped string, for
    albums where the directory isn't found or doesn't cover every item."""
    contributor_directory = contributor_directory or {}
    found = 0
    for raw_entry, item in zip(raw_items, items, strict=False):
        name = None
        if contributor_directory:
            ref = _find_contributor_ref(raw_entry, contributor_directory)
            if ref:
                name = contributor_directory[ref]
        if not name:
            name = _guess_name_from_tuple_tail(raw_entry)
        if name:
            item.uploader_name = name
            found += 1
        else:
            item.extra["unrecognized_tuple_tail"] = _tail(raw_entry)

    if progress:
        progress(f"Uploader lookup: found a name for {found}/{len(items)} item(s).")
    return found


def build_contributor_directory(album_meta: list) -> dict[str, str]:
    """Scan the album-metadata block for contributor/owner records and
    return an ``id -> name`` map, keyed by both the opaque token id and the
    numeric gaia id so item back-references using either form resolve."""
    directory: dict[str, str] = {}
    _walk_for_records(album_meta, directory, depth=0)
    return directory


def _walk_for_records(node, directory: dict[str, str], *, depth: int) -> None:
    if depth > _MAX_RECURSION_DEPTH:
        return
    if isinstance(node, list):
        if _looks_like_contributor_record(node):
            name = _extract_name_from_record(node)
            if name:
                directory[node[0]] = name
                directory[node[1]] = name
        for child in node:
            _walk_for_records(child, directory, depth=depth + 1)
    elif isinstance(node, dict):
        for value in node.values():
            _walk_for_records(value, directory, depth=depth + 1)


def _looks_like_contributor_record(node: list) -> bool:
    return (
        len(node) >= 2
        and isinstance(node[0], str)
        and bool(_ID_TOKEN_RE.match(node[0]))
        and isinstance(node[1], str)
        and bool(_GAIA_ID_RE.match(node[1]))
    )


def _extract_name_from_record(record: list) -> str | None:
    name = _find_name_tuple(record, depth=0)
    if name:
        return name
    if len(record) > 2 and isinstance(record[2], str) and record[2].strip():
        return record[2].strip()
    return None


def _find_name_tuple(node, *, depth: int) -> str | None:
    if depth > _MAX_RECURSION_DEPTH or node is None:
        return None
    if isinstance(node, list):
        if _looks_like_name_tuple(node):
            return node[0].strip()
        for child in node:
            found = _find_name_tuple(child, depth=depth + 1)
            if found:
                return found
    elif isinstance(node, dict):
        for value in node.values():
            found = _find_name_tuple(value, depth=depth + 1)
            if found:
                return found
    return None


def _looks_like_name_tuple(node: list) -> bool:
    return (
        len(node) == 4
        and node[1] == 1
        and node[2] is None
        and isinstance(node[0], str)
        and bool(node[0].strip())
        and isinstance(node[3], str)
        and bool(node[3].strip())
    )


def _find_contributor_ref(raw_entry, directory: dict[str, str], *, depth: int = 0) -> str | None:
    if depth > _MAX_RECURSION_DEPTH or raw_entry is None:
        return None
    if isinstance(raw_entry, str):
        return raw_entry if raw_entry in directory else None
    if isinstance(raw_entry, list):
        for child in raw_entry:
            found = _find_contributor_ref(child, directory, depth=depth + 1)
            if found:
                return found
    elif isinstance(raw_entry, dict):
        for value in raw_entry.values():
            found = _find_contributor_ref(value, directory, depth=depth + 1)
            if found:
                return found
    return None


def _tail(raw_entry) -> list:
    if not isinstance(raw_entry, list) or not isinstance(raw_entry[1], list):
        return []
    return raw_entry[1][3:]


def _guess_name_from_tuple_tail(raw_entry) -> str | None:
    for value in _tail(raw_entry):
        if _looks_like_plausible_name(value):
            return value.strip()
    return None


def _looks_like_plausible_name(value) -> bool:
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    if not (2 <= len(stripped) <= 61):
        return False
    if not stripped[0].isalpha():
        return False
    return all(ch.isalpha() or ch in " .'-" for ch in stripped)
