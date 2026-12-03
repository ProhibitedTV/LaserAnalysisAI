"""The public synthetic field-check images must remain valid and distinct."""
import contextlib
import io
import json
from pathlib import Path
import unittest

import cv2
import numpy as np

from laserlab.cli import main
from laserlab.font_ocr import _source_mask, reference_font_identity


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


if __name__ == "__main__":
    unittest.main()
