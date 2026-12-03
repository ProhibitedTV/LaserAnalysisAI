"""Exercise the actual desktop Run path with a chosen OCR font subset."""
from __future__ import annotations

import os
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
from PyQt5.QtWidgets import QApplication, QCheckBox, QDialog, QDialogButtonBox, QLabel, QMessageBox, QTextEdit

from gui.lab_dashboard import LabDashboardWindow
from gui.font_subset_smoke import smoke_desktop_font_subset
from laserlab import app_api
from laserlab import pipeline
from laserlab.artifacts import load_json, write_json
from laserlab.branding import BRAND_FONT_VARIANTS, KNOWN_FONT_SHA256, install_font_archive
from laserlab.font_ocr import FONT_OCR_ENV, TEMPLATE_VERSION, reference_font_identity


class FontSelectionIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.tmp_path = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.dict(os.environ))
        for key in ("LASERLAB_BRAND_FONT_PATH", "LASERLAB_RESOURCE_ROOT"):
            os.environ.pop(key, None)
        stack.enter_context(patch("laserlab.branding.get_state_dir", return_value=self.tmp_path / "state"))
        stack.enter_context(patch("laserlab.branding.resource_path",
                                  side_effect=lambda *parts: self.tmp_path.joinpath(*parts)))
        stack.enter_context(patch("laserlab.detectors._TESSERACT_ADAPTER.availability",
                                  return_value=(False, "not installed")))

    def _install_reviewed_fonts(self):
        root = Path(__file__).resolve().parents[1]
        install_font_archive(root / "assets/codeofreality/CodeOfReality-authorized-fonts.tar.xz",
                             destination_dir=self.tmp_path / "state" / "fonts")

    def test_native_smoke_uses_the_real_picker_and_restores_prior_preference(self):
        os.environ[FONT_OCR_ENV] = "classic"
        self._install_reviewed_fonts()
        self.assertEqual(smoke_desktop_font_subset(), {
            "selected_variants": ["oracle", "symbols-outline"],
            "selected_references": [reference_font_identity(key) for key in ("oracle", "symbols-outline")],
            "sealed": True,
            "blank_abstained": True,
        })
        self.assertEqual(os.environ[FONT_OCR_ENV], "classic")
        self.app.processEvents()

    def test_native_smoke_detects_saved_provenance_mismatch(self):
        os.environ[FONT_OCR_ENV] = "classic"
        self._install_reviewed_fonts()
        run_analysis = app_api.run_analysis

        def corrupt_saved_provenance(experiment, **kwargs):
            result = run_analysis(experiment, **kwargs)
            report = app_api.load_latest_report(experiment)
            path = Path(report["local_paths"]["results_json"])
            saved = load_json(path)
            saved["font_ocr_provenance"]["selected_references"][0]["attempt_count"] = 0
            write_json(path, saved)
            return result  # The in-memory result remains correct.

        with patch.object(app_api, "run_analysis", new=corrupt_saved_provenance):
            with self.assertRaisesRegex(RuntimeError, "saved results disagree"):
                smoke_desktop_font_subset()
        self.assertEqual(os.environ[FONT_OCR_ENV], "classic")
        self.app.processEvents()


    def test_picker_identifies_missing_and_mismatched_fonts_before_choosing(self):
        os.environ[FONT_OCR_ENV] = "classic"
        self._install_reviewed_fonts()
        font_dir = self.tmp_path / "state" / "fonts"
        (font_dir / BRAND_FONT_VARIANTS["symbols-outline"][1]).unlink()
        (font_dir / BRAND_FONT_VARIANTS["classic"][1]).write_bytes(b"x" * 1300)
        window = LabDashboardWindow(preferences={"brand_font_variant": "system", "recent_experiments": []})
        self.addCleanup(window.close)

        def inspect_and_choose(dialog):
            statuses = {variant: dialog.findChild(QLabel, "fontReadiness-" + variant).text()
                        for variant in ("oracle", "classic", "symbols-outline")}
            self.assertEqual(statuses, {
                "oracle": "Verified", "classic": "Fingerprint mismatch", "symbols-outline": "Not installed",
            })
            boxes = {box.text(): box for box in dialog.findChildren(QCheckBox)}
            self.assertTrue(boxes["Classic OTF"].isChecked())
            self.assertTrue(boxes["Classic OTF"].isEnabled())
            self.assertIn("Fingerprint mismatch", boxes["Classic OTF"].accessibleDescription())
            boxes["Oracle"].setChecked(True)
            return QDialog.Accepted

        with (
            patch.object(QDialog, "exec_", new=inspect_and_choose),
            patch.object(QMessageBox, "warning") as warning,
        ):
            window.font_ocr_options.trigger()
        self.assertEqual(os.environ[FONT_OCR_ENV], "classic,oracle")
        self.assertIn("1/2", warning.call_args.args[2])
        self.assertIn("not silently fall back", warning.call_args.args[2])

    def test_desktop_font_selection_reaches_the_sealed_analysis(self):
        app = self.app
        os.environ[FONT_OCR_ENV] = ""
        self._install_reviewed_fonts()
        experiment = self.tmp_path / "experiment"
        app_api.create_experiment(experiment)
        for role, pixel in (("laser", 0), ("matched_control", 16)):
            capture = self.tmp_path / role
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
            selected = saved["font_ocr_provenance"]["selected_references"]
            assert [ref["variant"] for ref in selected] == ["oracle", "symbols-outline"]
            assert window.latest_report["font_ocr_provenance"] == saved["font_ocr_provenance"]
            assert window.latest_report["font_control_summary"] == {"status": "sealed"}
            self.assertTrue(window.font_summary_button.isHidden())
            self.assertFalse(window.font_summary_button.isEnabled())
            html_path = Path(window.latest_report["local_paths"]["report_html"])
            assert "Experimental font comparisons by source class" not in html_path.read_text(encoding="utf-8")
            os.environ[FONT_OCR_ENV] = "classic"
            window.candidate_table.selectRow(0)
            window.show_selected_candidate()
            details = window.candidate_details.toPlainText()
            assert "Selected for this run: oracle, symbols-outline" in details
            assert "abstained (no unambiguous glyph match)" in details
            assert "classic" not in details
            assert "Source role, path, frame attribution, and q-value are sealed." in details
            for ref in selected:
                assert ref["engine_version"] == TEMPLATE_VERSION
                assert ref["expected_font_sha256"] == KNOWN_FONT_SHA256[BRAND_FONT_VARIANTS[ref["variant"]][1]]
                observed = sum(a["engine_id"] == ref["engine_id"]
                               for record in saved["results"] for a in record["ocr_attempts"])
                assert ref["attempt_count"] == ref["available_attempt_count"] == observed > 0
            unblinded = app_api.unblind_latest_run(experiment)
            summary = unblinded["font_control_summary"]
            assert summary["status"] == "descriptive"
            assert len(summary["rows"]) == 6
            for row in summary["rows"]:
                assert row["possible_match"] == row["unavailable"] == row["failed"] == 0
                if row["source_class"] == "generated_null":
                    assert row["observations"] == 0
                else:
                    assert row["abstained"] >= row["observations"] > 0
            html = html_path.read_text(encoding="utf-8")
            assert "Experimental font comparisons by source class" in html
            assert "Matched control (declared)" in html

            window._unblind_finished(unblinded)
            self.assertFalse(window.font_summary_button.isHidden())
            self.assertTrue(window.font_summary_button.isEnabled())

            displayed = []

            def inspect_summary(dialog):
                widget = dialog.findChild(QTextEdit, "fontComparisonSummary")
                self.assertTrue(widget.isReadOnly())
                displayed.append(widget.toPlainText())
                return 0

            with patch.object(QDialog, "exec_", new=inspect_summary):
                window.font_summary_button.click()
            self.assertEqual(len(displayed), 1)
            for text in ("oracle", "symbols-outline", "Empirical laser (declared)",
                         "Matched control (declared)", "Generated null probe", "not independent trials"):
                self.assertIn(text, displayed[0])
            self.assertNotIn(str(experiment), displayed[0])

            # A stale table must not appear in a sealed or ambiguous report.
            for state in (False, None, "true"):
                window.latest_report = {**unblinded, "review_state": {"unblinded": state}}
                window._populate_report(window.latest_report)
                self.assertTrue(window.font_summary_button.isHidden())
                self.assertFalse(window.font_summary_button.isEnabled())
                with patch.object(QDialog, "exec_") as open_dialog:
                    window.show_font_comparison_summary()
                    open_dialog.assert_not_called()
        finally:
            if window.worker is not None:
                window.worker.wait(10000)
                app.processEvents()
            window.close()
            app.processEvents()


    def test_run_freezes_selection_even_when_reference_is_unavailable(self):
        os.environ[FONT_OCR_ENV] = "oracle"
        experiment = self.tmp_path / "experiment"
        app_api.create_experiment(experiment)
        capture = self.tmp_path / "laser"
        capture.mkdir()
        assert cv2.imwrite(str(capture / "blank.png"), np.zeros((96, 96), np.uint8))
        app_api.add_capture(experiment, capture, "image-set", "laser", max_frames=1)

        assess = pipeline.assess_experiment

        def change_selection_during_setup(*args):
            os.environ[FONT_OCR_ENV] = "classic"
            return assess(*args)

        with patch.object(pipeline, "assess_experiment", new=change_selection_during_setup):
            saved = app_api.run_analysis(experiment, control_generation="none")

        ref, = saved["font_ocr_provenance"]["selected_references"]
        assert ref["variant"] == "oracle"
        attempts = [a for record in saved["results"] for a in record["ocr_attempts"]
                    if a["engine_id"].startswith("codeofreality-template:")]
        assert ref["attempt_count"] == len(attempts) > 0
        assert ref["available_attempt_count"] == 0
        for attempt in attempts:
            assert attempt["engine_id"] == ref["engine_id"]
            assert "not installed" in attempt["failure_reason"]


    def test_selected_font_is_recorded_without_non_calibration_attempts(self):
        os.environ[FONT_OCR_ENV] = "symbols-outline,oracle"
        app_api.create_experiment(self.tmp_path)
        saved = app_api.run_analysis(self.tmp_path, control_generation="none")
        assert saved["results"] == []
        assert saved["font_ocr_provenance"]["attempt_scope"] == "non_calibration_results"
        selected = saved["font_ocr_provenance"]["selected_references"]
        assert [ref["variant"] for ref in selected] == ["symbols-outline", "oracle"]
        assert all(ref["attempt_count"] == ref["available_attempt_count"] == 0 for ref in selected)
