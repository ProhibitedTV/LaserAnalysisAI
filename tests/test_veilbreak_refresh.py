"""Explicit online lookup, then a separately approved local metadata update."""
import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
from gui.confirmation import ConfirmationDialog
from gui.lab_dashboard import LabDashboardWindow
from laserlab import app_api
from laserlab.manifest import load_manifest, manifest_path, write_manifest
from laserlab.veilbreak_bridge import VeilbreakError, safe_public_record
from laserlab.veilbreak_refresh import apply_comparison, compare_link, saved_links


class ReferenceChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["LaserLab"])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "personal"
        app_api.create_experiment(self.root)
        self.record = {"id": 7, "title": "Beam", "laser_wavelength": 532,
                       "equipment": ["camera", "grating"], "projection_distance": 2}
        app_api.link_veilbreak_reference(self.root, safe_public_record(self.record, "protocols"))
        self.link = saved_links(self.root)[0]
        self.client = Mock()
        self.client.call.return_value = {**self.record, "title": "Beam\nUpdated", "laser_wavelength": 650,
                                         "questionnaire": "PRIVATE", "author": "PRIVATE"}

    def snapshot(self):
        return manifest_path(self.root).read_bytes()

    def test_exact_lookup_no_cache_no_writes_then_update_only_selected_link(self):
        app_api.link_veilbreak_reference(self.root, safe_public_record(self.record, "experiments"))
        data = load_manifest(self.root)
        data["outputs"] = {"review_state": "unblinded", "score": 123}
        data["notes"] = "private path"
        write_manifest(self.root, data)
        before = self.snapshot()
        with patch("laserlab.catalog_cache.CatalogCache.save", side_effect=AssertionError):
            preview = compare_link(saved_links(self.root)[0], client=self.client)
        self.client.call.assert_called_once_with("get_protocol_by_id", {"id": 7})
        self.assertEqual(len(preview.changes), 2)
        self.assertIn("Beam\\nUpdated", preview.changes[0])
        self.assertIn("650", preview.changes[1])
        self.assertNotIn("PRIVATE", preview.replacement_json)
        self.assertNotIn("private path", preview.replacement_json)
        for choice in (False, None, 1, "yes"):
            with self.assertRaises(ValueError):
                apply_comparison(preview, confirmed=choice)
        self.assertEqual(self.snapshot(), before)
        with patch("laserlab.veilbreak_bridge.build_opener", side_effect=AssertionError):
            apply_comparison(preview, confirmed=True)
        actual = load_manifest(self.root)
        new = actual["external_dataset_references"][0]
        self.assertEqual(new["catalog_provenance"]["origin"], "live")
        self.assertEqual(new["optical_metadata"]["wavelength_nm"], 650)
        self.assertIn("grating", new["optical_metadata"]["equipment"]["notes"])
        self.assertTrue(new["excluded_from_detector_scoring"])
        self.assertNotEqual(new["source_sha256"], data["external_dataset_references"][0]["source_sha256"])
        data["external_dataset_references"][0] = new
        self.assertEqual(data, actual)

    def test_unchanged_title_and_fields_leave_bytes_intact(self):
        self.client.call.return_value = self.record
        before = self.snapshot()
        result = compare_link(self.link, client=self.client)
        self.assertEqual(result.changes, ())
        with self.assertRaises(ValueError):
            apply_comparison(result, confirmed=True)
        self.assertEqual(self.snapshot(), before)

    def test_rejects_stale_selection_or_review_and_expired_response(self):
        preview = compare_link(self.link, client=self.client)
        payload = json.loads(preview.replacement_json)
        payload["catalog_provenance"]["expires_at"] = "2000-01-01T00:00:00Z"
        with self.assertRaises(VeilbreakError):
            apply_comparison(replace(preview, replacement_json=json.dumps(payload)), confirmed=True)
        data = load_manifest(self.root)
        data["notes"] = "Edited in another window"
        write_manifest(self.root, data)
        with self.assertRaisesRegex(ValueError, "changed"):
            apply_comparison(preview, confirmed=True)
        with self.assertRaisesRegex(ValueError, "changed"):
            compare_link(self.link, client=self.client)
        self.assertEqual(self.client.call.call_count, 1)
        self.assertEqual(load_manifest(self.root), data)

    def test_demo_blinded_invalid_and_duplicate_links_cannot_be_selected(self):
        data = load_manifest(self.root)
        refs = data["external_dataset_references"]
        for override in ({"experiment_purpose": "demo"}, {"outputs": {"review_state": "blinded"}},
                         {"external_dataset_references": refs * 2},
                         *({"external_dataset_references": [{**refs[0], "record_id": n}]}
                           for n in (0, True, "1", 2**53, -1))):
            write_manifest(self.root, {**data, **override})
            with self.assertRaises(ValueError):
                saved_links(self.root)
        with self.assertRaises(FileNotFoundError):
            saved_links(self.root / "missing")
        self.assertFalse((self.root / "missing").exists())

    def test_rejects_wrong_id_and_nested_text_without_writing(self):
        before = self.snapshot()
        for change in ({"id": 8}, {"title": {"name": "PRIVATE"}}, {"tags": [{"private": "data"}]},
                       {"equipment": [{"name": "PRIVATE"}]}, {"laser_class": {"private": 1}}):
            self.client.call.return_value = {**self.record, **change}
            with self.assertRaises(VeilbreakError):
                compare_link(self.link, client=self.client)
            self.assertEqual(self.snapshot(), before)

    def test_dashboard_confirmation_before_network_and_again_before_save(self):
        window = LabDashboardWindow(preferences={})
        self.addCleanup(window.close)
        window.experiment_dir = self.root
        before = self.snapshot()
        dialogs = []
        def confirm(dialog):
            self.assertTrue(dialog.cancel.isDefault())
            dialogs.append(dialog.details.toPlainText())
            return next(answers)
        def worker(label, task, finished):
            finished(task())
        with patch.object(ConfirmationDialog, "exec_", confirm), patch.object(window, "_run_worker", worker), \
             patch("laserlab.veilbreak_bridge.VeilbreakClient", return_value=self.client):
            answers = iter([0, 1, 0, 1, 1])
            window.check_link_button.click()
            self.client.call.assert_not_called()
            window.check_link_button.click()
            self.assertIn("Wavelength (nm)", dialogs[-1])
            self.assertEqual(self.snapshot(), before)
            window.check_link_button.click()
            self.assertIn("Updated Protocol #7", window.community_data_status.text())
            self.assertEqual(self.client.call.call_count, 2)
            self.assertNotEqual(self.snapshot(), before)
