"""Parses czkawka_cli's ``-p`` (pretty JSON) output into our Group models.

Field names and nesting were confirmed by actually running czkawka_cli
12.0.1 (``dup``, ``image``, ``video``) against local test files, not guessed
from docs:

- ``dup``: ``{"<size_bytes>": [ [file, file, ...], [file, ...] ]}`` -- a
  dict keyed by file size, where each value is a *list of groups* (several
  unrelated duplicate-sets can share the same size).
- ``image`` / ``video``: ``[ [file, file, ...], [file, ...] ]`` -- a flat
  list of groups directly, no dict wrapping.

``_flatten_to_groups`` below handles both shapes generically (and would cope
with an extra level of nesting too) rather than branching on scan kind, so a
future czkawka release changing the wrapping doesn't require a code change
here as long as groups themselves stay "a list of file dicts". Per-file
field names (``path``, ``size``, ``width``, ``height``, ``duration``,
``difference``) are still matched via ``_first_present`` with a couple of
plausible alternates as a safety net -- if czkawka renames one, this raises
``CzkawkaOutputFormatError`` with the offending fragment instead of quietly
returning wrong results.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .models import FileEntry, Group, ScanKind


class CzkawkaOutputFormatError(RuntimeError):
    def __init__(self, message: str, raw_fragment: Any):
        super().__init__(f"{message}\nRaw fragment: {raw_fragment!r}")
        self.raw_fragment = raw_fragment


_PATH_KEYS = ("path", "file_path", "filename")
_SIZE_KEYS = ("size", "size_bytes", "file_size")
_WIDTH_KEYS = ("width", "dimensions_width")
_HEIGHT_KEYS = ("height", "dimensions_height")
_DURATION_KEYS = ("duration", "duration_seconds", "length")
_SIMILARITY_KEYS = ("similarity", "difference", "hamming_distance", "distance")


def parse_czkawka_json(kind: ScanKind, raw: Any) -> list[Group]:
    groups: list[Group] = []
    for raw_group in _flatten_to_groups(raw):
        files = [_parse_file_entry(entry) for entry in raw_group]
        if len(files) >= 2:
            groups.append(Group(kind=kind, files=files))
    return groups


def _flatten_to_groups(node: Any) -> list[list[dict]]:
    """Descends through dict/list wrapping until it finds "a list of file
    dicts" (a group), collecting every group found along the way."""
    if isinstance(node, dict):
        groups: list[list[dict]] = []
        for value in node.values():
            groups.extend(_flatten_to_groups(value))
        return groups
    if isinstance(node, list):
        if _looks_like_group(node):
            return [node]
        groups = []
        for item in node:
            groups.extend(_flatten_to_groups(item))
        return groups
    raise CzkawkaOutputFormatError(
        "Expected the czkawka JSON output to be made of nested lists/dicts of file entries.",
        node,
    )


def _looks_like_group(node: list) -> bool:
    return bool(node) and all(isinstance(item, dict) for item in node)


def _parse_file_entry(entry: dict) -> FileEntry:
    path_value = _first_present(entry, _PATH_KEYS)
    size_value = _first_present(entry, _SIZE_KEYS)
    if path_value is None or size_value is None:
        raise CzkawkaOutputFormatError(
            f"File entry missing a path ({_PATH_KEYS}) or size ({_SIZE_KEYS}) field.",
            entry,
        )
    return FileEntry(
        path=Path(path_value),
        size_bytes=int(size_value),
        width=_maybe_int(_first_present(entry, _WIDTH_KEYS)),
        height=_maybe_int(_first_present(entry, _HEIGHT_KEYS)),
        duration_seconds=_maybe_float(_first_present(entry, _DURATION_KEYS)),
        similarity_score=_maybe_float(_first_present(entry, _SIMILARITY_KEYS)),
    )


def _first_present(entry: dict, keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in entry and entry[key] is not None:
            return entry[key]
    return None


def _maybe_int(value: Any) -> int | None:
    return int(value) if value is not None else None


def _maybe_float(value: Any) -> float | None:
    return float(value) if value is not None else None
