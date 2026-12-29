"""Beginner hints are visible on hover and available to assistive tools."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

from gui.lab_dashboard import LabDashboardWindow


class DashboardControlHintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_first_run_and_review_controls_explain_their_effect(self):
        window = LabDashboardWindow(preferences={"schema_version": 1, "recent_experiments": [], "last_source_directory": None})
        self.addCleanup(window.close)
        for name, witness in (
            ("kind_combo", "folder of still images"),
            ("label_combo", "labels stay hidden"),
            ("frame_interval", "one out of every five"),
            ("max_frames", "choose all frames"),
            ("control_generation", "do not replace"),
            ("roi_enabled", "whole image"),
            ("pair_quality_button", "missing details"),
            ("review_min_score", "not a probability"),
            ("review_min_persistence", "separate recordings"),
            ("unblind_button", "after your first review"),
            ("font_summary_button", "not decoded text"),
            ("include_media", "leave off"),
            ("export_bundle_button", "does not upload"),
        ):
            with self.subTest(control=name):
                control = getattr(window, name)
                self.assertIn(witness, control.toolTip().lower())
                self.assertEqual(control.toolTip(), control.accessibleDescription())
