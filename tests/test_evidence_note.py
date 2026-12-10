"""Candidate note UI must copy no source metadata before explicit unblinding."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QTableWidgetItem

from gui.lab_dashboard import LabDashboardWindow
from laserlab.artifacts import write_json
from laserlab.evidence_note import candidate_evidence_note, frame_time_label


class EvidenceNoteTests(unittest.TestCase):
    def test_path_free_allowlist(self):
        box = {"x": 12, "y": 34, "width": 40, "height": 23, "file": "PRIVATE"}
        report = {"review_state": {"unblinded": True}, "laserlab_version": "0.9.9",
                  "profile": "baseline", "analysis_configuration": {"roi": box}}
        candidate = {"blind_id": "B000123", "timestamp_ms": 65042, "frame_index": 1951,
                     "source_path": "PRIVATE", "preprocessing_variant": "otsu",
                     "candidate_rois": [{"bbox": box, "crop_path": "PRIVATE"}],
                     "ocr_text": "PRIVATE", "review_annotation": {"note": "PRIVATE"}}
        note = candidate_evidence_note(report, candidate)
        for part in ("0.9.9", "B000123", "00:01:05.042", "1951", "baseline", "otsu",
                     "x=12, y=34, width=40, height=23", "not proof"):
            self.assertIn(part, note)
        self.assertNotIn("PRIVATE", note)
        with self.assertRaises(ValueError):
            candidate_evidence_note({"review_state": {"unblinded": "true"}}, candidate)
        self.assertEqual(frame_time_label({"timestamp_ms": 0}), "00:00:00.000")
        self.assertEqual(frame_time_label({"timestamp_ms": True}), "not recorded")
        self.assertEqual(frame_time_label({}), "not recorded")

    def test_missing_or_malformed_settings_are_not_replaced_with_defaults(self):
        report = {"review_state": {"unblinded": True}, "laserlab_version": "PRIVATE",
                  "profile": "PRIVATE", "analysis_configuration": {"roi": {"x": True}}}
        note = candidate_evidence_note(report, {"blind_id": "PRIVATE", "preprocessing_variant": "PRIVATE"})
        self.assertNotIn("PRIVATE", note)
        self.assertNotIn("version:", note)
        self.assertNotIn("profile:", note)
        self.assertIn("Frame index (zero-based): not recorded", note)


class EvidenceNoteGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_copy_checks_live_seal_and_current_run_then_uses_selected_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            exp = Path(tmp)
            (exp / "runs" / "run-001").mkdir(parents=True)
            (exp / "runs" / "run-002").mkdir(parents=True)
            manifest = {"experiment_id": "example", "outputs": {
                "latest_run": "runs/run-001", "review_state": "blinded",
            }}
            write_json(exp / "manifest.json", manifest)
            window = LabDashboardWindow(preferences={})
            self.addCleanup(window.close)
            window.experiment_dir = exp
            window.latest_report = {
                "experiment_id": "example", "run_id": "run-001", "review_state": {"unblinded": False},
                "top_candidates": [{"blind_id": "B000001", "timestamp_ms": 1250, "source_path": "DO NOT COPY"}],
            }
            table = window.candidate_table
            table.setRowCount(1)
            table.setItem(0, 0, QTableWidgetItem("B000001"))
            table.setItem(0, 2, QTableWidgetItem("0"))
            table.setCurrentCell(0, 2)
            self.app.clipboard().setText("unchanged")
            self.assertFalse(window.copy_evidence_button.isEnabled())
            self.assertNotIn("00:00:01.250", window.candidate_details.toPlainText())
            window.copy_selected_evidence()
            self.assertEqual(self.app.clipboard().text(), "unchanged")

            window.latest_report["review_state"]["unblinded"] = True
            window.show_selected_candidate()
            self.assertFalse(window.copy_evidence_button.isEnabled())
            window.copy_selected_evidence()
            self.assertEqual(self.app.clipboard().text(), "unchanged")

            manifest["outputs"].update(review_state="unblinded", latest_run="runs/run-002")
            write_json(exp / "manifest.json", manifest)
            window.copy_selected_evidence()
            self.assertEqual(self.app.clipboard().text(), "unchanged")

            manifest["outputs"]["latest_run"] = "runs/run-001"
            write_json(exp / "manifest.json", manifest)
            window.show_selected_candidate()
            self.assertTrue(window.copy_evidence_button.isEnabled())
            window.copy_evidence_button.click()
            self.assertIn("00:00:01.250", self.app.clipboard().text())
            self.assertNotIn("DO NOT COPY", self.app.clipboard().text())

            table.clearSelection()
            self.assertFalse(window.copy_evidence_button.isEnabled())
