"""Step 0: paste a public shared-album link and download it."""

from __future__ import annotations

from pathlib import Path

from platformdirs import user_downloads_dir
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...downloader.pipeline import AlbumDownloadSummary, download_album
from ..workers import FunctionWorker


class DownloadPage(QWidget):
    download_complete = Signal(object)  # AlbumDownloadSummary
    organize_instead = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._worker: FunctionWorker | None = None

        title = QLabel("Step 0: Download a shared album")
        title.setStyleSheet("font-weight: bold; font-size: 14pt;")

        organize_instead_button = QPushButton(
            "Already downloaded the album yourself? Organize that folder instead ->"
        )
        organize_instead_button.setFlat(True)
        organize_instead_button.clicked.connect(self.organize_instead.emit)

        self._url_input = QLineEdit()
        self._url_input.setPlaceholderText("https://photos.app.goo.gl/... (must be a public share link)")

        self._downloads_dir_input = QLineEdit(user_downloads_dir())
        browse_button = QPushButton("Browse...")
        browse_button.clicked.connect(self._browse_downloads_dir)
        dir_row = QHBoxLayout()
        dir_row.addWidget(self._downloads_dir_input, stretch=1)
        dir_row.addWidget(browse_button)

        self._detect_uploaders_checkbox = QCheckBox(
            "Attempt to detect who uploaded each item (best-effort; often unavailable for public albums)"
        )
        self._detect_uploaders_checkbox.setChecked(True)

        self._fetch_button = QPushButton("Fetch && Download")
        self._fetch_button.clicked.connect(self._start_download)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 0)  # indeterminate until the item count is known
        self._progress_bar.hide()

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(organize_instead_button)
        layout.addWidget(QLabel("Shared album link:"))
        layout.addWidget(self._url_input)
        layout.addWidget(QLabel("Save into:"))
        layout.addLayout(dir_row)
        layout.addWidget(self._detect_uploaders_checkbox)
        layout.addWidget(self._fetch_button)
        layout.addWidget(self._progress_bar)
        layout.addWidget(self._log, stretch=1)

    def _browse_downloads_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Choose Downloads folder", self._downloads_dir_input.text())
        if chosen:
            self._downloads_dir_input.setText(chosen)

    def _start_download(self) -> None:
        url = self._url_input.text().strip()
        if not url:
            self._append_log("Paste a shared album link first.")
            return

        self._fetch_button.setEnabled(False)
        self._log.clear()
        self._progress_bar.setRange(0, 0)  # back to indeterminate: fetching, count not known yet
        self._progress_bar.show()

        self._worker = FunctionWorker(
            download_album,
            url,
            Path(self._downloads_dir_input.text()),
            detect_uploaders_flag=self._detect_uploaders_checkbox.isChecked(),
            progress=self._threadsafe_progress,
            on_item_progress=self._threadsafe_item_progress,
        )
        self._worker.progress.connect(self._append_log)
        self._worker.item_progress.connect(self._on_item_progress)
        self._worker.finished_ok.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.start()

    def _threadsafe_progress(self, message: str) -> None:
        # download_album() runs on the worker QThread and calls this directly;
        # re-emit through the worker's Qt signal so the log update happens on
        # the UI thread.
        if self._worker is not None:
            self._worker.report_progress(message)

    def _threadsafe_item_progress(self, completed: int, total: int) -> None:
        if self._worker is not None:
            self._worker.report_item_progress(completed, total)

    def _on_item_progress(self, completed: int, total: int) -> None:
        if self._progress_bar.maximum() != total:
            self._progress_bar.setRange(0, total)
        self._progress_bar.setValue(completed)

    def _append_log(self, message: str) -> None:
        self._log.appendPlainText(message)

    def _on_success(self, summary: AlbumDownloadSummary) -> None:
        self._fetch_button.setEnabled(True)
        self._progress_bar.hide()
        self._append_log(f"Uploader info found for {summary.uploader_items_found}/{summary.item_count} item(s).")
        if summary.failed_items:
            self._append_log(f"{len(summary.failed_items)} item(s) failed:")
            for failure in summary.failed_items:
                self._append_log(f"  - {failure}")
        self.download_complete.emit(summary)

    def _on_failure(self, message: str) -> None:
        self._fetch_button.setEnabled(True)
        self._progress_bar.hide()
        self._append_log(f"Error: {message}")
