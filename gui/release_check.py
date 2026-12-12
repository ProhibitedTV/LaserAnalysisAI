"""Check public release metadata without blocking or retaining the GUI."""

from __future__ import annotations

import queue
import threading
import time
from http.client import HTTPException

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from laserlab import __version__
from laserlab.release_updates import StableRelease, fetch_latest_release


class ReleaseCheck(QObject):
    completed = pyqtSignal(object, bool)  # StableRelease or None, requested by user

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self._poll)
        self.manual = False
        self._worker: threading.Thread | None = None
        self._result: queue.SimpleQueue[StableRelease | None] | None = None
        self._deadline = 0.0

    def start(self, *, manual: bool) -> None:
        if self._result is not None:
            self.manual = self.manual or manual
            return
        if self._worker is not None and self._worker.is_alive():
            self.completed.emit(None, manual)
            return

        result: queue.SimpleQueue[StableRelease | None] = queue.SimpleQueue()

        def run() -> None:
            # This worker never captures Qt objects or touches the experiment.
            try:
                result.put(fetch_latest_release(__version__))
            except (HTTPException, OSError, ValueError, RecursionError):
                result.put(None)

        self.manual = manual
        self._result = result
        self._deadline = time.monotonic() + 5.5
        self._worker = threading.Thread(target=run, name="LaserLab release check", daemon=True)
        self._worker.start()
        self.timer.start()

    def cancel(self) -> None:
        self.timer.stop()
        self._result = None

    def _poll(self) -> None:
        if self._result is None:
            return
        try:
            result = self._result.get_nowait()
        except queue.Empty:
            if time.monotonic() < self._deadline:
                return
            result = None
        manual = self.manual
        self.cancel()
        self.completed.emit(result, manual)
