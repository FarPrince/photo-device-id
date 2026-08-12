"""Ties the scraper, organizer, downloader and metadata modules together
into the single "fetch + download everything" operation the GUI triggers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import httpx

from .album_scraper import AlbumFetchResult, ProgressCallback, fetch_album
from .downloader import download_item
from .metadata import write_sidecar
from .organizer import plan_album_layout, reconcile_extension


@dataclass
class AlbumDownloadSummary:
    album_dir: Path
    item_count: int
    uploader_items_found: int
    failed_items: list[str]


def download_album(
    share_url: str,
    downloads_dir: Path,
    *,
    detect_uploaders_flag: bool = True,
    progress: ProgressCallback | None = None,
    client: httpx.Client | None = None,
) -> AlbumDownloadSummary:
    """``client`` is an injection point for tests (e.g. httpx.MockTransport);
    real callers should leave it unset and let this manage its own."""
    progress = progress or (lambda _msg: None)
    owns_client = client is None
    client = client or httpx.Client(timeout=60.0, follow_redirects=True)

    try:
        fetch_result: AlbumFetchResult = fetch_album(
            share_url, detect_uploaders_flag=detect_uploaders_flag, progress=progress, client=client
        )
        plans = plan_album_layout(
            fetch_result.items, album_name=fetch_result.album_name, downloads_dir=downloads_dir
        )

        failed_items: list[str] = []
        for index, plan in enumerate(plans, start=1):
            progress(f"Downloading {index}/{len(plans)}: {plan.destination.name}")
            try:
                result = download_item(plan.item, plan.destination, client=client)
                final_path = reconcile_extension(result.path, result.content_type)
                write_sidecar(plan.item, final_path)
            except Exception as exc:  # noqa: BLE001 - one bad item shouldn't abort the run
                failed_items.append(f"{plan.destination.name}: {exc}")
    finally:
        if owns_client:
            client.close()

    album_dir = downloads_dir / _first_path_component_after(downloads_dir, plans)
    progress(f"Done. {len(plans) - len(failed_items)}/{len(plans)} downloaded.")

    return AlbumDownloadSummary(
        album_dir=album_dir,
        item_count=len(plans),
        uploader_items_found=fetch_result.uploader_items_found,
        failed_items=failed_items,
    )


def _first_path_component_after(base: Path, plans) -> str:
    if not plans:
        return ""
    return plans[0].destination.relative_to(base).parts[0]
