"""The public synthetic field-check images must remain valid and distinct."""
import contextlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from laserlab.branding import BRAND_FONT_ENV, BRAND_FONT_VARIANTS, brand_font_path
from laserlab.cli import main
from laserlab.font_ocr import CodeOfRealityTemplateAdapter, _source_mask, reference_font_identity


FIXTURE_DIR = Path(__file__).resolve().parents[1] / "docs" / "field-test"


class FieldOCRFixtureTests(unittest.TestCase):
    def read_fixture(self, filename):
        image = cv2.imread(str(FIXTURE_DIR / filename), cv2.IMREAD_COLOR)
        self.assertIsNotNone(image, filename)
        self.assertEqual(image.shape, (64, 64, 3))
        self.assertEqual(image.dtype, np.uint8)
        return image

    def test_blank_control_decodes_and_abstains_at_mask_stage(self):
        image = self.read_fixture("blank.pgm")
        self.assertFalse(np.any(image))
        self.assertIsNone(_source_mask(image))

    def test_geometric_control_decodes_with_high_contrast_and_valid_mask(self):
        image = self.read_fixture("geometric.pgm")
        self.assertEqual(set(np.unique(image)), {0, 255})
        self.assertEqual(int(np.count_nonzero(image[:, :, 0])), 433)
        mask = _source_mask(image)
        self.assertIsNotNone(mask)
        self.assertEqual(mask.shape, (64, 64))
        self.assertGreater(int(np.count_nonzero(mask)), 0)

    def test_desktop_png_probes_preserve_exact_pgm_pixels(self):
        for stem in ("blank", "geometric"):
            with self.subTest(probe=stem):
                png = self.read_fixture(f"{stem}.png")
                pgm = self.read_fixture(f"{stem}.pgm")
                np.testing.assert_array_equal(png, pgm)

    def test_blank_png_field_command_preserves_abstention_or_unavailability(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main([
                "font-ocr", "--image", str(FIXTURE_DIR / "blank.png"),
                "--variant", "oracle,classic",
            ])
        result = json.loads(output.getvalue())
        attempts = result["attempts"]
        self.assertEqual(
            [attempt["engine_id"] for attempt in attempts],
            ["codeofreality-template:oracle", "codeofreality-template:classic"],
        )
        self.assertFalse(result["scientific_accuracy_validated"])
        for attempt in attempts:
            with self.subTest(engine=attempt["engine_id"]):
                self.assertIsNone(attempt["text"])
                self.assertEqual(attempt["word_boxes"], [])
                self.assertEqual(attempt["character_boxes"], [])
                self.assertIsNone(attempt["settings"]["language"])
                if attempt["available"]:
                    self.assertIsNone(attempt["failure_reason"])
                else:
                    self.assertTrue(attempt["failure_reason"])
        complete = all(attempt["available"] for attempt in attempts)
        self.assertEqual(result["comparison_complete"], complete)
        self.assertEqual(code, 0 if complete else 2)

    def test_template_field_command_reports_a_missing_font_without_tesseract_fallback(self):
        with TemporaryDirectory() as temp:
            missing = Path(temp) / "not-installed.ttf"

            def local_reference(variant):
                return missing if variant == "oracle" else brand_font_path(variant)

            output = io.StringIO()
            with patch("laserlab.font_ocr.brand_font_path", side_effect=local_reference), patch(
                "laserlab.ocr_adapters.TesseractAdapter._module",
                side_effect=AssertionError("Template-only OCR must not load Tesseract"),
            ) as baseline, contextlib.redirect_stdout(output):
                status = main(["font-ocr", "--image", str(FIXTURE_DIR / "blank.png"), "--variant", "all"])
            baseline.assert_not_called()

        self.assertEqual(status, 2)
        result = json.loads(output.getvalue())
        self.assertFalse(result["comparison_complete"])
        attempts = result["attempts"]
        self.assertEqual([item["engine_id"] for item in attempts],
                         [f"codeofreality-template:{variant}" for variant in BRAND_FONT_VARIANTS])
        oracle = next(item for item in attempts if item["engine_id"].endswith(":oracle"))
        self.assertFalse(oracle["available"])
        self.assertIn("font not installed", oracle["failure_reason"])
        for item in attempts:
            self.assertIsNone(item["text"])
            self.assertIsNone(item["settings"]["language"])

    def test_stale_classic_override_is_rejected_without_leaking_path_or_falling_back(self):
        with TemporaryDirectory() as temp:
            private = Path(temp) / "FIXTURE_PRIVATE_FONT_PATH.otf"
            private.write_bytes(b"not the reviewed classic font" * 64)
            for command in (
                ["font-verify", "--require-all"],
                ["font-ocr", "--image", str(FIXTURE_DIR / "blank.png"), "--variant", "oracle,classic"],
            ):
                with self.subTest(command=command[0]):
                    output = io.StringIO()
                    with patch.dict(os.environ, {BRAND_FONT_ENV: str(private)}), patch(
                        "laserlab.ocr_adapters.TesseractAdapter._module",
                        side_effect=AssertionError("Template-only diagnostics must not load Tesseract"),
                    ) as baseline, contextlib.redirect_stdout(output):
                        self.assertEqual(main(command), 2)
                        baseline.assert_not_called()
                    self.assertNotIn(private.name, output.getvalue())
                    result = json.loads(output.getvalue())
                    if command[0] == "font-verify":
                        classic = next(row for row in result["fonts"] if row["variant"] == "classic")
                        self.assertEqual(classic["status"], "unexpected_fingerprint")
                        self.assertFalse(result["all_verified"])
                    else:
                        self.assertFalse(result["comparison_complete"])
                        oracle, classic = result["attempts"]
                        self.assertEqual(oracle["engine_id"], "codeofreality-template:oracle")
                        self.assertEqual(classic["engine_id"], "codeofreality-template:classic")
                        self.assertFalse(classic["available"])
                        self.assertIsNone(classic["text"])
                        self.assertIsNone(classic["settings"]["language"])
                        self.assertIn("reviewed font fingerprint", classic["failure_reason"])

    def test_symbol_comparison_preserves_blank_control_and_measured_tie(self):
        geometric = str(FIXTURE_DIR / "geometric.png")
        blank = str(FIXTURE_DIR / "blank.png")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main([
                "symbol-compare",
                "--laser-image", geometric,
                "--reported-symbol-image", geometric,
                "--control-laser-image", blank,
                "--control-laser-image", geometric,
                "--variant", "oracle,classic",
                "--no-tesseract",
            ])
        self.assertEqual(code, 0)
        result = json.loads(output.getvalue())
        self.assertEqual(
            result["selected_references"],
            [reference_font_identity("oracle"), reference_font_identity("classic")],
        )
        self.assertEqual([row["variant"] for row in result["font_attempts"]], ["oracle", "classic"])
        self.assertIsNone(result["tesseract"])
        self.assertEqual(result["comparison"]["status"], "measured")
        self.assertEqual(result["comparison"]["foreground_intersection_over_union"], 1.0)
        self.assertEqual(result["comparison"]["normalized_pixel_difference"], 0.0)
        absent, tie = result["control_comparisons"]
        self.assertEqual(absent["comparison"]["status"], "unavailable")
        self.assertIsNone(absent["difference_in_normalized_pixel_distance"])
        self.assertIsNone(absent["laser_more_visually_similar_than_control"])
        self.assertEqual(tie["comparison"]["status"], "measured")
        self.assertEqual(tie["difference_in_normalized_pixel_distance"], 0.0)
        self.assertFalse(tie["laser_more_visually_similar_than_control"])
        summary = result["control_summary"]
        self.assertEqual(summary["measured_control_count"], 1)
        self.assertEqual(summary["unavailable_control_count"], 1)
        self.assertEqual(summary["laser_equal_to_control_count"], 1)
        self.assertEqual(summary["laser_more_similar_than_control_count"], 0)
        self.assertFalse(summary["statistical_significance_estimated"])
        self.assertEqual(result["independent_replicates"], 0)
        self.assertFalse(result["language_or_common_origin_established"])


    def test_calibration_reconciles_outcomes_without_treating_missing_fonts_as_zero_hits(self):
        selected = ("oracle", "classic")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["font-calibrate", "--variant", ",".join(selected)])
        result = json.loads(output.getvalue())
        self.assertEqual(result["variant_count"], len(selected))
        self.assertEqual(
            result["selected_references"], [reference_font_identity(variant) for variant in selected],
        )
        self.assertEqual([row["variant"] for row in result["variants"]], list(selected))
        self.assertEqual(result["purpose"], "synthetic-font-self-consistency-only")
        self.assertFalse(result["empirical_accuracy_validated"])
        self.assertEqual(result["independent_laser_capture_count"], 0)
        for row in result["variants"]:
            with self.subTest(variant=row["variant"]):
                available, _ = CodeOfRealityTemplateAdapter(row["variant"]).availability()
                if available:
                    self.assertEqual(row["status"], "evaluated")
                    self.assertGreater(row["sample_count"], 0)
                    self.assertGreater(row["negative_control_count"], 0)
                else:
                    self.assertEqual(row["status"], "unavailable")
                    self.assertTrue(row["reason"])
                    self.assertEqual(row["sample_count"], 0)
                    self.assertEqual(row["negative_control_count"], 0)
                self.assertEqual(row["sample_count"], sum(
                    row[key] for key in ("correct_matches", "incorrect_matches", "abstentions", "failed_attempts")
                ))
                self.assertEqual(row["negative_control_count"], sum(row[key] for key in (
                    "negative_control_rejections", "negative_control_false_accepts", "negative_control_failed_attempts",
                )))
        for key, total in result["totals"].items():
            self.assertEqual(total, sum(row[key] for row in result["variants"]), key)
        evaluated = sum(row["status"] == "evaluated" for row in result["variants"])
        self.assertEqual(result["evaluated_variants"], evaluated)
        self.assertEqual(code, 0 if evaluated == len(selected) else 2)


if __name__ == "__main__":
    unittest.main()
