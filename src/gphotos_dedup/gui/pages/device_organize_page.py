"""Alternate entry point to the download page: organize a folder you
already downloaded yourself (e.g. via Google Photos' own "Download all",
while signed in) by camera device, for albums too large for the app's own
scraper to see in full -- see downloader/album_scraper.py's module
docstring for the confirmed ~300-item anonymous-share-link cap."""

from __future__ import annotations

from pathlib import Path

from platformdirs import user_downloads_dir
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...downloader.device_organizer import (
    DeviceGroup,
    DeviceKey,
    OrganizeSummary,
    organize_by_device,
    scan_devices,
)
from ..widgets.media_preview import MediaPreviewWidget
from ..workers import FunctionWorker


class DeviceOrganizePage(QWidget):
    organize_complete = Signal(object)  # Path -- the destination directory
    back_to_download = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._worker: FunctionWorker | None = None
        self._groups: list[DeviceGroup] = []
        self._name_by_device: dict[DeviceKey, str] = {}

        title = QLabel("Organize an already-downloaded album by camera")
        title.setStyleSheet("font-weight: bold; font-size: 14pt;")

        note = QLabel(
            "For albums too large for this app's own downloader to see in full (Google's "
            "anonymous share page caps out around 300 items), download everything yourself "
            'via Google Photos’ own "Download all" while signed in, then point this at that '
            "folder. Files are copied, never moved -- your original download is left untouched."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: gray;")

        back_button = QPushButton("<- Back to download a share link")
        back_button.clicked.connect(self.back_to_download.emit)

        self._source_input = QLineEdit(user_downloads_dir())
        source_browse = QPushButton("Browse...")
        source_browse.clicked.connect(lambda: self._browse(self._source_input))
        source_row = QHBoxLayout()
        source_row.addWidget(self._source_input, stretch=1)
        source_row.addWidget(source_browse)

        self._destination_input = QLineEdit(user_downloads_dir())
        dest_browse = QPushButton("Browse...")
        dest_browse.clicked.connect(lambda: self._browse(self._destination_input))
        dest_row = QHBoxLayout()
        dest_row.addWidget(self._destination_input, stretch=1)
        dest_row.addWidget(dest_browse)

        self._scan_button = QPushButton("Scan for devices")
        self._scan_button.clicked.connect(self._start_scan)

        self._device_list = QListWidget()
        self._device_list.currentRowChanged.connect(self._on_device_selected)

        self._preview = MediaPreviewWidget("Selected device's first file")
        self._info_label = QLabel("Scan a folder to see detected devices here.")
        self._info_label.setWordWrap(True)
        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("Who took these photos? (leave blank for Unknown Uploader)")
        self._name_input.setEnabled(False)
        self._name_input.textEdited.connect(self._on_name_edited)

        side_panel = QVBoxLayout()
        side_panel.addWidget(self._preview, stretch=1)
        side_panel.addWidget(self._info_label)
        side_panel.addWidget(QLabel("Assign to:"))
        side_panel.addWidget(self._name_input)

        middle_row = QHBoxLayout()
        middle_row.addWidget(self._device_list, stretch=1)
        middle_row.addLayout(side_panel, stretch=1)

        self._organize_button = QPushButton("Organize")
        self._organize_button.setEnabled(False)
        self._organize_button.clicked.connect(self._start_organize)

        self._progress_bar = QProgressBar()
        self._progress_bar.hide()

        self._status_label = QLabel("")
        self._status_label.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(note)
        layout.addWidget(back_button)
        layout.addWidget(QLabel("Folder you downloaded to:"))
        layout.addLayout(source_row)
        layout.addWidget(QLabel("Save organized copies into:"))
        layout.addLayout(dest_row)
        layout.addWidget(self._scan_button)
        layout.addLayout(middle_row, stretch=1)
        layout.addWidget(self._organize_button)
        layout.addWidget(self._progress_bar)
        layout.addWidget(self._status_label)

    def _browse(self, target_input: QLineEdit) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Choose folder", target_input.text())
        if chosen:
            target_input.setText(chosen)

    def _start_scan(self) -> None:
        source = Path(self._source_input.text())
        if not source.is_dir():
            self._status_label.setText(f"{source} is not a folder.")
            return

        self._scan_button.setEnabled(False)
        self._organize_button.setEnabled(False)
        self._status_label.setText("Scanning...")
        self._device_list.clear()
        self._name_by_device.clear()
        self._groups = []

        self._worker = FunctionWorker(scan_devices, source)
        self._worker.finished_ok.connect(self._on_scan_complete)
        self._worker.failed.connect(self._on_scan_failed)
        self._worker.start()

    def _on_scan_complete(self, groups: list[DeviceGroup]) -> None:
        self._scan_button.setEnabled(True)
        self._groups = groups
        if not groups:
            self._status_label.setText("No photos or videos found in that folder.")
            return
        total_files = sum(len(g.files) for g in groups)
        self._status_label.setText(f"Found {len(groups)} device(s) across {total_files} file(s).")
        for group in groups:
            self._device_list.addItem(QListWidgetItem(f"{group.label} ({len(group.files)} files)"))
        self._device_list.setCurrentRow(0)
        self._organize_button.setEnabled(True)

    def _on_scan_failed(self, message: str) -> None:
        self._scan_button.setEnabled(True)
        self._status_label.setText(f"Error: {message}")

    def _on_device_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._groups):
            return
        group = self._groups[row]
        self._preview.set_file(group.representative_file)
        self._info_label.setText(
            f"File: {group.representative_file.name}\n"
            f"Device: {group.label}\n"
            f"{len(group.files)} file(s) in this group"
        )
        self._name_input.setEnabled(True)
        self._name_input.setText(self._name_by_device.get(group.key, ""))

    def _on_name_edited(self, text: str) -> None:
        row = self._device_list.currentRow()
        if row < 0 or row >= len(self._groups):
            return
        self._name_by_device[self._groups[row].key] = text

    def _start_organize(self) -> None:
        destination = Path(self._destination_input.text())
        self._organize_button.setEnabled(False)
        self._scan_button.setEnabled(False)
        self._progress_bar.setRange(0, 0)
        self._progress_bar.show()
        self._status_label.setText("Organizing...")

        self._worker = FunctionWorker(
            organize_by_device,
            self._groups,
            dict(self._name_by_device),
            destination,
            progress=self._threadsafe_item_progress,
        )
        self._worker.item_progress.connect(self._on_item_progress)
        self._worker.finished_ok.connect(lambda summary: self._on_organize_complete(summary, destination))
        self._worker.failed.connect(self._on_organize_failed)
        self._worker.start()

    def _threadsafe_item_progress(self, completed: int, total: int) -> None:
        if self._worker is not None:
            self._worker.report_item_progress(completed, total)

    def _on_item_progress(self, completed: int, total: int) -> None:
        if self._progress_bar.maximum() != total:
            self._progress_bar.setRange(0, total)
        self._progress_bar.setValue(completed)

    def _on_organize_complete(self, summary: OrganizeSummary, destination: Path) -> None:
        self._organize_button.setEnabled(True)
        self._scan_button.setEnabled(True)
        self._progress_bar.hide()
        message = f"Copied {summary.copied_count} file(s) into {destination}."
        if summary.failed_items:
            message += f" {len(summary.failed_items)} file(s) failed: " + "; ".join(summary.failed_items)
        self._status_label.setText(message)
        self.organize_complete.emit(destination)

    def _on_organize_failed(self, message: str) -> None:
        self._organize_button.setEnabled(True)
        self._scan_button.setEnabled(True)
        self._progress_bar.hide()
        self._status_label.setText(f"Error: {message}")
