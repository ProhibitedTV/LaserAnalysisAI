"""Exercise the actual practice buttons in an isolated desktop session."""
from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep


def smoke_first_run() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QApplication

    from .confirmation import ConfirmationDialog
    from .lab_dashboard import LabDashboardWindow
    from .walkthrough import WalkthroughDialog

    class PracticeWindow(LabDashboardWindow):
        def _remember_experiment(self, experiment_dir: Path) -> None:
            # Never put this temporary project in a user's Recent menu.
            pass

        def _error(self, message: str) -> None:
            failures.append("A dashboard error occurred during first-run qualification")

    app = QApplication.instance() or QApplication([])
    failures = []
    with TemporaryDirectory(prefix="laserlab-first-run-") as temporary:
        window = PracticeWindow(preferences={})
        window.demo_experiment_path.setText(str(Path(temporary) / "practice"))
        window.demo_max_frames.setValue(1)
        window.resize(960, 700)
        window.show()
        app.processEvents()
        if window.setup_steps.isVisible() or not window.home_demo_button.isVisible():
            raise RuntimeError("Expected the compact practice start screen")
        guide_seen = []

        def close_guide() -> None:
            dialog = app.activeModalWidget()
            if isinstance(dialog, WalkthroughDialog):
                guide_seen.append(dialog.guide.isReadOnly() and bool(dialog.guide.toPlainText()))
                dialog.close_button.click()
            elif dialog:
                dialog.reject()

        QTimer.singleShot(0, close_guide)
        window.home_walkthrough_button.click()
        if guide_seen != [True]:
            raise RuntimeError("The first-run guide did not open correctly")
        window.home_demo_button.click()
        deadline = monotonic() + 100
        while window.worker is not None:
            if monotonic() > deadline:
                raise RuntimeError("Practice demo timed out")
            app.processEvents()
            sleep(0.01)
        app.processEvents()
        if failures or not (
            window.is_demo_experiment and window.demo_banner.isVisible()
            and window.tabs.currentIndex() == 2 and not window.tabs.isTabVisible(0)
            and window.candidate_table.rowCount() > 0 and window.complete_review_button.isEnabled()
            and not window.unblind_button.isEnabled() and not window.grab().isNull()
        ):
            raise RuntimeError("Practice did not reach a sealed review with candidates")
        window.complete_review_button.click()
        declined = []

        def cancel_reveal() -> None:
            dialog = app.activeModalWidget()
            if isinstance(dialog, ConfirmationDialog):
                declined.append(dialog.cancel.isDefault())
                dialog.cancel.click()
            elif dialog:
                dialog.reject()

        QTimer.singleShot(0, cancel_reveal)
        window.unblind_button.click()
        if (failures or declined != [True] or window.worker is not None
                or window.tabs.isTabVisible(0) or window._review_is_unblinded()):
            raise RuntimeError("Canceling the reveal did not preserve sealed practice")
        window.close()
        app.processEvents()
