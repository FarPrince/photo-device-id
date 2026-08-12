"""Parser tests using JSON shapes captured from real czkawka_cli 12.0.1 runs
(dup, image, video) against local test files -- see parser.py's module
docstring for how the shapes were confirmed."""

from __future__ import annotations

import json

from gphotos_dedup.dedup.models import ScanKind
from gphotos_dedup.dedup.parser import CzkawkaOutputFormatError, parse_czkawka_json

DUP_JSON = """
{
  "2073": [
    [
      {"path": "/album/b/photo1_copy.jpg", "modified_date": 1786556933, "size": 2073, "hash": "aa"},
      {"path": "/album/a/photo1.jpg", "modified_date": 1786556933, "size": 2073, "hash": "aa"},
      {"path": "/album/a/photo1_exact_dup.jpg", "modified_date": 1786556933, "size": 2073, "hash": "aa"}
    ]
  ]
}
"""

IMAGE_JSON = """
[
  [
    {"path": "/album/a/pattern_big.jpg", "size": 31966, "width": 400, "height": 400, "modified_date": 1, "hashes": [], "difference": 0},
    {"path": "/album/b/pattern_small.jpg", "size": 18780, "width": 200, "height": 200, "modified_date": 1, "hashes": [], "difference": 3}
  ]
]
"""

VIDEO_JSON = """
[
  [
    {"path": "/album/vid_a/clip_big.mp4", "size": 22190, "modified_date": 1, "fps": 15.0, "codec": "h264", "bitrate": 32664, "width": 320, "height": 240, "duration": 5.0, "error": ""},
    {"path": "/album/vid_b/clip_small.mp4", "size": 15722, "modified_date": 1, "fps": 15.0, "codec": "h264", "bitrate": 22366, "width": 160, "height": 120, "duration": 5.0, "error": ""}
  ]
]
"""


def test_parses_duplicate_files_dict_of_groups_shape():
    groups = parse_czkawka_json(ScanKind.DUPLICATE_FILES, json.loads(DUP_JSON))

    assert len(groups) == 1
    group = groups[0]
    assert len(group.files) == 3
    assert group.largest_file.size_bytes == 2073
    assert {f.path.name for f in group.files} == {
        "photo1_copy.jpg",
        "photo1.jpg",
        "photo1_exact_dup.jpg",
    }


def test_parses_similar_images_flat_list_shape():
    groups = parse_czkawka_json(ScanKind.SIMILAR_IMAGES, json.loads(IMAGE_JSON))

    assert len(groups) == 1
    group = groups[0]
    assert group.largest_file.path.name == "pattern_big.jpg"
    other = group.other_files[0]
    assert other.path.name == "pattern_small.jpg"
    assert other.similarity_score == 3
    assert other.width == 200 and other.height == 200


def test_parses_similar_videos_flat_list_shape():
    groups = parse_czkawka_json(ScanKind.SIMILAR_VIDEOS, json.loads(VIDEO_JSON))

    assert len(groups) == 1
    group = groups[0]
    assert group.largest_file.path.name == "clip_big.mp4"
    assert group.other_files[0].duration_seconds == 5.0


def test_empty_result_produces_no_groups():
    assert parse_czkawka_json(ScanKind.SIMILAR_IMAGES, []) == []
    assert parse_czkawka_json(ScanKind.DUPLICATE_FILES, {}) == []


def test_single_file_group_is_dropped():
    raw = [[{"path": "/album/only.jpg", "size": 100}]]
    assert parse_czkawka_json(ScanKind.SIMILAR_IMAGES, raw) == []


def test_missing_required_field_raises_format_error():
    raw = [[{"size": 100}, {"path": "/album/b.jpg", "size": 100}]]
    try:
        parse_czkawka_json(ScanKind.SIMILAR_IMAGES, raw)
        assert False, "expected CzkawkaOutputFormatError"
    except CzkawkaOutputFormatError:
        pass
