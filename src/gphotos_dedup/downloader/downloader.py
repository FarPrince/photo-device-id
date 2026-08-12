"""Streams original-quality bytes for a MediaItem to disk, with resume/retry."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

from .media_item import MediaItem

logger = logging.getLogger(__name__)

_MAX_ATTEMPTS = 4
_INITIAL_BACKOFF_SECONDS = 2.0
_CHUNK_SIZE = 1024 * 1024


@dataclass
class DownloadResult:
    item: MediaItem
    path: Path
    bytes_written: int
    resumed: bool


ProgressCallback = Callable[[MediaItem, int, int | None], None]
"""(item, bytes_downloaded_so_far, total_bytes_or_None)"""


class DownloadError(RuntimeError):
    def __init__(self, item: MediaItem, cause: Exception):
        super().__init__(f"Failed to download {item.item_id}: {cause}")
        self.item = item
        self.cause = cause


def download_item(
    item: MediaItem,
    destination: Path,
    *,
    client: httpx.Client | None = None,
    progress: ProgressCallback | None = None,
) -> DownloadResult:
    """Download ``item`` to ``destination``, resuming a partial ``.part`` file."""
    owns_client = client is None
    client = client or httpx.Client(timeout=60.0, follow_redirects=True)
    part_path = destination.with_suffix(destination.suffix + ".part")
    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        last_error: Exception | None = None
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            resume_from = part_path.stat().st_size if part_path.exists() else 0
            try:
                total = _stream_to_file(
                    client, item, part_path, resume_from=resume_from, progress=progress
                )
                part_path.replace(destination)
                return DownloadResult(
                    item=item,
                    path=destination,
                    bytes_written=total,
                    resumed=resume_from > 0,
                )
            except (httpx.HTTPError, OSError) as exc:
                last_error = exc
                if attempt < _MAX_ATTEMPTS:
                    time.sleep(_INITIAL_BACKOFF_SECONDS * (2 ** (attempt - 1)))
        raise DownloadError(item, last_error or RuntimeError("unknown error"))
    finally:
        if owns_client:
            client.close()


def _stream_to_file(
    client: httpx.Client,
    item: MediaItem,
    part_path: Path,
    *,
    resume_from: int,
    progress: ProgressCallback | None,
) -> int:
    headers = {"Range": f"bytes={resume_from}-"} if resume_from else {}
    mode = "ab" if resume_from else "wb"

    with client.stream("GET", item.original_quality_url, headers=headers) as response:
        if response.status_code == 416:
            # Range not satisfiable: the file is already complete (or the
            # server doesn't like our resume offset) -- start clean.
            resume_from = 0
            part_path.unlink(missing_ok=True)
            return _stream_to_file(
                client, item, part_path, resume_from=0, progress=progress
            )
        response.raise_for_status()

        content_range_total = _parse_content_range_total(response.headers.get("content-range"))
        content_length = response.headers.get("content-length")
        total = content_range_total or (
            resume_from + int(content_length) if content_length else None
        )

        written = resume_from
        with open(part_path, mode) as fh:
            for chunk in response.iter_bytes(_CHUNK_SIZE):
                fh.write(chunk)
                written += len(chunk)
                if progress:
                    progress(item, written, total)
        return written


def _parse_content_range_total(content_range: str | None) -> int | None:
    if not content_range or "/" not in content_range:
        return None
    tail = content_range.rsplit("/", 1)[-1]
    return int(tail) if tail.isdigit() else None
