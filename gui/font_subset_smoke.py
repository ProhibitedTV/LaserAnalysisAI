"""Native desktop self-check using only a temporary synthetic blank image."""

from __future__ import annotations

import os
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from laserlab import app_api
from laserlab.artifacts import load_json
from laserlab.font_ocr import FONT_OCR_ENV

SMOKE_VARIANTS = ("oracle", "symbols-outline")


def smoke_desktop_font_subset() -> dict[str, object]:
    import cv2
    import numpy as np
    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QApplication, QCheckBox, QDialog, QDialogButtonBox

    from gui.lab_dashboard import LabDashboardWindow
    from laserlab.branding import BRAND_FONT_VARIANTS

    app = QApplication.instance()
    if app is None:
        raise RuntimeError("The font subset check requires an active Qt application")
    previous = os.environ.pop(FONT_OCR_ENV, None)
    window = None
    try:
        window = LabDashboardWindow(preferences={"brand_font_variant": "system", "recent_experiments": []})

        wanted_labels = {BRAND_FONT_VARIANTS[key][0] for key in SMOKE_VARIANTS}
        chosen = set()

        def choose() -> None:
            dialog = app.activeModalWidget()
            if not isinstance(dialog, QDialog):
                return
            for box in dialog.findChildren(QCheckBox):
                box.setChecked(box.text() in wanted_labels)
                if box.isChecked():
                    chosen.add(box.text())
            controls = dialog.findChild(QDialogButtonBox)
            accept = controls.button(QDialogButtonBox.Ok) if controls else None
            if accept is None or chosen != wanted_labels:
                dialog.reject()
            else:
                accept.click()

        QTimer.singleShot(0, choose)
        window.font_ocr_options.trigger()
        if chosen != wanted_labels or os.environ.get(FONT_OCR_ENV) != ",".join(SMOKE_VARIANTS):
            raise RuntimeError("The native font picker did not activate exactly the requested references")

        with TemporaryDirectory(prefix="laserlab-native-font-subset-") as temporary:
            root = Path(temporary)
            experiment, capture = root / "experiment", root / "capture"
            capture.mkdir()
            if not cv2.imwrite(str(capture / "blank.png"), np.zeros((96, 96), np.uint8)):
                raise RuntimeError("The synthetic blank fixture could not be written")
            app_api.create_experiment(experiment)
            app_api.add_capture(experiment, capture, "image-set", "laser", max_frames=1)
            app_api.run_analysis(experiment, control_generation="none")
            report = app_api.load_latest_report(experiment)
            result = load_json(Path(report["local_paths"]["results_json"]))

        provenance = result["font_ocr_provenance"]
        if (provenance != report["font_ocr_provenance"]
                or provenance["attempt_scope"] != "non_calibration_results"):
            raise RuntimeError("The native report and saved results disagree on font provenance")
        selected = provenance["selected_references"]
        if (tuple(ref["variant"] for ref in selected) != SMOKE_VARIANTS
                or not result["results"] or result["review_state"]["unblinded"] is not False):
            raise RuntimeError("The native analysis did not preserve the sealed font selection")
        expected = {f"codeofreality-template:{variant}" for variant in SMOKE_VARIANTS}
        counted = Counter()
        for record in result["results"]:
            attempts = [a for a in record["ocr_attempts"] if a["engine_id"].startswith("codeofreality-template:")]
            if {a["engine_id"] for a in attempts} != expected or any(
                not a["available"] or a["failure_reason"] is not None or a["text"] is not None
                or a["settings"]["language"] is not None or a["settings"]["script"] is not None
                for a in attempts
            ):
                raise RuntimeError("The native blank fixture did not produce valid selected-font abstentions")
            counted.update(a["engine_id"] for a in attempts)
        for ref in selected:
            if ref["attempt_count"] != ref["available_attempt_count"] or ref["attempt_count"] != counted[ref["engine_id"]]:
                raise RuntimeError("The native font provenance did not count the saved attempts")
        keys = ("variant", "engine_id", "engine_version", "expected_font_sha256")
        return {
            "selected_variants": list(SMOKE_VARIANTS),
            "selected_references": [{key: ref[key] for key in keys} for ref in selected],
            "sealed": True,
            "blank_abstained": True,
        }
    finally:
        if window is not None:
            window.close()
        if previous is None:
            os.environ.pop(FONT_OCR_ENV, None)
        else:
            os.environ[FONT_OCR_ENV] = previous
