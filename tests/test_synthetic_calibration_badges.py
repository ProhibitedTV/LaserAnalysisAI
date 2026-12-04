"""Report labels distinguish measured synthetic calibration from missing OCR."""
import tempfile
import unittest
from pathlib import Path

from laserlab.report import build_report
from laserlab.stats import summarize_results

from test_metric_validity import ocr_records, unavailable


class SyntheticCalibrationBadgeTests(unittest.TestCase):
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
