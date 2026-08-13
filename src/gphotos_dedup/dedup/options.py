"""Options forms for each czkawka scan phase, mirroring czkawka_cli's flags.

Flags below are taken from czkawka's published CLI instructions
(``instructions/Instruction_CLI.md`` in the czkawka repo) at the version this
was written against. czkawka's CLI surface can change between releases, so
``dedup/czkawka_cli.py`` treats a nonzero/unexpected exit as a hard error
rather than silently swallowing it, and every options class carries an
``extra_args`` escape hatch for anything not modeled here -- check the
bundled binary's own ``--help`` output if a flag stops working after a
czkawka upgrade.

``ImageHashAlg``'s full member list (including ``VertGradient``,
``DoubleGradient``, ``Median``) was confirmed directly against the bundled
12.0.1 binary's own ``-g`` argument-parsing error message, not just the
docs -- the original three (``Mean``/``Gradient``/``Blockhash``) had missed
half of what that release actually accepts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class DuplicateSearchMethod(Enum):
    NAME = "NAME"
    SIZE = "SIZE"
    SIZE_NAME = "SIZE_NAME"
    HASH = "HASH"


class HashType(Enum):
    BLAKE3 = "BLAKE3"
    XXH3 = "XXH3"
    CRC32 = "CRC32"


class ImageHashAlg(Enum):
    MEAN = "Mean"
    GRADIENT = "Gradient"
    BLOCKHASH = "Blockhash"
    VERT_GRADIENT = "VertGradient"
    DOUBLE_GRADIENT = "DoubleGradient"
    MEDIAN = "Median"


@dataclass
class DuplicateOptions:
    search_method: DuplicateSearchMethod = DuplicateSearchMethod.HASH
    hash_type: HashType = HashType.BLAKE3
    minimal_file_size_bytes: int = 8192
    maximal_file_size_bytes: int | None = None
    excluded_directories: list[Path] = field(default_factory=list)
    excluded_glob_patterns: list[str] = field(default_factory=list)
    extra_args: list[str] = field(default_factory=list)

    def to_args(self, directories: list[Path]) -> list[str]:
        args = ["dup", "-d", *[str(d) for d in directories]]
        args += ["-s", self.search_method.value]
        if self.search_method is DuplicateSearchMethod.HASH:
            args += ["-t", self.hash_type.value]
        args += ["-m", str(self.minimal_file_size_bytes)]
        if self.maximal_file_size_bytes is not None:
            args += ["-i", str(self.maximal_file_size_bytes)]
        for excluded in self.excluded_directories:
            args += ["-e", str(excluded)]
        for pattern in self.excluded_glob_patterns:
            args += ["-E", pattern]
        args += self.extra_args
        return args


@dataclass
class SimilarImagesOptions:
    max_difference: int = 5
    """0-40, lower = stricter match."""
    hash_algorithm: ImageHashAlg = ImageHashAlg.GRADIENT
    hash_size: int = 16
    """One of 8, 16, 32, 64."""
    minimal_file_size_bytes: int = 16384
    maximal_file_size_bytes: int | None = None
    ignore_same_size: bool = False
    ignore_same_resolution: bool = False
    excluded_directories: list[Path] = field(default_factory=list)
    excluded_glob_patterns: list[str] = field(default_factory=list)
    extra_args: list[str] = field(default_factory=list)

    def to_args(self, directories: list[Path]) -> list[str]:
        args = ["image", "-d", *[str(d) for d in directories]]
        args += ["-s", str(self.max_difference)]
        args += ["-g", self.hash_algorithm.value]
        args += ["-c", str(self.hash_size)]
        args += ["-m", str(self.minimal_file_size_bytes)]
        if self.maximal_file_size_bytes is not None:
            args += ["-i", str(self.maximal_file_size_bytes)]
        if self.ignore_same_size:
            args.append("-J")
        if self.ignore_same_resolution:
            args.append("-Z")
        for excluded in self.excluded_directories:
            args += ["-e", str(excluded)]
        for pattern in self.excluded_glob_patterns:
            args += ["-E", pattern]
        args += self.extra_args
        return args


@dataclass
class SimilarVideosOptions:
    tolerance: int = 10
    """0-20, lower = stricter match."""
    scan_duration_seconds: int | None = None
    skip_forward_amount: int | None = None
    crop_detect: bool = True
    ignore_same_size: bool = False
    ignore_same_resolution: bool = False
    excluded_directories: list[Path] = field(default_factory=list)
    excluded_glob_patterns: list[str] = field(default_factory=list)
    extra_args: list[str] = field(default_factory=list)

    def to_args(self, directories: list[Path]) -> list[str]:
        args = ["video", "-d", *[str(d) for d in directories]]
        args += ["-t", str(self.tolerance)]
        if self.scan_duration_seconds is not None:
            args += ["-A", str(self.scan_duration_seconds)]
        if self.skip_forward_amount is not None:
            args += ["-U", str(self.skip_forward_amount)]
        args += ["-B", "true" if self.crop_detect else "false"]
        if self.ignore_same_size:
            args.append("-J")
        if self.ignore_same_resolution:
            args.append("-Z")
        for excluded in self.excluded_directories:
            args += ["-e", str(excluded)]
        for pattern in self.excluded_glob_patterns:
            args += ["-E", pattern]
        args += self.extra_args
        return args
