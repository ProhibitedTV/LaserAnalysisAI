"""Exercise display choices and keyboard help on actual Qt widgets."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from gui.walkthrough import HelpDialog

from gui.lab_dashboard import LabDashboardWindow
from laserlab.preferences import load_preferences, save_preferences
from laserlab.theme import APPEARANCE_LABELS, appearance_colors, dashboard_stylesheet
from test_theme import _contrast_ratio


class AccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "prefs.json"
        isolated = patch("laserlab.preferences.preferences_path", return_value=self.path)
        isolated.start()
        self.addCleanup(isolated.stop)

    def window(self):
        window = LabDashboardWindow()
        self.addCleanup(window.close)
        return window

    def test_themes_and_text_size_apply_and_remember_separate_choices(self):
        window = self.window()
        for value, label in APPEARANCE_LABELS.items():
            next(action for action in window.theme_actions.actions() if action.text() == label).trigger()
            self.assertEqual(window.appearance, value)
            self.assertIn(appearance_colors(value)["canvas"], window.styleSheet())
        next(a for a in window.theme_actions.actions() if a.text() == "High contrast").trigger()
        next(a for a in window.text_size_actions.actions() if a.text() == "150%").trigger()
        self.assertIn("font-size: 18px", window.styleSheet())
        self.assertEqual(window.text_scale, 150)
        reopened = self.window()
        self.assertEqual((reopened.appearance, reopened.text_scale), ("high_contrast", 150))

    def test_f1_reads_focused_control_description_instead_of_needing_hover(self):
        window = self.window()
        window.show()
        window.setup_steps.setCurrentIndex(1)
        window.kind_combo.setFocus()
        QTest.qWait(20)
        self.assertTrue(window.kind_combo.hasFocus())
        messages = []
        with patch.object(HelpDialog, "exec_", lambda dialog: messages.append(dialog.guide.toPlainText())):
            QTest.keyClick(window.kind_combo, Qt.Key_F1)
        self.assertEqual(messages, [window.kind_combo.accessibleDescription()])
        self.assertIn("folder of still images", messages[0])

    def test_theme_changes_do_not_restore_sealed_checklist_details(self):
        window = self.window()
        window.experiment_dir = self.path.parent
        window._last_quality_lines = [("PREVIOUS CAPTURE ROLE", True)]
        with patch("gui.lab_dashboard.app_api.create_experiment", return_value={"outputs": {"review_state": "blinded"}}):
            window._update_quality_checklist({})
        window._change_accessibility(appearance="light")
        self.assertIn("sealed", window.quality_checklist.toPlainText())
        self.assertNotIn("PREVIOUS", window.quality_checklist.toPlainText())

    def test_bad_saved_settings_default_to_dark_and_normal_text(self):
        p = save_preferences({"appearance": ["light"], "text_scale": True}, self.path)
        self.assertEqual((p["appearance"], p["text_scale"]), ("dark", 100))
        self.assertEqual(load_preferences(self.path), p)

    def test_core_text_and_evidence_contrast_in_each_theme(self):
        for setting in APPEARANCE_LABELS:
            colors = appearance_colors(setting)
            for fg in ("text", "text_soft", "muted", "cyan", "mint", "magenta", "pink", "violet", "amber"):
                for bg in ("canvas", "surface", "field"):
                    with self.subTest(appearance=setting, foreground=fg, background=bg):
                        self.assertGreaterEqual(_contrast_ratio(colors[fg], colors[bg]), 4.5)
        self.assertNotIn("font-size: 999", dashboard_stylesheet(text_scale=999))
