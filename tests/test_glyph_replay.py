"""Exercise replay against real saved image-set runs and the desktop entry point."""
import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QFileDialog, QInputDialog, QWidget

from gui.glyph_replay import GlyphReplayDialog
from gui.lab_dashboard import LabDashboardWindow
from laserlab import app_api
from laserlab.artifacts import load_json, write_json
from laserlab.cli import main
from laserlab.glyph_replay import glyph_replay


class GlyphReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.scratch = TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        cls.root = Path(cls.scratch.name)
        cls.discovery = cls.make_run("discovery", (11, 12))
        cls.holdout = cls.make_run("holdout", (21, 22))
        report = app_api.load_latest_report(cls.discovery)
        results = load_json(Path(report["local_paths"]["results_json"]))
        cls.entry = next(row for row in results["results"] if row["unblinded_label"] == "laser"
                         and row["preprocessing_variant"] == "grayscale")
        cls.ref = {"blind_id": cls.entry["blind_id"], "variant": cls.entry["preprocessing_variant"],
                   "roi_id": cls.entry["candidate_rois"][0]["id"]}

    @classmethod
    def make_run(cls, name, levels):
        experiment = cls.root / (name + "-experiment")
        app_api.create_experiment(experiment)
        for index, role in enumerate(("laser", "matched_control")):
            capture = cls.root / (name + "-" + role)
            capture.mkdir()
            image = Image.new("L", (96, 96), levels[index])
            draw = ImageDraw.Draw(image)
            if index == 0:
                draw.line([(20, 73), (49, 18), (75, 73)], fill=245, width=6)
                draw.line([(35, 56), (62, 56)], fill=245, width=6)
            else:
                draw.line([(13, 49), (82, 49)], fill=230, width=6)
                draw.line([(48, 16), (48, 78)], fill=230, width=6)
            image.save(capture / "input.png")
            app_api.add_capture(experiment, capture, "image-set", role, max_frames=1)
        with patch("laserlab.detectors._TESSERACT_ADAPTER.availability", return_value=(False, "not installed")):
            app_api.run_analysis(experiment, control_generation="none")
        app_api.complete_review(experiment)
        app_api.unblind_latest_run(experiment)
        return experiment

    def test_real_cli_finds_recurrence_separately_from_control(self):
        output = io.StringIO()
        params = ["glyph-replay", "--discovery", str(self.discovery), "--holdout", str(self.holdout),
                  "--blind-id", self.ref["blind_id"], "--variant", self.ref["variant"], "--roi-id", self.ref["roi_id"]]
        with redirect_stdout(output):
            self.assertEqual(main(params), 0)
        summary = json.loads(output.getvalue())
        laser, control = (summary["groups"][k] for k in ("empirical_laser", "declared_matched_control"))
        self.assertGreater(laser["closest"][0]["foreground_iou"], control["closest"][0]["foreground_iou"])
        self.assertGreaterEqual(laser["closest"][0]["foreground_iou"], .85)
        self.assertEqual(laser["frames"], 1)
        self.assertEqual(control["frames"], 1)
        for row in summary["groups"].values():
            self.assertEqual(row["frames"], row["frames_with_measured_crops"]
                             + row["frames_with_only_unavailable_crops"] + row["frames_without_candidates"])
        self.assertEqual(laser["frames_with_measured_crops"], 1)
        self.assertEqual(control["frames_with_measured_crops"], 1)
        self.assertNotIn(str(self.root), output.getvalue())
        self.assertNotIn("ocr_attempts", output.getvalue())

    def test_saved_selection_is_verified_before_reading_holdout(self):
        selection = self.root / "glyph-selection.json"
        setup = ["glyph-replay-selection", "--discovery", str(self.discovery), "--output", str(selection),
                 "--blind-id", self.ref["blind_id"], "--variant", self.ref["variant"], "--roi-id", self.ref["roi_id"]]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(setup), 0)
        original = selection.read_bytes()
        receipt = json.loads(original)
        self.assertNotIn(str(self.root), original.decode())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(setup), 2)
        self.assertEqual(selection.read_bytes(), original)
        command = ["glyph-replay", "--discovery", str(self.discovery), "--holdout", str(self.holdout),
                   "--selection", str(selection)]
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(command), 0)
        self.assertIs(json.loads(output.getvalue())["verified_selection_receipt"], True)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(command + ["--blind-id", self.ref["blind_id"]]), 2)

        report = app_api.load_latest_report(self.discovery)
        saved = load_json(Path(report["local_paths"]["results_json"]))
        row = next(row for row in saved["results"] if row["blind_id"] == self.ref["blind_id"]
                   and row["preprocessing_variant"] == self.ref["variant"])
        roi = next(roi for roi in row["candidate_rois"] if roi["id"] == self.ref["roi_id"])
        crop = self.discovery / roi["processed_crop_path"]
        saved_bytes = crop.read_bytes()
        try:
            with Image.open(crop) as source:
                altered = source.convert("L")
            altered.putpixel((0, 0), (altered.getpixel((0, 0)) + 10) % 256)
            altered.save(crop)
            with self.assertRaisesRegex(ValueError, "no longer matches"):
                glyph_replay(self.discovery, self.root / "holdout-that-must-not-be-opened",
                             **self.ref, selection_receipt=receipt)
        finally:
            crop.write_bytes(saved_bytes)

    def test_cli_rejects_malformed_review_metadata_without_a_traceback(self):
        manifest_path = self.holdout / "manifest.json"
        results_path = Path(app_api.load_latest_report(self.holdout)["local_paths"]["results_json"])
        originals = {path: path.read_bytes() for path in (manifest_path, results_path)}
        command = ["glyph-replay", "--discovery", str(self.discovery), "--holdout", str(self.holdout),
                   "--blind-id", self.ref["blind_id"], "--variant", self.ref["variant"], "--roi-id", self.ref["roi_id"]]
        cases = ((manifest_path, {"outputs": []}, "manifest has invalid output metadata"),
                 (results_path, {"review_state": None}, "invalid review state"),
                 (results_path, {"results": ["PRIVATE malformed row"]}, "invalid candidate records"))
        for path, replacements, expected in cases:
            with self.subTest(expected=expected):
                try:
                    data = load_json(path)
                    data.update(replacements)
                    write_json(path, data)
                    output, errors = io.StringIO(), io.StringIO()
                    with redirect_stdout(output), redirect_stderr(errors):
                        self.assertEqual(main(command), 2)
                    self.assertEqual(output.getvalue(), "")
                    self.assertIn(expected, errors.getvalue())
                    self.assertNotIn("PRIVATE", errors.getvalue())
                    self.assertNotIn("Traceback", errors.getvalue())
                finally:
                    path.write_bytes(originals[path])

    def test_abstention_reuse_and_sealed_inputs_fail_or_count_explicitly(self):
        with self.assertRaisesRegex(ValueError, "different experiment"):
            glyph_replay(self.discovery, self.discovery, **self.ref)
        manifest_path = self.holdout / "manifest.json"
        results = Path(app_api.load_latest_report(self.holdout)["local_paths"]["results_json"])
        before_manifest, before_results = manifest_path.read_bytes(), results.read_bytes()
        try:
            manifest = load_json(manifest_path)
            manifest["outputs"]["review_state"] = "blinded"
            write_json(manifest_path, manifest)
            with self.assertRaisesRegex(ValueError, "unblind"):
                glyph_replay(self.discovery, self.holdout, **self.ref)
            manifest_path.write_bytes(before_manifest)
            saved = load_json(results)
            source = load_json(Path(app_api.load_latest_report(self.discovery)["local_paths"]["results_json"]))
            for row in saved["results"]:
                if row["unblinded_label"] == "laser":
                    row["source_sha256"] = next(r["source_sha256"] for r in source["results"] if r["unblinded_label"] == "laser")
            write_json(results, saved)
            with self.assertRaisesRegex(ValueError, "share a recording or an exact frame"):
                glyph_replay(self.discovery, self.holdout, **self.ref)
            results.write_bytes(before_results)
            saved = load_json(results)
            laser_hash = next(row["source_sha256"] for row in saved["results"] if row["unblinded_label"] == "laser")
            for row in saved["results"]:
                if row["unblinded_label"] == "matched_control":
                    row["source_sha256"] = laser_hash
            write_json(results, saved)
            with self.assertRaisesRegex(ValueError, "holdout laser and matched control reuse"):
                glyph_replay(self.discovery, self.holdout, **self.ref)
            results.write_bytes(before_results)
            saved = load_json(results)
            for row in saved["results"]:
                if row["unblinded_label"] == "matched_control":
                    for roi in row["candidate_rois"]:
                        roi["processed_crop_path"] = "../outside.png"
            write_json(results, saved)
            report, _ = glyph_replay(self.discovery, self.holdout, **self.ref)
            control = report["groups"]["declared_matched_control"]
            self.assertGreater(control["unavailable_crops"], 0)
            self.assertEqual(control["measured_crops"], 0)
            self.assertEqual(control["frames_with_measured_crops"], 0)
            self.assertEqual(control["frames_with_only_unavailable_crops"], 1)
            self.assertEqual(control["frames_without_candidates"], 0)

            for row in saved["results"]:
                if row["unblinded_label"] == "matched_control":
                    row["candidate_rois"] = []
            write_json(results, saved)
            report, _ = glyph_replay(self.discovery, self.holdout, **self.ref)
            control = report["groups"]["declared_matched_control"]
            self.assertEqual(control["frames_with_measured_crops"], 0)
            self.assertEqual(control["frames_with_only_unavailable_crops"], 0)
            self.assertEqual(control["frames_without_candidates"], 1)
        finally:
            results.write_bytes(before_results)
            manifest_path.write_bytes(before_manifest)

    def test_preview_languages_translate_the_gallery_without_changing_evidence(self):
        report, previews = glyph_replay(self.discovery, self.holdout, with_previews=True, **self.ref)
        before = json.dumps(report, sort_keys=True)
        parent = QWidget()
        self.addCleanup(parent.close)
        for code, source, close in (
            ("es", "Fuente de verificación", "Cerrar"),
            ("fr", "Source de vérification", "Fermer"),
            ("pt", "Fonte de verificação", "Fechar"),
            ("ar", "مصدر عينة التحقق", "إغلاق"),
            ("unsupported", "Holdout source", "Close"),
        ):
            with self.subTest(code=code):
                parent.language = code
                dialog = GlyphReplayDialog(report, previews, parent)
                self.addCleanup(dialog.close)
                self.assertEqual(dialog.close_button.text(), close)
                self.assertEqual(dialog.table.horizontalHeaderItem(0).text(), source)
                expected = Qt.RightToLeft if code == "ar" else Qt.LeftToRight
                self.assertEqual(dialog.layoutDirection(), expected)
                value = next(candidate["foreground_iou"] for row in report["groups"].values() for candidate in row["closest"])
                self.assertEqual(dialog.table.item(0, 4).text(), f"{value:.3f}")
                self.assertEqual(dialog.table.currentRow(), 0)
                self.assertTrue(all(label.accessibleName() and label.pixmap() and not label.pixmap().isNull()
                                    for label in dialog.preview_labels))
        self.assertEqual(json.dumps(report, sort_keys=True), before)

    def test_desktop_button_opens_gallery_with_separate_labels_and_thumbnails(self):
        window = LabDashboardWindow(preferences={"brand_font_variant": "system", "recent_experiments": []})
        self.addCleanup(window.close)
        window.experiment_dir = self.discovery
        window.latest_report = app_api.load_latest_report(self.discovery)
        window._populate_report(window.latest_report)
        self.assertTrue(window.glyph_replay_button.isEnabled())
        shown = []

        def exercise_worker(label, task, success):
            result = task()
            self.assertTrue(result[1]["discovery"][0])
            self.assertTrue(result[1]["discovery"][1])
            success(result)

        def inspect_dialog(dialog):
            self.assertIsInstance(dialog, GlyphReplayDialog)
            self.assertEqual(dialog.table.accessibleName(), "Holdout crop results")
            self.assertEqual(len(dialog.preview_labels), 4)
            self.assertEqual(len({label.accessibleName() for label in dialog.preview_labels}), 4)
            self.assertNotIn(dialog.close_button, dialog.scroller.findChildren(type(dialog.close_button)))
            values = [dialog.table.item(row, 0).text() for row in range(dialog.table.rowCount())]
            self.assertIn("Laser (declared)", values)
            self.assertIn("Matched control (declared)", values)
            self.assertIn("Matched control (declared): 1/1 frames measured", dialog.coverage_summary.text())
            self.assertIn("Generated null: no frames at the selected preprocessing settings.", dialog.coverage_summary.text())
            shown.extend(values)
            return 0

        label = " / ".join(self.ref[k] for k in ("blind_id", "variant", "roi_id"))
        with (
            patch.object(QInputDialog, "getItem", return_value=(label, True)),
            patch.object(QFileDialog, "getExistingDirectory", return_value=str(self.holdout)),
            patch.object(window, "_run_worker", side_effect=exercise_worker),
            patch.object(GlyphReplayDialog, "exec_", new=inspect_dialog),
        ):
            window.glyph_replay_button.click()
        self.assertTrue(shown)

        path = self.root / "desktop-glyph-selection.json"
        with (
            patch.object(QInputDialog, "getItem", return_value=(label, True)),
            patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "JSON")),
            patch.object(window, "_run_worker", side_effect=lambda _, task, complete: complete(task())),
        ):
            window.glyph_selection_button.click()
        self.assertTrue(path.exists())

        with (
            patch.object(QInputDialog, "getItem", return_value=("Use a saved Glyph Replay selection…", True)),
            patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "JSON")),
            patch.object(QFileDialog, "getExistingDirectory", return_value=str(self.holdout)),
            patch.object(window, "_run_worker", side_effect=exercise_worker),
            patch.object(GlyphReplayDialog, "exec_", new=inspect_dialog),
        ):
            window.glyph_replay_button.click()
        self.assertGreater(len(shown), 2)
        window.latest_report["review_state"]["unblinded"] = False
        window._populate_report(window.latest_report)
        self.assertFalse(window.glyph_replay_button.isEnabled())
        self.assertFalse(window.glyph_selection_button.isEnabled())
