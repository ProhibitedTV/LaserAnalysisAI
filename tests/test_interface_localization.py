"""Preview locales localize display without altering acquisition inputs."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QRect, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QScrollArea

from gui.lab_dashboard import LabDashboardWindow
from laserlab.localization import control_hint, label, resolved_language


class InterfaceLocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        a = patch("laserlab.preferences.preferences_path", return_value=self.root / "preferences.json")
        b = patch("gui.lab_dashboard.default_experiments_dir", return_value=self.root)
        for item in (a, b):
            item.start()
            self.addCleanup(item.stop)

    def window(self):
        widget = LabDashboardWindow()
        self.addCleanup(widget.close)
        return widget

    def test_languages_relabel_controls_without_changing_import_arguments(self):
        window = self.window()
        window.kind_combo.setCurrentIndex(window.kind_combo.findData("image-set"))
        window.label_combo.setCurrentIndex(window.label_combo.findData("matched_control"))
        window.source_path.setText(str(self.root / "recording"))
        for code, kind_text, direction in (
            ("es", "carpeta de imágenes", Qt.LeftToRight),
            ("ar", "مجلد صور", Qt.RightToLeft),
            ("en", "image-set", Qt.LeftToRight),
        ):
            with self.subTest(language=code):
                next(action for action in window.language_actions.actions() if action.data() == code).trigger()
                self.assertEqual(window.layoutDirection(), direction)
                self.assertEqual(window.source_path.layoutDirection(), Qt.LeftToRight)
                self.assertEqual(window.kind_combo.currentText(), kind_text)
                self.assertEqual(window.kind_combo.currentData(), "image-set")
                self.assertEqual(window.label_combo.currentData(), "matched_control")
                self.assertEqual(window.kind_combo.toolTip(), window.kind_combo.accessibleDescription())
                self.assertEqual(window.tabs.tabText(2), label(code, "Review"))
                with patch.object(window, "_require_experiment", return_value=self.root), patch.object(
                    window, "_run_worker", side_effect=lambda _title, task, _done: task()
                ), patch("gui.lab_dashboard.app_api.add_capture") as ingest:
                    window.add_capture()
                self.assertEqual(ingest.call_args.kwargs["kind"], "image-set")
                self.assertEqual(ingest.call_args.kwargs["label"], "matched_control")
                self.assertEqual(ingest.call_args.kwargs["source"], self.root / "recording")

    def test_regional_selection_and_missing_translations_fall_back(self):
        self.assertEqual(resolved_language("system", "es_MX"), "es")
        self.assertEqual(resolved_language("system", "ar-EG"), "ar")
        self.assertEqual(resolved_language("system", "is_IS"), "en")
        self.assertEqual(label("es", "Not localized yet"), "Not localized yet")
        self.assertEqual(control_hint("ar", "nonexistent", "English hint"), "English hint")
        window = self.window()
        next(action for action in window.language_actions.actions() if action.data() == "es").trigger()
        self.assertIn("carpeta", window.kind_combo.accessibleDescription().lower())
        self.assertEqual(self.window().language, "es")


    def test_reveal_warning_is_localized_and_default_key_never_reveals(self):
        for locale, expected_cancel, direction in (
            ("es", "Cancelar", Qt.LeftToRight), ("ar", "إلغاء", Qt.RightToLeft),
        ):
            with self.subTest(locale=locale):
                window = LabDashboardWindow(preferences={"interface_language": locale, "text_scale": 150})
                self.addCleanup(window.close)
                seen = []

                def inspect_and_cancel():
                    dialog = self.app.activeModalWidget()
                    seen.append((dialog.windowTitle(), dialog.text(), dialog.defaultButton().text(), dialog.layoutDirection()))
                    QTest.keyClick(dialog, Qt.Key_Return)

                with patch.object(window, "_require_experiment", return_value=self.root), patch.object(window, "_run_worker") as worker:
                    QTimer.singleShot(0, inspect_and_cancel)
                    window.unblind_review()
                    worker.assert_not_called()
                title, warning, cancel, actual_direction = seen[0]
                self.assertNotEqual(title, "Reveal sources?")
                self.assertNotIn("You cannot hide", warning)
                self.assertEqual(cancel, expected_cancel)
                self.assertEqual(actual_direction, direction)

    def test_saved_large_text_first_window_fits_small_desktop(self):
        screen = Mock()
        screen.availableGeometry.return_value = QRect(0, 0, 1024, 768)
        with patch.object(LabDashboardWindow, "screen", return_value=screen):
            window = LabDashboardWindow(preferences={"text_scale": 150, "interface_language": "ar"})
        self.addCleanup(window.close)
        window.show()
        self.app.processEvents()
        self.assertLessEqual(window.width(), 1000)
        self.assertLessEqual(window.height(), 720)
        self.assertTrue(window.menuBar().isVisible())

    def test_larger_text_can_scroll_on_a_small_window_in_both_directions(self):
        for language in ("en", "es", "ar"):
            with self.subTest(language=language):
                window = self.window()
                window._change_accessibility(appearance="high_contrast", text_scale=150)
                window._change_language(language)
                window.resize(960, 700)
                window.show()
                window.setup_steps.setCurrentIndex(1)
                self.app.processEvents()
                self.assertLessEqual(window.width(), 960)
                self.assertLessEqual(window.height(), 700)
                control = window.add_capture_button
                capture_scroll = control.parentWidget()
                while capture_scroll is not None and not isinstance(capture_scroll, QScrollArea):
                    capture_scroll = capture_scroll.parentWidget()
                self.assertIsNotNone(capture_scroll)
                capture_scroll.ensureWidgetVisible(control)
                window.dashboard_scroll.ensureWidgetVisible(control)
                point = control.mapTo(window.dashboard_scroll.viewport(), control.rect().center())
                self.assertTrue(window.dashboard_scroll.viewport().rect().contains(point))
                window.close()
