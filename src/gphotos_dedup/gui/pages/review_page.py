"""Lists a scan's groups and lets the user visually confirm/delete matches."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...dedup.models import Group, ScanResult
from ..widgets.compare_split_view import CompareSplitView
from ..widgets.file_details_panel import FileDetailsPanel


class ReviewPage(QWidget):
    continue_clicked = Signal()

    def __init__(self, continue_label: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._scan_result: ScanResult | None = None
        self._compare_view: CompareSplitView | None = None

        self._summary_label = QLabel()
        self._table = QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels(["#", "Files in group", "Wasted space"])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.itemSelectionChanged.connect(self._on_row_selected)

        self._details_panel = FileDetailsPanel()

        self._detail_container = QWidget()
        self._detail_layout = QVBoxLayout(self._detail_container)
        self._detail_layout.setContentsMargins(0, 0, 0, 0)
        self._detail_placeholder = QLabel("Select a group above to compare its files.")
        self._detail_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._detail_layout.addWidget(self._detail_placeholder)

        top_bottom_splitter = QSplitter(Qt.Orientation.Vertical)
        top_bottom_splitter.addWidget(self._table)

        review_and_details = QSplitter(Qt.Orientation.Horizontal)
        review_and_details.addWidget(self._detail_container)
        review_and_details.addWidget(self._details_panel)
        review_and_details.setStretchFactor(0, 3)
        review_and_details.setStretchFactor(1, 1)
        top_bottom_splitter.addWidget(review_and_details)
        top_bottom_splitter.setStretchFactor(0, 1)
        top_bottom_splitter.setStretchFactor(1, 3)

        continue_button = QPushButton(continue_label)
        continue_button.clicked.connect(self.continue_clicked.emit)
        button_row = QHBoxLayout()
        button_row.addWidget(self._summary_label)
        button_row.addStretch(1)
        button_row.addWidget(continue_button)

        layout = QVBoxLayout(self)
        layout.addLayout(button_row)
        layout.addWidget(top_bottom_splitter, stretch=1)

    def set_scan_result(self, scan_result: ScanResult) -> None:
        self._scan_result = scan_result
        self._refresh_table()

    def _refresh_table(self) -> None:
        assert self._scan_result is not None
        groups = sorted(self._scan_result.groups, key=lambda g: g.wasted_bytes, reverse=True)
        self._scan_result.groups = groups

        self._table.setRowCount(len(groups))
        for row, group in enumerate(groups):
            self._table.setItem(row, 0, QTableWidgetItem(str(row + 1)))
            self._table.setItem(row, 1, QTableWidgetItem(str(len(group.files))))
            self._table.setItem(row, 2, QTableWidgetItem(_format_size(group.wasted_bytes)))

        total_wasted = _format_size(self._scan_result.total_wasted_bytes)
        self._summary_label.setText(f"{len(groups)} group(s) -- {total_wasted} recoverable")

    def _on_row_selected(self) -> None:
        rows = {index.row() for index in self._table.selectedIndexes()}
        if not rows or self._scan_result is None:
            return
        group = self._scan_result.groups[next(iter(rows))]
        self._show_group(group)

    def _show_group(self, group: Group) -> None:
        if self._compare_view is not None:
            self._detail_layout.removeWidget(self._compare_view)
            self._compare_view.deleteLater()
        else:
            self._detail_layout.removeWidget(self._detail_placeholder)
            self._detail_placeholder.setParent(None)

        self._compare_view = CompareSplitView(group)
        self._compare_view.selection_changed.connect(self._details_panel.set_selected)
        self._compare_view.files_deleted.connect(lambda _entries: self._on_group_changed(group))
        self._detail_layout.addWidget(self._compare_view)

        self._details_panel.set_largest(group.largest_file)
        if group.other_files:
            self._details_panel.set_selected(group.other_files[0])

    def _on_group_changed(self, group: Group) -> None:
        if len(group.files) < 2 and self._scan_result is not None:
            self._scan_result.groups.remove(group)
        self._refresh_table()


def _format_size(size_bytes: int) -> str:
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"
