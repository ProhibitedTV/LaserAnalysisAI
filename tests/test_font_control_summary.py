import unittest

from laserlab.font_control_summary import summarize_font_controls
from laserlab.report import font_control_html


def attempt(variant="oracle", **facts):
    return {"engine_id": "codeofreality-template:" + variant, **facts}


def record(role, attempts, **overrides):
    return {
        "capture_id": "never-show-this",
        "unblinded_label": role,
        "capture_metadata": {"footage_class": "primary_wall_projection"},
        "ocr_attempts": attempts,
        **overrides,
    }


class FontControlSummaryTests(unittest.TestCase):
    def test_font_control_summary_keeps_classes_and_outcomes_separate(self):
        run = {
            "review_state": {"unblinded": True},
            "font_ocr_provenance": {
                "schema_version": 1,
                "selected_references": [{"variant": "oracle"}, {"variant": "classic"}],
            },
            "results": [
                record("laser", [attempt(available=True, text="<private-match>"),
                                 attempt(available=True), attempt("symbols-outline", available=True, text="excluded")]),
                record("laser", []),
                record("matched_control", [attempt(available=False, failure_reason="unavailable"),
                                           attempt("classic", available=True, failure_reason="timeout")]),
                record("control", [attempt(available=True, text="probe")], control_type="shuffle"),
                record("synthetic_positive", [attempt(available=True, text="calibration")]),
                record("laser", [attempt(available=True, text="fixture")],
                       capture_metadata={"footage_class": "primary_wall_projection", "fixture_type": "synthetic"}),
                record("control", [attempt(available=True, text="other")]),
            ],
        }
        summary = summarize_font_controls(run)
        assert summary["status"] == "descriptive"
        rows = {(row["variant"], row["source_class"]): row for row in summary["rows"]}
        assert len(rows) == 6
        assert rows["oracle", "empirical_laser"] == {
            "variant": "oracle", "source_class": "empirical_laser", "observations": 2,
            "observations_without_attempt": 1, "possible_match": 1, "abstained": 1,
            "unavailable": 0, "failed": 0, "unknown": 0,
        }
        assert rows["oracle", "declared_matched_control"]["possible_match"] == 0
        assert rows["oracle", "declared_matched_control"]["unavailable"] == 1
        assert rows["classic", "declared_matched_control"]["failed"] == 1
        assert rows["oracle", "generated_null"]["possible_match"] == 1
        assert rows["classic", "generated_null"]["observations_without_attempt"] == 1
        html = font_control_html(summary)
        assert "Generated null probe" in html and "Matched control (declared)" in html
        assert "not independent trials" in html
        assert "private-match" not in html and "never-show-this" not in html

        # A sealed report must not even inspect records that contain source data.
        run["review_state"]["unblinded"] = False
        run["results"] = None
        assert summarize_font_controls(run) == {"status": "sealed"}
        assert font_control_html(summarize_font_controls(run)) == ""


    def test_no_eligible_observations_and_legacy_selection_are_explicit(self):
        run = {"review_state": {"unblinded": True}, "results": []}
        assert summarize_font_controls(run) == {"status": "selection_not_recorded"}
        run["font_ocr_provenance"] = {"schema_version": 1, "selected_references": []}
        assert summarize_font_controls(run) == {"status": "not_selected"}
        run["font_ocr_provenance"]["selected_references"] = [{"variant": "classic"}]
        summary = summarize_font_controls(run)
        assert summary["status"] == "no_eligible_observations"
        assert all(row["observations"] == 0 for row in summary["rows"])
        assert "No eligible" in font_control_html(summary)
