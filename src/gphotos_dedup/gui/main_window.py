"""Wires the wizard together: Download -> Duplicates -> Similar images ->
Similar videos, each scan phase gated behind an options screen the user
must explicitly confirm before anything runs."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QMainWindow, QMessageBox, QProgressBar, QStackedWidget

from ..dedup.czkawka_cli import (
    run_duplicate_scan,
    run_similar_images_scan,
    run_similar_videos_scan,
)
from ..dedup.models import ScanResult
from ..downloader.pipeline import AlbumDownloadSummary
from .pages.device_organize_page import DeviceOrganizePage
from .pages.download_page import DownloadPage
from .pages.review_page import ReviewPage
from .pages.scan_options_page import (
    DuplicateOptionsPage,
    SimilarImagesOptionsPage,
    SimilarVideosOptionsPage,
)
from .resources import app_icon
from .workers import FunctionWorker


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Shared Album Downloader (GPhotos)")
        self.setWindowIcon(app_icon())
        self.resize(1280, 860)

        self._album_dir: Path | None = None
        self._active_worker: FunctionWorker | None = None

        self._download_page = DownloadPage()
        self._device_organize_page = DeviceOrganizePage()
        self._dup_options_page = DuplicateOptionsPage()
        self._dup_review_page = ReviewPage("Continue to similar images ->")
        self._image_options_page = SimilarImagesOptionsPage()
        self._image_review_page = ReviewPage("Continue to similar videos ->")
        self._video_options_page = SimilarVideosOptionsPage()
        self._video_review_page = ReviewPage("Finish")

        self._stack = QStackedWidget()
        for page in (
            self._download_page,
            self._device_organize_page,
            self._dup_options_page,
            self._dup_review_page,
            self._image_options_page,
            self._image_review_page,
            self._video_options_page,
            self._video_review_page,
        ):
            self._stack.addWidget(page)
        self.setCentralWidget(self._stack)

        # czkawka_cli runs as a single blocking subprocess call with no
        # intermediate progress output we can parse reliably, so this is a
        # busy/indeterminate indicator (bouncing block), not a real percent
        # complete -- shown next to the status bar's phase message.
        self._scan_progress_bar = QProgressBar()
        self._scan_progress_bar.setRange(0, 0)
        self._scan_progress_bar.setMaximumWidth(160)
        self._scan_progress_bar.setTextVisible(False)
        self._scan_progress_bar.hide()
        self.statusBar().addPermanentWidget(self._scan_progress_bar)

        self._download_page.download_complete.connect(self._on_download_complete)
        self._download_page.organize_instead.connect(
            lambda: self._goto(self._device_organize_page)
        )
        self._device_organize_page.back_to_download.connect(
            lambda: self._goto(self._download_page)
        )
        self._device_organize_page.organize_complete.connect(self._on_organize_complete)
        self._dup_options_page.run_clicked.connect(
            lambda options: self._run_scan_phase(
                "Scanning for duplicate files...", run_duplicate_scan, options, self._dup_review_page
            )
        )
        self._dup_review_page.continue_clicked.connect(
            lambda: self._goto(self._image_options_page)
        )
        self._image_options_page.run_clicked.connect(
            lambda options: self._run_scan_phase(
                "Scanning for similar images...", run_similar_images_scan, options, self._image_review_page
            )
        )
        self._image_review_page.continue_clicked.connect(
            lambda: self._goto(self._video_options_page)
        )
        self._video_options_page.run_clicked.connect(
            lambda options: self._run_scan_phase(
                "Scanning for similar videos...", run_similar_videos_scan, options, self._video_review_page
            )
        )
        self._video_review_page.continue_clicked.connect(self._on_finished)

    def _goto(self, page) -> None:
        if self._album_dir is not None and hasattr(page, "set_directories"):
            page.set_directories([self._album_dir])
        self._stack.setCurrentWidget(page)

    def _on_download_complete(self, summary: AlbumDownloadSummary) -> None:
        self._album_dir = summary.album_dir
        self._goto(self._dup_options_page)

    def _on_organize_complete(self, destination: Path) -> None:
        self._album_dir = destination
        self._goto(self._dup_options_page)

    def _run_scan_phase(
        self,
        busy_message: str,
        scan_fn: Callable[[list[Path], object], ScanResult],
        options: object,
        review_page: ReviewPage,
    ) -> None:
        if self._album_dir is None:
            QMessageBox.warning(self, "No album downloaded", "Download an album first.")
            return

        self.statusBar().showMessage(busy_message)
        self._scan_progress_bar.show()
        self.setEnabled(False)

        self._active_worker = FunctionWorker(scan_fn, [self._album_dir], options)
        self._active_worker.finished_ok.connect(
            lambda result: self._on_scan_complete(result, review_page)
        )
        self._active_worker.failed.connect(self._on_scan_failed)
        self._active_worker.start()

    def _on_scan_complete(self, result: ScanResult, review_page: ReviewPage) -> None:
        self.setEnabled(True)
        self._scan_progress_bar.hide()
        self.statusBar().clearMessage()
        review_page.set_scan_result(result)
        self._goto(review_page)

    def _on_scan_failed(self, message: str) -> None:
        self.setEnabled(True)
        self._scan_progress_bar.hide()
        self.statusBar().clearMessage()
        if "czkawka_cli" in message.lower():
            QMessageBox.critical(
                self,
                "czkawka_cli not found",
                "The bundled czkawka_cli couldn't be found. In development, run "
                "packaging/fetch_czkawka.py to vendor it first.\n\n" + message,
            )
        else:
            QMessageBox.critical(self, "Scan failed", message)

    def _on_finished(self) -> None:
        QMessageBox.information(
            self,
            "Done",
            f"Finished reviewing {self._album_dir}." if self._album_dir else "Finished.",
        )
