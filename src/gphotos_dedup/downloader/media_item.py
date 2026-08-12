"""Data model for a single photo/video discovered in a shared album."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class MediaKind(Enum):
    PHOTO = "photo"
    VIDEO = "video"


@dataclass(slots=True)
class MediaItem:
    """One media item found on a public Google Photos shared-album page.

    ``item_id`` is Google's internal identifier for the item within the album
    (used for de-duplicating items). ``base_url`` is the content URL Google
    serves *without* a size/quality suffix.

    ``kind`` is only a best guess at scrape time (the page data we can read
    without a browser doesn't reliably say photo-vs-video) -- it's used to
    pick a default file extension if Google doesn't give us a filename, and
    ``downloader.py`` corrects it for real from the HTTP response's
    Content-Type once the item is actually downloaded.
    """

    item_id: str
    base_url: str
    kind: MediaKind = MediaKind.PHOTO
    width: int | None = None
    height: int | None = None
    mime_type: str | None = None
    filename: str | None = None
    creation_time: datetime | None = None
    description: str | None = None
    uploader_name: str | None = None
    album_name: str | None = None
    album_share_url: str | None = None
    extra: dict = field(default_factory=dict)

    def download_url(self, *, video_variant: bool = False) -> str:
        """``=d`` gets original-quality bytes for photos and (per most
        community reverse-engineering of this URL scheme) for videos too.
        ``video_variant=True`` requests ``=dv`` instead, as a fallback for
        the case -- unverified here, see downloader.py -- where a given
        video item needs it specifically."""
        return f"{self.base_url}={'dv' if video_variant else 'd'}"
