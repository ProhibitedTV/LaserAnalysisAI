"""First launch through reviewed, local Veilbreak linking without network access."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from gui.confirmation import ConfirmationDialog
from gui.lab_dashboard import LabDashboardWindow
from gui.veilbreak_catalog import VeilbreakCatalogDialog
from laserlab.manifest import load_manifest
from laserlab.veilbreak_bridge import MCP_ENDPOINT, safe_public_record


class FirstRunReferences(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for guard in (
            patch("gui.lab_dashboard.default_experiments_dir", return_value=self.root),
            patch("laserlab.preferences.preferences_path", return_value=self.root / "prefs.json"),
            patch("laserlab.veilbreak_bridge.build_opener", side_effect=AssertionError("unexpected network")),
        ):
            guard.start()
            self.addCleanup(guard.stop)
        self.window = LabDashboardWindow(preferences={})
        self.addCleanup(self.window.close)
        self.window.resize(960, 700)
        self.window.show()
        self.app.processEvents()
        self.record = safe_public_record({
            "id": 7, "title": "<b>Public reference</b>", "questionnaire": "private",
            "meta": {"laser_wavelength": 532, "laser_power": 0, "projection_distance": 10}
        }, "protocols")

    def select(self):
        with patch.object(VeilbreakCatalogDialog, "exec_", return_value=VeilbreakCatalogDialog.Accepted):
            self.window._choose_veilbreak_record("protocols", [self.record])

    def test_first_launch_and_toggling_preserve_pending_work(self):
        w = self.window
        self.assertFalse(w.setup_steps.isVisible())
        self.assertTrue(w.home_demo_button.isVisible())
        w.setup_toggle.click()
        self.assertTrue(w.experiment_path.isVisible())
        w.setup_steps.setCurrentIndex(1)
        w.source_path.setText("pending")
        w.setup_toggle.click()
        self.assertFalse(w.setup_steps.isVisible())
        w.setup_toggle.click()
        self.assertTrue(w.source_path.isVisible())
        self.assertEqual(w.source_path.text(), "pending")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_exact_id_and_preview_do_not_silently_pick_a_partial_match(self):
        dialog = VeilbreakCatalogDialog("protocols", [dict(self.record, record_id=17), self.record])
        self.addCleanup(dialog.close)
        dialog.search.setText("#7 public")
        self.assertEqual(dialog.table.rowCount(), 1)
        self.assertEqual(dialog.selected_record()["record_id"], 7)
        self.assertEqual(dialog.details.textFormat(), Qt.PlainText)
        for text in ("532 nm", "0 mW", "3.048 m"):
            self.assertIn(text, dialog.details.text())
        dialog.table.clearSelection()
        self.assertFalse(dialog.use_button.isEnabled())
        dialog.search.setText("#1")
        self.assertIsNone(dialog.selected_record())
        self.assertIn("No matches", dialog.details.text())

    def test_select_then_open_requires_review_of_current_destination_and_explicit_consent(self):
        w = self.window
        self.select()
        self.assertTrue(w.reference_bar.isVisible())
        self.assertFalse(w.review_reference.isVisible())
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertTrue(w.open_experiment())
        original = w.experiment_dir / "manifest.json"
        before = original.read_bytes()
        self.assertTrue(w.review_reference.isVisible())
        QTimer.singleShot(0, lambda: QTest.keyClick(self.app.activeModalWidget(), Qt.Key_Escape))
        w.review_reference.click()
        self.assertEqual(original.read_bytes(), before)
        self.assertTrue(w.reference_bar.isVisible())
        w.experiment_path.setText(str(self.root / "another"))
        self.assertTrue(w.open_experiment())
        inspected = []

        def confirm():
            dialog = self.app.activeModalWidget()
            inspected.append((dialog.details.toPlainText(), dialog.cancel.isDefault()))
            dialog.confirm.click()

        QTimer.singleShot(0, confirm)
        w.review_reference.click()
        self.assertIn(str(w.experiment_dir), inspected[0][0])
        self.assertIn("linked locally", w.status.currentMessage())
        self.assertIn(self.record["title"], inspected[0][0])
        self.assertTrue(inspected[0][1])
        self.assertFalse(w.reference_bar.isVisible())
        self.assertEqual(original.read_bytes(), before)
        manifest = load_manifest(w.experiment_dir)
        self.assertEqual(manifest["captures"], [])
        self.assertEqual(manifest["protocol"], "anomaly")
        link, = manifest["external_dataset_references"]
        self.assertEqual(link["record_id"], 7)
        self.assertTrue(link["excluded_from_detector_scoring"])
        self.assertNotIn("private", str(link))
        self.assertNotIn("Public reference", (self.root / "prefs.json").read_text())

    def test_selection_and_dismissal_clear_the_previous_status_in_each_preview(self):
        w = self.window
        for lang in ("en", "fr", "de", "pt", "es", "ar"):
            with self.subTest(language=lang):
                w._change_language(lang)
                w.status.showMessage("Reading Veilbreak public protocols")
                self.select()
                message = w.status.currentMessage()
                self.assertTrue(message)
                self.assertNotIn("Reading", message)
                self.assertIn(message, w.reference_notice.text())
                w.dismiss_reference.click()
                self.assertNotEqual(message, w.status.currentMessage())
                self.assertFalse(w.reference_bar.isVisible())
                self.assertIsNone(w._pending_reference)

    def test_expired_selection_refused_and_can_be_dismissed(self):
        start = datetime.now(timezone.utc) - timedelta(days=2)
        self.record["catalog_provenance"] = {
            "source_endpoint": MCP_ENDPOINT, "origin": "saved", "retrieved_at": start.isoformat(),
            "expires_at": (start + timedelta(days=1)).isoformat(),
        }
        w = self.window
        self.select()
        self.assertTrue(w.open_experiment())
        manifest = w.experiment_dir / "manifest.json"
        before = manifest.read_bytes()
        with patch.object(ConfirmationDialog, "exec_", return_value=ConfirmationDialog.Accepted), patch.object(w, "_error") as error:
            w.review_reference.click()
            self.assertIn("expired", error.call_args.args[0])
        self.assertEqual(manifest.read_bytes(), before)
        w.dismiss_reference.click()
        self.assertIsNone(w._pending_reference)
        self.assertFalse(w.reference_bar.isVisible())

    def test_practice_sealed_and_busy_states_cannot_link(self):
        w = self.window
        self.assertTrue(w.open_experiment())
        w.is_demo_experiment = True
        self.select()
        self.assertFalse(w.review_reference.isVisible())
        with patch.object(ConfirmationDialog, "exec_") as confirm:
            w._review_pending_reference()
            w.is_demo_experiment = False
            w._populate_report({"review_state": {"unblinded": False}})
            w._review_pending_reference()
            self.assertFalse(w.tabs.isTabVisible(0))
            w._populate_report({"review_state": {"unblinded": True}})
            w._set_busy(True)
            w._review_pending_reference()
            w._set_busy(False)
            confirm.assert_not_called()
