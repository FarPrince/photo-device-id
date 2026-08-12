"""In-memory representation of a czkawka scan result."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class ScanKind(Enum):
    DUPLICATE_FILES = "duplicate_files"
    SIMILAR_IMAGES = "similar_images"
    SIMILAR_VIDEOS = "similar_videos"


@dataclass(slots=True)
class FileEntry:
    path: Path
    size_bytes: int
    width: int | None = None
    height: int | None = None
    duration_seconds: float | None = None
    similarity_score: float | None = None
    """Lower is more similar; ``None`` for exact-duplicate results where
    every file in the group is byte-identical."""


@dataclass(slots=True)
class Group:
    kind: ScanKind
    files: list[FileEntry] = field(default_factory=list)

    @property
    def largest_file(self) -> FileEntry:
        return max(self.files, key=lambda f: f.size_bytes)

    @property
    def other_files(self) -> list[FileEntry]:
        largest = self.largest_file
        return [f for f in self.files if f is not largest]

    @property
    def wasted_bytes(self) -> int:
        return sum(f.size_bytes for f in self.other_files)


@dataclass(slots=True)
class ScanResult:
    kind: ScanKind
    groups: list[Group] = field(default_factory=list)

    @property
    def total_wasted_bytes(self) -> int:
        return sum(group.wasted_bytes for group in self.groups)
