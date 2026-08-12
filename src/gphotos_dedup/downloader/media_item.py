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
    (used for de-duplicating items seen across multiple scroll/scan passes).
    ``base_url`` is the content URL Google serves *without* a size/quality
    suffix; callers append ``=d`` (photo) or ``=dv`` (video) to it to get the
    original-quality bytes.
    """

    item_id: str
    base_url: str
    kind: MediaKind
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

    @property
    def original_quality_url(self) -> str:
        suffix = "=dv" if self.kind is MediaKind.VIDEO else "=d"
        return f"{self.base_url}{suffix}"
