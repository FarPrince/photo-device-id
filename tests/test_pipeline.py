"""End-to-end test of the download pipeline (scrape -> plan -> download ->
reconcile extension) against a fully mocked HTTP transport, so it exercises
the real code path without needing a live Google Photos link."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from gphotos_dedup.downloader.pipeline import download_album

ALBUM_HTML = (
    "<html><body>"
    "<script nonce=\"x\">AF_initDataCallback({key: 'ds:1', data:"
    + json.dumps(
        [
            None,
            [
                ["photo-1", ["https://lh3.googleusercontent.com/photo1", 10, 10]],
                ["video-1", ["https://lh3.googleusercontent.com/video1", 20, 20]],
            ],
            None,
            ["album-1", "My Album"],
        ]
    )
    + ", sideChannel: {}});</script></body></html>"
)

FAKE_JPEG_BYTES = b"\xff\xd8\xff\xe0fake jpeg bytes"
FAKE_MP4_BYTES = b"fake mp4 bytes, content-type is what matters here"


def _handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if "share" in url:
        return httpx.Response(200, text=ALBUM_HTML, request=request)
    if "photo1" in url:
        return httpx.Response(
            200, content=FAKE_JPEG_BYTES, headers={"content-type": "image/jpeg"}, request=request
        )
    if "video1" in url:
        # Deliberately requested with "=d" (photo suffix) first; the server
        # here always reports the true content-type, so the pipeline should
        # self-correct the file extension via reconcile_extension.
        return httpx.Response(
            200, content=FAKE_MP4_BYTES, headers={"content-type": "video/mp4"}, request=request
        )
    return httpx.Response(404, request=request)


def test_full_pipeline_downloads_and_organizes_files(tmp_path: Path):
    client = httpx.Client(transport=httpx.MockTransport(_handler))

    summary = download_album(
        "https://photos.google.com/share/xyz",
        tmp_path,
        detect_uploaders_flag=False,
        client=client,
    )

    assert summary.item_count == 2
    assert summary.failed_items == []
    assert summary.album_dir == tmp_path / "My Album"

    downloaded_files = sorted(p.name for p in summary.album_dir.iterdir())
    # video-1 was requested at ".../video1=d" first; since the mock always
    # answers with video/mp4 regardless of suffix, the very first attempt's
    # content-type already matches and no "=dv" retry/second write happens.
    assert any(name.endswith(".jpg") for name in downloaded_files)
    assert any(name.endswith(".mp4") for name in downloaded_files)
    assert not any(name.endswith(".json") for name in downloaded_files)

    jpeg_path = next(p for p in summary.album_dir.iterdir() if p.suffix == ".jpg")
    assert jpeg_path.read_bytes() == FAKE_JPEG_BYTES


def test_on_item_progress_reports_completed_and_total(tmp_path: Path):
    client = httpx.Client(transport=httpx.MockTransport(_handler))
    calls: list[tuple[int, int]] = []

    download_album(
        "https://photos.google.com/share/xyz",
        tmp_path,
        detect_uploaders_flag=False,
        client=client,
        on_item_progress=lambda completed, total: calls.append((completed, total)),
    )

    assert calls == [(1, 2), (2, 2)]
