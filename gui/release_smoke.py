"""Explicit online qualification of the desktop update action (never runs at startup)."""

from __future__ import annotations

import os
import sys

from PyQt5.QtCore import QEventLoop, QTimer
from PyQt5.QtWidgets import QApplication, QMessageBox

from laserlab import __version__
from .lab_dashboard import LabDashboardWindow


def smoke_release_check() -> None:
    """Exercise the actual menu, public HTTPS endpoint and resulting message."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication.instance() or QApplication([])
    window = LabDashboardWindow(preferences={})
    loop = QEventLoop()
    dialogs: list[str] = []
    results = []
    inspector = QTimer()
    inspector.setInterval(25)
    deadline = QTimer()
    deadline.setSingleShot(True)

    def dismiss_dialog() -> None:
        dialog = app.activeModalWidget()
        if isinstance(dialog, QMessageBox) and dialog.parent() is window:
            dialogs.append(dialog.text())
            dialog.reject()  # Never open a browser or download anything.

    def completed(release, manual: bool) -> None:
        results.append((release, manual))
        loop.quit()

    def timed_out() -> None:
        dismiss_dialog()
        loop.quit()

    inspector.timeout.connect(dismiss_dialog)
    deadline.timeout.connect(timed_out)
    window.release_check.completed.connect(completed)
    try:
        window.show()
        app.processEvents()
        if window.auto_updates_action.isChecked() or window.release_check.timer.isActive():
            raise RuntimeError("The packaged app did not start offline.")
        inspector.start()
        deadline.start(8000)
        window.check_updates_action.trigger()
        if not results:
            loop.exec_()
        if len(results) != 1 or results[0][0] is None or not results[0][1]:
            raise RuntimeError("Did not receive a stable release from GitHub through the manual update action.")
        release, _ = results[0]
        expected = (
            f"LaserLab {release.tag} is available. You’re running v{__version__}."
            if release.newer
            else f"No newer stable release is available for v{__version__}."
        )
        if dialogs != [expected] or window.update_available_action.isVisible() != release.newer:
            raise RuntimeError("The desktop did not show the expected stable release result.")
        if sys.stdout is not None:
            print(f"LaserLab update smoke OK: installed v{__version__}, latest {release.tag}, newer={release.newer}")
    finally:
        deadline.stop()
        inspector.stop()
        window.close()
