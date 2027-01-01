"""Report provenance must describe the recorded run, not the viewing executable."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from laserlab import __version__, app_api
from laserlab.artifacts import load_json, write_json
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

    def test_opening_legacy_report_adds_a_read_only_provenance_view(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "synthetic"
            source.mkdir()
            fixture = Path(__file__).resolve().parents[1] / "docs" / "field-test" / "geometric.png"
            (source / "probe.png").write_bytes(fixture.read_bytes())
            exp = root / "experiment"
            init_experiment(source, "image-set", "laser", exp)
            run = run_experiment(exp, profile_name="baseline", control_generation="none")
            run_dir = exp / "runs" / run["run_id"]
            old_json, old_html, original_results = (run_dir / name for name in ("report.json", "report.html", "results.json"))
            legacy = load_json(old_json)
            legacy.pop("analysis_build", None)
            write_json(old_json, legacy)
            old_html.write_text("<html><body>Original legacy report</body></html>", encoding="utf-8")
            preserved = {path: path.read_bytes() for path in (old_json, old_html, original_results)}

            with patch("laserlab.diagnostics.embedded_build_identity",
                       return_value={"version": __version__, "source_revision": "b" * 40}), patch(
                "laserlab.app_api.build_report", side_effect=AssertionError("Do not recompute a saved review.")
            ) as rebuild:
                refreshed = app_api.load_latest_report(exp)
            rebuild.assert_not_called()
            for key in ("summary", "badges", "top_candidates", "review_state", "review_annotations"):
                self.assertEqual(refreshed[key], legacy[key])
            self.assertEqual(refreshed["analysis_build"], {"version": __version__})
            self.assertIs(refreshed["review_state"]["unblinded"], False)
            saved_view = Path(refreshed["local_paths"]["report_html"])
            self.assertFalse(saved_view.samefile(old_html))
            self.assertIn("source revision not recorded", saved_view.read_text(encoding="utf-8"))
            self.assertNotIn("b" * 40, saved_view.read_text(encoding="utf-8"))
            self.assertEqual({path: path.read_bytes() for path in preserved}, preserved)

            saved_view.unlink()
            saved_view.hardlink_to(old_html)
            app_api.load_latest_report(exp)
            self.assertFalse(saved_view.samefile(old_html))
            self.assertEqual({path: path.read_bytes() for path in preserved}, preserved)

            with patch("laserlab.app_api.write_json", side_effect=PermissionError("fixture folder read-only")):
                original = app_api.load_latest_report(exp)
            # Windows temp paths may differ only in their short/long directory names.
            self.assertTrue(Path(original["local_paths"]["report_html"]).samefile(old_html))
            self.assertNotIn("analysis_build", original)
            self.assertEqual({path: path.read_bytes() for path in preserved}, preserved)

            archived = load_json(original_results)
            archived["run_id"] = "a-different-saved-run"
            write_json(original_results, archived)
            fallback = app_api.load_latest_report(exp)
            self.assertNotIn("analysis_build", fallback)
            self.assertTrue(Path(fallback["local_paths"]["report_html"]).samefile(old_html))
