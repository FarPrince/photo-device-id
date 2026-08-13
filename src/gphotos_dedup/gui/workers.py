"""Runs a blocking callable off the Qt UI thread and reports back via signals."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QThread, Signal


class FunctionWorker(QThread):
    progress = Signal(str)
    item_progress = Signal(int, int)  # (completed, total) -- for a determinate progress bar
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any):
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        try:
            result = self._fn(*self._args, **self._kwargs)
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI, not swallowed
            self.failed.emit(str(exc))
            return
        self.finished_ok.emit(result)

    def report_progress(self, message: str) -> None:
        self.progress.emit(message)

    def report_item_progress(self, completed: int, total: int) -> None:
        self.item_progress.emit(completed, total)
