"""Keyboard navigation must not open a tab hidden by the blind review."""
import os
from pathlib import Path
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from gui.lab_dashboard import LabDashboardWindow


class KeyboardTabNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_window(self):
        window = LabDashboardWindow(preferences={})
        self.addCleanup(window.close)
        window.resize(960, 700)
        window.show()
        QTest.qWait(20)
        return window

    def test_keyboard_jumps_focus_into_run_review_and_back_to_setup(self):
        window = self.make_window()
        for key, index, control in (
            (Qt.Key_2, 1, window.run_button),
            (Qt.Key_3, 2, window.candidate_table),
            (Qt.Key_1, 0, window.experiment_path),
        ):
            QTest.keyClick(window, key, Qt.ControlModifier)
            self.assertEqual(window.tabs.currentIndex(), index)
            self.assertTrue(control.hasFocus())

    def test_shortcuts_respect_blind_review_and_language_preserves_completed_caption(self):
        window = self.make_window()
        report = {"review_state": {"unblinded": False}, "review_session": {"complete": True}}
        window._populate_report(report)
        QTest.keyClick(window, Qt.Key_1, Qt.ControlModifier)
        self.assertEqual(window.tabs.currentIndex(), 2)
        self.assertIn("not available", window.status.currentMessage())
        with patch("gui.lab_dashboard.set_interface_language", return_value={}):
            window._change_language("es")
        self.assertFalse(window.complete_review_button.isEnabled())
        self.assertEqual(window.complete_review_button.text(), "Revisión completa")
        self.assertFalse(window.tabs.isTabVisible(0))


    def test_completing_the_review_moves_focus_without_revealing_sources(self):
        window = self.make_window()
        window.experiment_dir = Path(".")
        sealed = {"review_state": {"unblinded": False}, "review_session": {"complete": True}}
        window._populate_report({"review_state": {"unblinded": False}})
        with patch("gui.lab_dashboard.app_api.complete_review") as complete, patch.object(
            window, "refresh_review", side_effect=lambda **_: window._populate_report(sealed)
        ):
            window.complete_review_button.setFocus()
            QTest.keyClick(window.complete_review_button, Qt.Key_Space)
        complete.assert_called_once()
        self.assertTrue(window.unblind_button.hasFocus())
        self.assertFalse(window.tabs.isTabVisible(0))
        self.assertIn("source roles sealed", window.review_state_label.text())
