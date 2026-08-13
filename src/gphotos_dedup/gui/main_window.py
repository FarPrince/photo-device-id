"""Top-level window: hosts the device-organize page directly, no wizard."""

from __future__ import annotations

from PySide6.QtWidgets import QMainWindow

from .pages.device_organize_page import DeviceOrganizePage
from .resources import app_icon


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Photo Device ID")
        self.setWindowIcon(app_icon())
        self.resize(1280, 860)

        self._device_organize_page = DeviceOrganizePage()
        self.setCentralWidget(self._device_organize_page)
