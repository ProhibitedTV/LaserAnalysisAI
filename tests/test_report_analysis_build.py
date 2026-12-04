"""Report provenance must describe the recorded run, not the viewing executable."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from laserlab import __version__
from laserlab.ingest import init_experiment
from laserlab.pipeline import run_experiment
from laserlab.report import build_report


class AnalysisBuildReportTests(unittest.TestCase):
    def test_real_analysis_records_build_and_reopened_report_does_not_relabel_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "synthetic"
            source.mkdir()
            fixture = Path(__file__).resolve().parents[1] / "docs" / "field-test" / "geometric.png"
            (source / "probe.png").write_bytes(fixture.read_bytes())
            exp = root / "experiment"
            init_experiment(source, "image-set", "laser", exp)
            expected = dict(version=__version__, source_revision="a" * 40, target="linux-x86_64", build_channel="release")
            with patch("laserlab.pipeline.embedded_build_identity", return_value=expected):
                run = run_experiment(exp, profile_name="baseline", blind_seed=43)
            run_dir = exp / "runs" / run["run_id"]
            self.assertEqual(run["analysis_build"], expected)
            self.assertIn("source " + "a" * 40, (run_dir / "report.html").read_text(encoding="utf-8"))
            with patch("laserlab.diagnostics.embedded_build_identity", return_value={**expected, "source_revision": "b" * 40}):
                report = build_report(exp, run_dir, run, write_html=False)
                self.assertEqual(report["analysis_build"], expected)
                run.pop("analysis_build")
                old = build_report(exp, run_dir, run)
                self.assertEqual(old["analysis_build"], {"version": __version__})
                self.assertIn("source revision not recorded", (run_dir / "report.html").read_text(encoding="utf-8"))
