"""Desktop entry and local isolation of the matched OCR practice clips."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

from gui.lab_dashboard import LabDashboardWindow
from laserlab import app_api
from laserlab.manifest import load_manifest


class GuidedControlsTests(unittest.TestCase):
    def test_two_controls_are_sampled_at_the_same_times_in_a_new_demo(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve() / "personal"
            app_api.create_experiment(base)
            before = (base / "manifest.json").read_bytes()
            with patch("laserlab.app_api.run_analysis", return_value={"run_id": "test"}) as run:
                result = app_api.run_review_controls(base)
            target = Path(result["experiment_dir"])
            manifest = load_manifest(target)
            self.assertEqual((base / "manifest.json").read_bytes(), before)
            self.assertNotEqual(base, target)
            self.assertEqual(manifest["experiment_purpose"], "demo")
            self.assertEqual(
                {c["label"]: [f["timestamp_ms"] for f in c["frames"]] for c in manifest["captures"]},
                {"synthetic_positive": [0, 1000, 2000], "synthetic_negative": [0, 1000, 2000]},
            )
            for source in manifest["sources"]:
                self.assertEqual(source["metadata"]["footage_class"], "calibration_fixture")
                path = Path(source["path"])
                self.assertEqual(path.parent, target / "practice-inputs")
                self.assertTrue(path.is_file())
                self.assertNotIn("text", path.name)
            self.assertEqual(list(target.rglob("ground-truth.json")), [])
            run.assert_called_once_with(
                target, profile="baseline", protocol="ocr",
                primary_metric="ocr_symbol_score", control_generation="none",
            )

    def test_failed_import_does_not_delete_existing_project(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve() / "personal"
            app_api.create_experiment(base)
            before = (base / "manifest.json").read_bytes()
            with patch("laserlab.app_api.add_capture", side_effect=RuntimeError("decoder unavailable")):
                with self.assertRaisesRegex(RuntimeError, "decoder unavailable"):
                    app_api.run_review_controls(base)
            self.assertEqual(list(base.parent.iterdir()), [base])
            self.assertEqual((base / "manifest.json").read_bytes(), before)

    def test_pair_is_hidden_while_blinded_and_uses_the_same_variant_afterward(self):
        manifest = {"experiment_purpose": "demo", "practice_kind": "matched_ocr_controls",
                    "outputs": {"review_state": "blinded"}}
        base = Path("/practice")
        unblinded = {"review_state": {"unblinded": True}, "results": [
            {"unblinded_label": "synthetic_positive", "timestamp_ms": 0,
             "preprocessing_variant": "grayscale", "source_path": "wrong-time"},
            {"unblinded_label": "synthetic_positive", "timestamp_ms": 1000,
             "preprocessing_variant": "grayscale", "source_path": "known"},
            {"unblinded_label": "synthetic_negative", "timestamp_ms": 1000,
             "preprocessing_variant": "contrast", "source_path": "wrong-variant"},
            {"unblinded_label": "synthetic_negative", "timestamp_ms": 1000,
             "preprocessing_variant": "grayscale", "source_path": "blank"},
        ]}
        with patch("laserlab.app_api.load_manifest", return_value=manifest), patch(
            "laserlab.app_api.latest_run_dir", return_value=base / "run"
        ), patch("laserlab.app_api.load_json", return_value=unblinded) as load:
            self.assertEqual(app_api.load_review_control_pair(base), [])
            load.assert_not_called()
            manifest["outputs"]["review_state"] = "unblinded"
            self.assertEqual([row["source_path"] for row in app_api.load_review_control_pair(base)], ["known", "blank"])

    def test_setup_button_queues_worker_and_switches_only_after_success(self):
        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            payload = {"experiment_dir": str(base / "ocr-controls-demo"), "run": {"run_id": "test"}}
            with patch("gui.lab_dashboard.default_experiments_dir", return_value=base):
                window = LabDashboardWindow(preferences={
                    "schema_version": 1, "recent_experiments": [], "last_source_directory": None,
                })
                try:
                    with patch.object(window, "_run_worker") as worker, patch.object(
                        window, "_demo_finished"
                    ) as finish, patch("gui.lab_dashboard.app_api.run_review_controls", return_value=payload) as run:
                        window.try_ocr_controls_button.click()
                        worker.assert_called_once()
                        run.assert_not_called()
                        finish.assert_not_called()
                        _, task, completed = worker.call_args.args
                        self.assertEqual(task(), payload)
                        run.assert_called_once_with(base / "ocr-controls")
                        completed(payload)
                        finish.assert_called_once_with(payload)
                        self.assertIn("unblind", window.status.currentMessage())
                finally:
                    window.close()


if __name__ == "__main__":
    unittest.main()
