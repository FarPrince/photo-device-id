"""Side panel: the group's largest file's details (always shown) plus
whichever file is currently selected in the compare view."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFormLayout, QGroupBox, QLabel, QScrollArea, QVBoxLayout, QWidget

from ...dedup.models import FileEntry
from ...downloader.metadata import read_technical_metadata


class FileDetailsPanel(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        self._largest_box = QGroupBox("Largest file (kept by default)")
        self._largest_form = QFormLayout(self._largest_box)

        self._selected_box = QGroupBox("Selected file")
        self._selected_form = QFormLayout(self._selected_box)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.addWidget(self._largest_box)
        content_layout.addWidget(self._selected_box)
        content_layout.addStretch(1)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(content)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll_area)

    def set_largest(self, entry: FileEntry) -> None:
        _fill_form(self._largest_form, entry)

    def set_selected(self, entry: FileEntry) -> None:
        _fill_form(self._selected_form, entry)


def _fill_form(form: QFormLayout, entry: FileEntry) -> None:
    while form.rowCount():
        form.removeRow(0)

    metadata = read_technical_metadata(entry.path)

    _add_row(form, "Filename", metadata.get("filename"))
    _add_row(form, "Path", str(entry.path))
    _add_row(form, "Size", _format_size(entry.size_bytes))

    width = metadata.get("width", entry.width)
    height = metadata.get("height", entry.height)
    if width and height:
        _add_row(form, "Resolution", f"{width} x {height}")

    duration = metadata.get("duration_seconds", entry.duration_seconds)
    if duration:
        _add_row(form, "Duration", f"{duration:.1f}s")

    if metadata.get("codec"):
        _add_row(form, "Codec", metadata["codec"])
    if metadata.get("camera_make") or metadata.get("camera_model"):
        camera = " ".join(filter(None, [metadata.get("camera_make"), metadata.get("camera_model")]))
        _add_row(form, "Camera", camera)
    if metadata.get("date_taken"):
        _add_row(form, "Date taken", str(metadata["date_taken"]))

    if entry.similarity_score is not None:
        _add_row(form, "Similarity vs. largest", f"{entry.similarity_score:.2f}")

    google_metadata = metadata.get("google_metadata") or {}
    if google_metadata.get("uploader_name"):
        _add_row(form, "Uploaded by", google_metadata["uploader_name"])
    if google_metadata.get("album_name"):
        _add_row(form, "Album", google_metadata["album_name"])


def _add_row(form: QFormLayout, label: str, value: object) -> None:
    value_label = QLabel(str(value))
    value_label.setWordWrap(True)
    value_label.setTextInteractionFlags(
        value_label.textInteractionFlags() | Qt.TextInteractionFlag.TextSelectableByMouse
    )
    form.addRow(QLabel(label + ":"), value_label)


def _format_size(size_bytes: int) -> str:
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"
