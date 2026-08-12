"""Lets the user tweak a czkawka scan's options before it runs -- nothing
about duplicate/similarity detection ever runs unattended."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...dedup.options import (
    DuplicateOptions,
    DuplicateSearchMethod,
    HashType,
    ImageHashAlg,
    SimilarImagesOptions,
    SimilarVideosOptions,
)


class ScanOptionsPage(QWidget):
    """Base class wiring a title, a form (added by subclasses) and a Run button."""

    run_clicked = Signal(object)  # emits the built options dataclass

    def __init__(self, title: str, run_label: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._directories: list[Path] = []

        title_label = QLabel(title)
        title_label.setStyleSheet("font-weight: bold; font-size: 14pt;")

        self._form_widget = QWidget()
        self._form = QFormLayout(self._form_widget)

        run_button = QPushButton(run_label)
        run_button.clicked.connect(self._emit_run)
        button_row = QHBoxLayout()
        button_row.addStretch(1)
        button_row.addWidget(run_button)

        layout = QVBoxLayout(self)
        layout.addWidget(title_label)
        layout.addWidget(self._form_widget)
        layout.addStretch(1)
        layout.addLayout(button_row)

    def set_directories(self, directories: list[Path]) -> None:
        self._directories = directories

    @property
    def directories(self) -> list[Path]:
        return self._directories

    def _emit_run(self) -> None:
        self.run_clicked.emit(self._build_options())

    def _build_options(self):  # noqa: ANN202 - overridden per subclass
        raise NotImplementedError


class DuplicateOptionsPage(ScanOptionsPage):
    def __init__(self, parent: QWidget | None = None):
        super().__init__("Step 1: Find exact duplicate files", "Run duplicate scan", parent)

        self._search_method = QComboBox()
        for method in DuplicateSearchMethod:
            self._search_method.addItem(method.value, method)
        self._search_method.setCurrentText(DuplicateSearchMethod.HASH.value)

        self._hash_type = QComboBox()
        for hash_type in HashType:
            self._hash_type.addItem(hash_type.value, hash_type)

        self._min_size = QSpinBox()
        self._min_size.setRange(0, 1_000_000_000)
        self._min_size.setValue(8192)
        self._min_size.setSuffix(" bytes")

        self._form.addRow("Search method", self._search_method)
        self._form.addRow("Hash algorithm", self._hash_type)
        self._form.addRow("Minimum file size", self._min_size)

    def _build_options(self) -> DuplicateOptions:
        return DuplicateOptions(
            search_method=self._search_method.currentData(),
            hash_type=self._hash_type.currentData(),
            minimal_file_size_bytes=self._min_size.value(),
        )


class SimilarImagesOptionsPage(ScanOptionsPage):
    def __init__(self, parent: QWidget | None = None):
        super().__init__("Step 2: Find similar images", "Run similar-images scan", parent)

        self._max_difference = QSpinBox()
        self._max_difference.setRange(0, 40)
        self._max_difference.setValue(5)

        self._hash_alg = QComboBox()
        for alg in ImageHashAlg:
            self._hash_alg.addItem(alg.value, alg)
        self._hash_alg.setCurrentText(ImageHashAlg.GRADIENT.value)

        self._hash_size = QComboBox()
        for size in (8, 16, 32, 64):
            self._hash_size.addItem(str(size), size)
        self._hash_size.setCurrentText("16")

        self._ignore_same_size = QCheckBox("Ignore pairs that are already the same file size")
        self._ignore_same_resolution = QCheckBox("Ignore pairs that are already the same resolution")

        self._form.addRow("Max difference (0=strict, 40=loose)", self._max_difference)
        self._form.addRow("Hash algorithm", self._hash_alg)
        self._form.addRow("Hash size", self._hash_size)
        self._form.addRow(self._ignore_same_size)
        self._form.addRow(self._ignore_same_resolution)

    def _build_options(self) -> SimilarImagesOptions:
        return SimilarImagesOptions(
            max_difference=self._max_difference.value(),
            hash_algorithm=self._hash_alg.currentData(),
            hash_size=int(self._hash_size.currentData()),
            ignore_same_size=self._ignore_same_size.isChecked(),
            ignore_same_resolution=self._ignore_same_resolution.isChecked(),
        )


class SimilarVideosOptionsPage(ScanOptionsPage):
    def __init__(self, parent: QWidget | None = None):
        super().__init__("Step 3: Find similar videos", "Run similar-videos scan", parent)

        self._tolerance = QSpinBox()
        self._tolerance.setRange(0, 20)
        self._tolerance.setValue(10)

        self._crop_detect = QCheckBox("Detect and ignore black letterbox bars")
        self._crop_detect.setChecked(True)

        self._ignore_same_size = QCheckBox("Ignore pairs that are already the same file size")
        self._ignore_same_resolution = QCheckBox("Ignore pairs that are already the same resolution")

        note = QLabel("Requires ffmpeg/ffprobe to be installed and on PATH.")
        note.setStyleSheet("color: gray;")

        self._form.addRow("Tolerance (0=strict, 20=loose)", self._tolerance)
        self._form.addRow(self._crop_detect)
        self._form.addRow(self._ignore_same_size)
        self._form.addRow(self._ignore_same_resolution)
        self._form.addRow(note)

    def _build_options(self) -> SimilarVideosOptions:
        return SimilarVideosOptions(
            tolerance=self._tolerance.value(),
            crop_detect=self._crop_detect.isChecked(),
            ignore_same_size=self._ignore_same_size.isChecked(),
            ignore_same_resolution=self._ignore_same_resolution.isChecked(),
        )
