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
    from .system_check import SystemCheckDialog
    from .walkthrough import WalkthroughDialog

    class PracticeWindow(LabDashboardWindow):
        def _remember_experiment(self, experiment_dir: Path) -> None:
            # Never put this temporary project in a user's Recent menu.
            pass

        def _error(self, message: str) -> None:
            failures.append("A dashboard error occurred during first-run qualification")

    app = QApplication.instance() or QApplication(["LaserLab"])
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
        system_check = []

        def check_desktop_runtime() -> None:
            dialog = app.activeModalWidget()
            if isinstance(dialog, SystemCheckDialog):
                system_check.append("PyQt5: available 5." in dialog.details.toPlainText())
                dialog.close_button.click()
            elif dialog:
                dialog.reject()

        QTimer.singleShot(0, check_desktop_runtime)
        window.system_check_action.trigger()
        if system_check != [True]:
            raise RuntimeError("The desktop System Check could not identify its PyQt5 runtime")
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


def smoke_ocr_controls() -> None:
    """Run the packaged video encoder, real analysis and explicit reveal in a fresh folder."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QApplication

    from .confirmation import ConfirmationDialog
    from .lab_dashboard import LabDashboardWindow
    from .ocr_practice import ControlPairDialog

    class ControlWindow(LabDashboardWindow):
        def _remember_experiment(self, experiment_dir: Path) -> None:
            pass

        def _error(self, message: str) -> None:
            errors.append(message)

    app = QApplication.instance() or QApplication(["LaserLab"])
    errors = []

    def wait_for_analysis() -> None:
        deadline = monotonic() + 225
        while window.worker is not None:
            if monotonic() > deadline:
                raise RuntimeError("OCR practice analysis timed out")
            app.processEvents()
            sleep(0.01)
        app.processEvents()
        if errors:
            raise RuntimeError("OCR practice reported a dashboard error")

    def reveal() -> None:
        dialog = app.activeModalWidget()
        if isinstance(dialog, ConfirmationDialog):
            dialog.confirm.click()
        elif dialog:
            dialog.reject()

    verified = []

    def check_previews() -> None:
        dialog = app.activeModalWidget()
        if isinstance(dialog, ControlPairDialog):
            verified.append(len(dialog.previews) == 4 and all(
                label.pixmap() is not None and not label.pixmap().isNull()
                and label.height() >= label.pixmap().height() and label.width() >= label.pixmap().width()
                for label in dialog.previews
            ) and not dialog.grab().isNull())
        if dialog:
            dialog.reject()

    with TemporaryDirectory(prefix="laserlab-ocr-practice-") as temporary:
        previous = os.environ.get("LASERLAB_EXPERIMENTS_DIR")
        os.environ["LASERLAB_EXPERIMENTS_DIR"] = temporary
        try:
            window = ControlWindow(preferences={})
            window.show()
            app.processEvents()
            window.try_ocr_controls_button.click()
            wait_for_analysis()
            if not (
                window.experiment_dir and window.experiment_dir.parent == Path(temporary).resolve()
                and window.demo_banner.isVisible() and window.is_demo_experiment
                and window.complete_review_button.isEnabled() and not window._review_is_unblinded()
                and not window.compare_ocr_controls_button.isVisible()
            ):
                raise RuntimeError("OCR practice did not enter a sealed review")
            window.complete_review_button.click()
            if window.compare_ocr_controls_button.isVisible() or not window.unblind_button.isEnabled():
                raise RuntimeError("OCR practice must stay sealed until confirmed")
            QTimer.singleShot(0, reveal)
            window.unblind_button.click()
            wait_for_analysis()
            if not window._review_is_unblinded() or not window.compare_ocr_controls_button.isVisible():
                raise RuntimeError("Matched OCR controls missing after reveal")
            QTimer.singleShot(0, check_previews)
            window.compare_ocr_controls_button.click()
            if errors or verified != [True]:
                raise RuntimeError("OCR practice did not display both original and processed frames")
            window.close()
            app.processEvents()
        finally:
            if previous is None:
                del os.environ["LASERLAB_EXPERIMENTS_DIR"]
            else:
                os.environ["LASERLAB_EXPERIMENTS_DIR"] = previous
