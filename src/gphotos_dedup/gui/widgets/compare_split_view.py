"""The group comparison view: largest file on the left, its matches on the
right, split adjustable via the QSplitter's drag handle."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStyle,
    QVBoxLayout,
    QWidget,
)
from send2trash import send2trash

from ...dedup.models import FileEntry, Group
from .media_preview import MediaPreviewWidget

_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_THUMBNAIL_SIZE = 96


class CompareSplitView(QWidget):
    selection_changed = Signal(object)  # FileEntry
    files_deleted = Signal(list)  # list[FileEntry]

    def __init__(self, group: Group, parent: QWidget | None = None):
        super().__init__(parent)
        self._group = group

        self._largest_preview = MediaPreviewWidget("Largest file (kept by default)")
        self._largest_preview.set_file(group.largest_file.path)

        right = self._build_right_pane()

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)
        splitter.addWidget(self._largest_preview)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)

        self._populate_thumbnails()

    def _build_right_pane(self) -> QWidget:
        self._selected_preview = MediaPreviewWidget("Selected match")

        self._thumbnail_list = QListWidget()
        self._thumbnail_list.setViewMode(QListWidget.ViewMode.IconMode)
        self._thumbnail_list.setIconSize(QSize(_THUMBNAIL_SIZE, _THUMBNAIL_SIZE))
        self._thumbnail_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._thumbnail_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._thumbnail_list.setMaximumHeight(_THUMBNAIL_SIZE + 60)
        self._thumbnail_list.currentItemChanged.connect(self._on_current_item_changed)

        delete_button = QPushButton("Send selected to Trash")
        delete_button.clicked.connect(self._delete_selected)

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        button_row.addWidget(delete_button)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._selected_preview, stretch=1)
        layout.addWidget(self._thumbnail_list)
        layout.addLayout(button_row)
        return container

    def _populate_thumbnails(self) -> None:
        self._thumbnail_list.clear()
        for entry in self._group.other_files:
            item = QListWidgetItem(_icon_for(entry), f"{entry.path.name}\n{_format_size(entry.size_bytes)}")
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self._thumbnail_list.addItem(item)
        if self._thumbnail_list.count():
            self._thumbnail_list.setCurrentRow(0)

    def _on_current_item_changed(self, current: QListWidgetItem | None, _previous) -> None:
        if current is None:
            return
        entry: FileEntry = current.data(Qt.ItemDataRole.UserRole)
        self._selected_preview.set_file(entry.path)
        self.selection_changed.emit(entry)

    def _delete_selected(self) -> None:
        selected_items = self._thumbnail_list.selectedItems()
        if not selected_items:
            return
        entries: list[FileEntry] = [item.data(Qt.ItemDataRole.UserRole) for item in selected_items]

        names = "\n".join(f"  - {e.path.name}" for e in entries)
        confirmed = QMessageBox.question(
            self,
            "Send to Trash",
            f"Send {len(entries)} file(s) to the OS trash?\n\n{names}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirmed != QMessageBox.StandardButton.Yes:
            return

        failures: list[str] = []
        deleted: list[FileEntry] = []
        for entry in entries:
            try:
                send2trash(str(entry.path))
                deleted.append(entry)
            except OSError as exc:
                failures.append(f"{entry.path.name}: {exc}")

        for entry in deleted:
            self._group.files.remove(entry)
        self._populate_thumbnails()

        if failures:
            QMessageBox.warning(self, "Some files couldn't be deleted", "\n".join(failures))
        if deleted:
            self.files_deleted.emit(deleted)


def _icon_for(entry: FileEntry) -> QIcon:
    if entry.path.suffix.lower() in _VIDEO_EXTENSIONS:
        style = QWidget().style()
        return style.standardIcon(QStyle.StandardPixmap.SP_MediaPlay)
    pixmap = QPixmap(str(entry.path))
    if pixmap.isNull():
        style = QWidget().style()
        return style.standardIcon(QStyle.StandardPixmap.SP_FileIcon)
    scaled = pixmap.scaled(
        _THUMBNAIL_SIZE,
        _THUMBNAIL_SIZE,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    return QIcon(scaled)


def _format_size(size_bytes: int) -> str:
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"
