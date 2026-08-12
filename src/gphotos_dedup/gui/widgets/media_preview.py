"""Shows a single image or video file, picking the right viewer for its type."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QStackedWidget, QVBoxLayout, QWidget

_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".heic"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}


class MediaPreviewWidget(QWidget):
    def __init__(self, title: str = "", parent: QWidget | None = None):
        super().__init__(parent)

        self._title_label = QLabel(title)
        self._title_label.setStyleSheet("font-weight: bold;")

        self._stack = QStackedWidget()
        self._image_label = QLabel("No file selected")
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setMinimumSize(1, 1)
        self._stack.addWidget(self._image_label)

        self._video_widget = QVideoWidget()
        self._player = QMediaPlayer(self)
        self._player.setVideoOutput(self._video_widget)
        video_container = QWidget()
        video_layout = QVBoxLayout(video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_layout.addWidget(self._video_widget)
        video_layout.addLayout(self._build_video_controls())
        self._stack.addWidget(video_container)

        layout = QVBoxLayout(self)
        layout.addWidget(self._title_label)
        layout.addWidget(self._stack, stretch=1)

        self._current_path: Path | None = None
        self._current_pixmap: QPixmap | None = None

    def _build_video_controls(self) -> QHBoxLayout:
        controls = QHBoxLayout()
        play_button = QPushButton("Play/Pause")
        play_button.clicked.connect(self._toggle_playback)
        self._position_slider = QSlider(Qt.Orientation.Horizontal)
        self._position_slider.sliderMoved.connect(self._player.setPosition)
        self._player.positionChanged.connect(self._position_slider.setValue)
        self._player.durationChanged.connect(self._position_slider.setMaximum)
        controls.addWidget(play_button)
        controls.addWidget(self._position_slider, stretch=1)
        return controls

    def _toggle_playback(self) -> None:
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            self._player.play()

    def set_file(self, path: Path) -> None:
        self._current_path = path
        self._player.stop()
        suffix = path.suffix.lower()

        if suffix in _VIDEO_EXTENSIONS:
            self._player.setSource(str(path))
            self._stack.setCurrentIndex(1)
        else:
            self._current_pixmap = QPixmap(str(path)) if path.exists() else None
            self._stack.setCurrentIndex(0)
            self._render_pixmap()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._render_pixmap()

    def _render_pixmap(self) -> None:
        if not self._current_pixmap or self._current_pixmap.isNull():
            self._image_label.setText("Preview unavailable")
            self._image_label.setPixmap(QPixmap())
            return
        scaled = self._current_pixmap.scaled(
            self._image_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._image_label.setPixmap(scaled)
