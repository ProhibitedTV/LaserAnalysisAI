"""Preview locales localize display without altering acquisition inputs."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QRect, Qt
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox, QScrollArea

from gui.lab_dashboard import LabDashboardWindow
from gui.confirmation import ConfirmationDialog
from gui.walkthrough import HelpDialog, WalkthroughDialog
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

    def test_help_walkthrough_opens_read_only_keyboard_guide_for_the_selected_language(self):
        window = self.window()
        for code, title, close in (
            ("pt", "Guia para começar", "Fechar"),
            ("de", "Erste Schritte", "Schließen"),
            ("fr", "Guide de démarrage", "Fermer"),
            ("es", "Guía para empezar", "Cerrar"),
            ("ar", "دليل البدء", "إغلاق"),
            ("en", "First-time walkthrough", "Close"),
        ):
            with self.subTest(code=code):
                window._change_language(code)
                opened = []
                with patch.object(WalkthroughDialog, "exec_", new=lambda dialog: opened.append(dialog)):
                    window.show_quick_start()
                self.assertEqual(len(opened), 1)
                dialog = opened[0]
                self.addCleanup(dialog.close)
                self.assertTrue(dialog.guide.isReadOnly())
                self.assertTrue(dialog.guide.tabChangesFocus())
                self.assertEqual(dialog.guide.accessibleName(), title)
                self.assertEqual(dialog.close_button.text(), close)
                self.assertIn("Veilbreak", dialog.guide.toPlainText())
                self.assertIn("\n\n5.", dialog.guide.toPlainText())
                expected = Qt.RightToLeft if code == "ar" else Qt.LeftToRight
                self.assertEqual(dialog.layoutDirection(), expected)

    def test_control_help_dialog_uses_selected_direction_and_close_label(self):
        window = self.window()
        for code, direction, close in (
            ("ar", Qt.RightToLeft, "إغلاق"),
            ("de", Qt.LeftToRight, "Schließen"),
            ("en", Qt.LeftToRight, "Close"),
        ):
            with self.subTest(language=code):
                window._change_language(code)
                window.setup_steps.setCurrentIndex(1)
                shown = []
                with patch.object(QApplication, "focusWidget", return_value=window.kind_combo), patch.object(
                    HelpDialog, "exec_", new=lambda dialog: shown.append(dialog)
                ):
                    window._show_control_help()
                self.assertEqual(len(shown), 1)
                dialog = shown[0]
                self.assertEqual(dialog.layoutDirection(), direction)
                self.assertEqual(dialog.close_button.text(), close)
                self.assertEqual(dialog.guide.toPlainText(), window.kind_combo.accessibleDescription())

    def test_missing_capture_guidance_is_localized_without_rewriting_unknown_errors(self):
        window = self.window()
        for code, expected in (
            ("pt", "Escolha um vídeo ou uma pasta"),
            ("de", "Wählen Sie ein Video"),
            ("fr", "Choisissez une vidéo"),
            ("es", "Elige un video"),
            ("ar", "اختر فيديو أو مجلد صور"),
            ("en", "Choose a source path"),
        ):
            with self.subTest(code=code):
                window._change_language(code)
                with patch.object(QMessageBox, "warning") as warning:
                    window.add_capture()
                    message = warning.call_args.args[2]
                    self.assertTrue(message.startswith(expected), message)
                    self.assertTrue(window.status.currentMessage().startswith(expected))
                    window._error("Unrecognized diagnostic")
                    self.assertTrue(warning.call_args.args[2].startswith("Unrecognized diagnostic\n\n"))

    def test_capture_picker_localizes_both_modes_without_changing_filter_patterns(self):
        window = self.window()
        window.source_path.setText("pending capture")
        for code, folder, video, filters in (
            ("pt", "Escolher pasta de imagens", "Escolher vídeo", ("Vídeos", "Todos os arquivos")),
            ("de", "Bilderordner auswählen", "Video auswählen", ("Videos", "Alle Dateien")),
            ("fr", "Choisir un dossier d’images", "Choisir une vidéo", ("Vidéos", "Tous les fichiers")),
            ("es", "Elegir carpeta de imágenes", "Elegir video", ("Videos", "Todos los archivos")),
            ("ar", "اختيار مجلد الصور", "اختيار فيديو", ("ملفات الفيديو", "جميع الملفات")),
        ):
            with self.subTest(code=code):
                window._change_language(code)
                window.kind_combo.setCurrentIndex(window.kind_combo.findData("image-set"))
                with patch.object(QFileDialog, "getExistingDirectory", return_value="") as picker:
                    window.browse_source()
                self.assertEqual(picker.call_args.args[1], folder)
                window.kind_combo.setCurrentIndex(window.kind_combo.findData("video"))
                with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as picker:
                    window.browse_source()
                self.assertEqual(picker.call_args.args[1], video)
                expected = f"{filters[0]} (*.mp4 *.avi *.mov *.mkv *.webm *.ogv);;{filters[1]} (*.*)"
                self.assertEqual(picker.call_args.args[3], expected)
                self.assertEqual(window.source_path.text(), "pending capture")

    def test_languages_relabel_controls_without_changing_import_arguments(self):
        window = self.window()
        window.kind_combo.setCurrentIndex(window.kind_combo.findData("image-set"))
        window.label_combo.setCurrentIndex(window.label_combo.findData("matched_control"))
        window.source_path.setText(str(self.root / "recording"))
        for code, kind_text, direction in (
            ("es", "carpeta de imágenes", Qt.LeftToRight),
            ("fr", "dossier d’images", Qt.LeftToRight),
            ("pt", "pasta de imagens", Qt.LeftToRight),
            ("de", "Bilderordner", Qt.LeftToRight),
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
        self.assertEqual(resolved_language("system", "fr_CA"), "fr")
        self.assertEqual(resolved_language("system", "pt_BR"), "pt")
        self.assertEqual(resolved_language("system", "de_AT"), "de")
        self.assertEqual(resolved_language("system", "is_IS"), "en")
        self.assertEqual(label("es", "Not localized yet"), "Not localized yet")
        self.assertEqual(control_hint("ar", "nonexistent", "English hint"), "English hint")
        window = self.window()
        next(action for action in window.language_actions.actions() if action.data() == "es").trigger()
        self.assertIn("carpeta", window.kind_combo.accessibleDescription().lower())
        self.assertEqual(self.window().language, "es")


    def test_reveal_warning_is_localized_and_defaults_to_cancel(self):
        for locale, expected_cancel, direction in (
            ("es", "Cancelar", Qt.LeftToRight), ("ar", "إلغاء", Qt.RightToLeft),
        ):
            with self.subTest(locale=locale):
                window = LabDashboardWindow(preferences={"interface_language": locale, "text_scale": 150})
                self.addCleanup(window.close)
                response = ConfirmationDialog.Rejected

                def inspect_dialog(dialog):
                    self.assertNotEqual(dialog.windowTitle(), "Reveal sources?")
                    self.assertNotIn("You cannot hide", dialog.details.toPlainText())
                    self.assertTrue(dialog.cancel.isDefault())
                    self.assertFalse(dialog.confirm.autoDefault())
                    self.assertEqual(dialog.cancel.text(), expected_cancel)
                    self.assertEqual(dialog.layoutDirection(), direction)
                    return response

                # Inspect the actual dialog without spinning a nested event loop
                # or assuming an offscreen Windows widget has acquired focus.
                with patch.object(window, "_require_experiment", return_value=self.root), patch.object(
                    window, "_run_worker"
                ) as worker, patch.object(ConfirmationDialog, "exec_", inspect_dialog):
                    window.unblind_review()
                    worker.assert_not_called()
                    response = ConfirmationDialog.Accepted
                    window.unblind_review()
                    worker.assert_called_once()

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

    def test_first_run_actions_fit_as_a_group_on_modest_displays(self):
        for code in ("en", "es", "ar"):
            with self.subTest(language=code):
                window = LabDashboardWindow(preferences={"text_scale": 150, "interface_language": code})
                self.addCleanup(window.close)
                window.resize(960, 700)
                window.show()
                self.app.processEvents()
                buttons = (window.try_ocr_controls_button, window.home_analyze_button,
                           window.home_open_button, window.home_veilbreak_button, window.home_walkthrough_button)
                container = buttons[0].parentWidget()
                # The five first-run actions no longer demand a wide row, even
                # if another settings page needs horizontal scrolling.
                self.assertLessEqual(container.minimumSizeHint().width(), 930)
                self.assertGreater(buttons[-1].mapTo(container, buttons[-1].rect().topLeft()).y(),
                                   buttons[0].mapTo(container, buttons[0].rect().topLeft()).y())
                self.assertTrue(buttons[3].accessibleDescription())
                window.close()

    def test_first_run_reflows_when_platform_button_metrics_are_wide(self):
        window = LabDashboardWindow(preferences={"text_scale": 150, "interface_language": "es"})
        self.addCleanup(window.close)
        window.resize(1500, 760)
        window.show()
        for button in window._start_action_buttons:
            button.setMinimumWidth(480)
        window.resize(960, 700)
        self.app.processEvents()
        self.assertEqual(window._start_action_columns, 1)
        grid = window._start_action_grid
        self.assertEqual([grid.getItemPosition(grid.indexOf(button))[:2] for button in window._start_action_buttons],
                         [(row, 0) for row in range(6)])
        self.assertLessEqual(grid.minimumSize().width(), 900)
        window.resize(1200, 720)
        self.app.processEvents()
        self.assertEqual(window._start_action_columns, 2)
        self.assertEqual([grid.getItemPosition(grid.indexOf(button))[:2] for button in window._start_action_buttons],
                         [divmod(index, 2) for index in range(6)])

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
