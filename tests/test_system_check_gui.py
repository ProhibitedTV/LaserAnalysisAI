"""System Check is readable and copies only the displayed build identity."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QWidget

from gui.lab_dashboard import LabDashboardWindow
from gui.system_check import SystemCheckDialog


class SystemCheckGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_system_check_shows_diagnostics_but_copies_only_build(self):
        window = LabDashboardWindow(preferences={})
        self.addCleanup(window.close)
        clipboard = QApplication.clipboard()
        original = clipboard.text()
        self.addCleanup(clipboard.setText, original)
        clipboard.setText("unchanged")
        collected = {
            "laserlab_version": "0.9.9",
            "runtime": {"frozen": True, "python_version": "3.11.1", "build_identity": {
                "build_channel": "release", "target": "linux-x86_64", "source_revision": "a" * 40,
            }},
        }
        dialogs = []
        with patch("gui.lab_dashboard.collect_diagnostics", return_value=collected), patch.object(
            SystemCheckDialog, "exec_", lambda dialog: dialogs.append(dialog)
        ):
            window.show_system_check()
        self.assertEqual(len(dialogs), 1)
        dialog = dialogs[0]
        self.addCleanup(dialog.close)
        self.assertTrue(dialog.details.isReadOnly())
        self.assertEqual(dialog.details.accessibleName(), "System Check results")
        self.assertIn("Python 3.11.1", dialog.details.toPlainText())
        self.assertIn("OCR engines (independent)", dialog.details.toPlainText())
        self.assertEqual(clipboard.text(), "unchanged")
        dialog.copy_button.click()
        self.assertEqual(clipboard.text(), f"LaserLab 0.9.9\nBuild: release / linux-x86_64\nSource revision: {'a' * 40}")
        self.assertIn("Nothing was sent", dialog.copy_status.text())

    def test_preview_languages_translate_controls_but_keep_build_text_stable(self):
        owner = QWidget()
        self.addCleanup(owner.close)
        clipboard = QApplication.clipboard()
        self.addCleanup(clipboard.setText, clipboard.text())
        payload = "LaserLab 0.9.9\nSource revision: not recorded"
        for language, copy_caption in (
            ("es", "Copiar datos de la versión"),
            ("fr", "Copier les détails de la version"),
            ("pt", "Copiar dados da versão"),
            ("de", "Build-Daten kopieren"),
            ("ar", "نسخ تفاصيل الإصدار"),
            ("unsupported", "Copy build details"),
        ):
            with self.subTest(language=language):
                owner.language = language
                dialog = SystemCheckDialog("OCR engines (independent)", payload, owner)
                self.addCleanup(dialog.close)
                self.assertEqual(dialog.copy_button.text(), copy_caption)
                self.assertEqual(dialog.details.toPlainText(), "OCR engines (independent)")
                self.assertEqual(dialog.details.layoutDirection(), Qt.LeftToRight)
                if language == "ar":
                    self.assertEqual(dialog.layoutDirection(), Qt.RightToLeft)
                dialog.copy_button.click()
                self.assertEqual(clipboard.text(), payload)
                if language == "de":
                    self.assertEqual(dialog.close_button.text(), "Schließen")
                    self.assertIn("Es wurde nichts gesendet.", dialog.copy_status.text())
                if language == "pt":
                    self.assertEqual(dialog.close_button.text(), "Fechar")
                    self.assertEqual(dialog.details.accessibleName(), "Resultados da verificação")
                    self.assertIn("Nada foi enviado.", dialog.copy_status.text())
