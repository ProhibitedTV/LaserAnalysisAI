"""Exercise the actual desktop Run path with a chosen OCR font subset."""
from __future__ import annotations

import os
import time
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
from PyQt5.QtWidgets import QApplication, QCheckBox, QDialog, QDialogButtonBox, QMessageBox

from gui.lab_dashboard import LabDashboardWindow
from laserlab import app_api
from laserlab.artifacts import load_json
from laserlab.branding import install_font_archive
from laserlab.font_ocr import FONT_OCR_ENV


def test_desktop_font_selection_reaches_the_sealed_analysis(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    root = Path(__file__).resolve().parents[1]
    state_dir = tmp_path / "state"
    monkeypatch.setattr("laserlab.branding.get_state_dir", lambda: state_dir)
    monkeypatch.delenv(FONT_OCR_ENV, raising=False)
    monkeypatch.delenv("LASERLAB_BRAND_FONT_PATH", raising=False)
    install_font_archive(
        root / "assets/codeofreality/CodeOfReality-authorized-fonts.tar.xz",
        destination_dir=state_dir / "fonts",
    )
    experiment = tmp_path / "experiment"
    app_api.create_experiment(experiment)
    for role, pixel in (("laser", 0), ("matched_control", 16)):
        capture = tmp_path / role
        capture.mkdir()
        assert cv2.imwrite(str(capture / "blank.png"), np.full((96, 96), pixel, np.uint8))
        app_api.add_capture(experiment, capture, "image-set", role, max_frames=1)

    window = LabDashboardWindow(preferences={"brand_font_variant": "system", "recent_experiments": []})
    window.experiment_dir = experiment
    window.profile_combo.setCurrentText("baseline")
    window.control_generation.setCurrentText("none")

    def accept_subset(dialog):
        for box in dialog.findChildren(QCheckBox):
            box.setChecked(box.text() in {"Oracle", "Symbols Outline"})
        buttons = dialog.findChild(QDialogButtonBox)
        buttons.button(QDialogButtonBox.Ok).click()
        return dialog.result()

    def confirm_exploratory(box):
        for button in box.buttons():
            if button.text() == "Proceed as exploratory":
                button.click()
                break
        return 0

    try:
        with (
            patch.object(QDialog, "exec_", new=accept_subset),
            patch.object(QMessageBox, "exec_", new=confirm_exploratory),
            patch.object(QMessageBox, "warning") as warning,
            patch.object(window, "_error") as error,
            patch("laserlab.detectors._TESSERACT_ADAPTER.availability", return_value=(False, "not installed")),
        ):
            window.font_ocr_options.trigger()
            warning.assert_not_called()
            assert os.environ[FONT_OCR_ENV] == "oracle,symbols-outline"
            window.run_analysis()
            assert window.worker is not None
            deadline = time.monotonic() + 10
            while window.worker is not None and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.002)
            assert window.worker is None, "Timed out waiting for desktop analysis"
            error.assert_not_called()
        assert window.latest_report is not None
        assert window.tabs.currentIndex() == 2
        saved = load_json(Path(window.latest_report["local_paths"]["results_json"]))
        assert saved["review_state"]["unblinded"] is False
        assert saved["results"]
        expected = {"codeofreality-template:oracle", "codeofreality-template:symbols-outline"}
        for record in saved["results"]:
            attempts = [x for x in record["ocr_attempts"] if x["engine_id"].startswith("codeofreality-template:")]
            assert {x["engine_id"] for x in attempts} == expected
            assert all(x["available"] and x["failure_reason"] is None and x["text"] is None for x in attempts)
            assert all(x["settings"]["language"] is None for x in attempts)
        assert {name for name, _, usable in saved["analysis_configuration"]["ocr_engines"] if usable} == expected
    finally:
        if window.worker is not None:
            window.worker.wait(10000)
            app.processEvents()
        window.close()
        app.processEvents()
