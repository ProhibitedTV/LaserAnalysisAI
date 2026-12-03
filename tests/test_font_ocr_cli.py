"""Standalone template OCR must distinguish incomplete execution from no match."""
import contextlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from laserlab.cli import main
from laserlab.branding import BRAND_FONT_VARIANTS, KNOWN_FONT_SHA256
from laserlab.font_ocr import CodeOfRealityTemplateAdapter, TEMPLATE_VERSION
from laserlab.ocr_adapters import OCRPayload


class FontOCRCLITests(unittest.TestCase):
    def run_cli(self, availability, payload, variant="classic"):
        output = io.StringIO()
        with patch("cv2.imread", return_value=np.zeros((32, 32, 3), dtype=np.uint8)), \
             patch.object(CodeOfRealityTemplateAdapter, "availability", return_value=availability), \
             patch.object(CodeOfRealityTemplateAdapter, "recognize", return_value=payload), \
             contextlib.redirect_stdout(output):
            code = main(["font-ocr", "--image", "dummy.png", "--variant", variant])
        return code, json.loads(output.getvalue())

    def test_completed_abstention_is_not_an_execution_failure(self):
        code, result = self.run_cli((True, None), OCRPayload(text=None))
        self.assertEqual(code, 0)
        self.assertTrue(result["comparison_complete"])
        self.assertFalse(result["scientific_accuracy_validated"])
        attempt = result["attempts"][0]
        self.assertIsNone(attempt["text"])
        self.assertIsNone(attempt["failure_reason"])
        self.assertTrue(attempt["preprocessing_metadata"]["user_supplied_image"])
        self.assertNotIn("known_glyph_reference", attempt["preprocessing_metadata"])
        self.assertIsNone(attempt["settings"]["language"])

    def test_unavailable_font_is_incomplete_but_keeps_attempt(self):
        code, result = self.run_cli((False, "font missing"), OCRPayload())
        self.assertEqual(code, 2)
        self.assertFalse(result["comparison_complete"])
        self.assertFalse(result["attempts"][0]["available"])
        self.assertEqual(result["attempts"][0]["failure_reason"], "font missing")

    def test_recognition_error_is_incomplete(self):
        code, result = self.run_cli((True, None), OCRPayload(failure_reason="synthetic error"))
        self.assertEqual(code, 2)
        self.assertFalse(result["comparison_complete"])
        self.assertEqual(result["attempts"][0]["failure_reason"], "synthetic error")

    def test_all_variants_are_preserved_when_unavailable(self):
        code, result = self.run_cli((False, "font missing"), OCRPayload(), "all")
        self.assertEqual(code, 2)
        self.assertFalse(result["comparison_complete"])
        self.assertEqual(len(result["attempts"]), 7)
        self.assertEqual(len({a["engine_id"] for a in result["attempts"]}), 7)

    def test_subset_compares_only_requested_fonts_in_order(self):
        code, result = self.run_cli((True, None), OCRPayload(), "oracle, classic, oracle")
        self.assertEqual(code, 0)
        self.assertEqual(
            [a["engine_id"] for a in result["attempts"]],
            ["codeofreality-template:oracle", "codeofreality-template:classic"],
        )

    def test_invalid_subset_is_rejected_before_reading_input(self):
        for invalid in ("classic,unknown", "all,oracle", "classic,", ""):
            with self.subTest(invalid=invalid), patch("cv2.imread") as reader, \
                 contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                main(["font-ocr", "--image", "dummy.png", "--variant", invalid])
            self.assertEqual(error.exception.code, 2)
            reader.assert_not_called()

    def test_all_comparison_commands_record_the_same_ordered_pins_when_fonts_are_missing(self):
        expected = [
            {"variant": variant, "engine_id": f"codeofreality-template:{variant}", "engine_version": TEMPLATE_VERSION,
             "expected_font_sha256": KNOWN_FONT_SHA256[BRAND_FONT_VARIANTS[variant][1]]}
            for variant in ("oracle", "classic")
        ]
        commands = [
            (["font-ocr", "--image", "blank.png"], 2),
            (["font-calibrate"], 2),
            (["symbol-compare", "--laser-image", "blank.png", "--reported-symbol-image", "blank.png", "--no-tesseract"], 0),
        ]
        for command, expected_code in commands:
            output = io.StringIO()
            with self.subTest(command=command[0]), \
                 patch("cv2.imread", return_value=np.zeros((32, 32, 3), dtype=np.uint8)), \
                 patch("laserlab.font_ocr.brand_font_path", return_value=Path("not-installed") / "font.ttf"), \
                 contextlib.redirect_stdout(output):
                self.assertEqual(main([*command, "--variant", "oracle,classic,oracle"]), expected_code)
            result = json.loads(output.getvalue())
            self.assertEqual(result["selected_references"], expected)
            self.assertNotIn("not-installed", output.getvalue())

    def test_match_is_completed_but_not_scientific_validation(self):
        code, result = self.run_cli((True, None), OCRPayload(text="a"))
        self.assertEqual(code, 0)
        self.assertTrue(result["comparison_complete"])
        self.assertFalse(result["scientific_accuracy_validated"])
        self.assertEqual(result["attempts"][0]["text"], "a")


if __name__ == "__main__":
    unittest.main()
