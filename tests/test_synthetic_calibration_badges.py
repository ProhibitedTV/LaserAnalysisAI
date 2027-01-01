"""Report labels distinguish measured synthetic calibration from missing OCR."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from laserlab import app_api

from laserlab.report import build_report
from laserlab.stats import summarize_results

try:
    from test_metric_validity import ocr_records, unavailable
except ModuleNotFoundError:
    from tests.test_metric_validity import ocr_records, unavailable


class SyntheticCalibrationBadgeTests(unittest.TestCase):
    def test_actual_sealed_ocr_run_does_not_call_unavailable_calibration_failed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            images = root / "fixture"
            images.mkdir()
            image = Path(__file__).resolve().parents[1] / "docs" / "field-test" / "geometric.png"
            (images / "sample.png").write_bytes(image.read_bytes())
            exp = root / "experiment"
            app_api.create_experiment(exp)
            app_api.add_capture(exp, images, "image-set", "laser", max_frames=1)
            with patch("laserlab.pipeline.configured_font_ocr_adapters", return_value=[]), patch(
                "laserlab.detectors._TESSERACT_ADAPTER.availability", return_value=(False, "fixture OCR unavailable")
            ):
                app_api.run_analysis(experiment_dir=exp, profile="baseline", primary_metric="ocr_symbol_score",
                                     protocol="ocr", control_generation="none", blind_seed=59)
            report = app_api.load_latest_report(exp)
            self.assertIs(report["review_state"]["unblinded"], False)
            aggregate = report["aggregate_statistics"]
            self.assertGreater(aggregate["synthetic_positive_count"], 0)
            self.assertIsNone(aggregate["calibration_passed"])
            self.assertIsNone(aggregate["synthetic_positive_mean_score"])
            self.assertIn("synthetic calibration unavailable", report["badges"])
            self.assertNotIn("synthetic calibration failed", report["badges"])
            self.assertIn("could not measure the practice image", Path(report["local_paths"]["report_html"]).read_text(encoding="utf-8"))

    def test_report_uses_measured_status_not_font_health(self):
        for available, recognized, expected, help_text in (
            (False, False, "synthetic calibration unavailable", "could not measure the practice image"),
            (True, False, "synthetic calibration failed", "did not reach the expected score"),
            (True, True, "synthetic calibration passed", "does not tell you how accurate"),
        ):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as temporary:
                experiment = Path(temporary)
                run_dir = experiment / "runs/current"
                run_dir.mkdir(parents=True)
                record = ocr_records(1, positive=recognized)[0]
                record["unblinded_label"] = "synthetic_positive"
                if not available:
                    unavailable(record)
                records = [record]
                aggregate = summarize_results(records, 31, primary_metric="ocr_symbol_score")
                self.assertIs(aggregate["calibration_passed"], recognized if available else None)
                report = build_report(experiment, run_dir, {
                    "run_id": "synthetic-badges", "experiment_id": "test", "created_at": "",
                    "blind_seed": 31, "profile": "baseline", "protocol": "ocr", "results": records,
                    "review_state": {"unblinded": True}, "aggregate_statistics": aggregate,
                })
                self.assertEqual([badge for badge in report["badges"] if "calibration" in badge], [expected])
                rendered = (run_dir / "report.html").read_text(encoding="utf-8")
                self.assertIn(expected, rendered)
                self.assertIn("Practice image check:", rendered)
                self.assertIn(help_text, rendered)
