"""Read the control clips through OpenCV and verify their matched frame window."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from laserlab.app_api import add_capture
from laserlab.capture_protocol import capture_protocol_summary
from laserlab.review_clips import FRAME_COUNT, TEXT, TEXT_WINDOW, generate


def frames(path: Path):
    capture = cv2.VideoCapture(str(path))
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                return
            yield frame
    finally:
        capture.release()


class ReviewClipTests(unittest.TestCase):
    def test_controls_are_decodable_and_differ_only_in_text_window(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "controls"
            manifest = generate(root)
            self.assertEqual(json.loads((root / "ground-truth.json").read_text()), manifest)
            self.assertEqual(manifest["clips"][0]["text"], TEXT)
            self.assertEqual(manifest["clips"][0]["text_frames_zero_based"], list(TEXT_WINDOW))
            self.assertEqual(manifest["clips"][1]["text_frames_zero_based"], [])
            positive = list(frames(root / "known-text.avi"))
            blank = list(frames(root / "no-text-speckle.avi"))
            self.assertEqual(len(positive), FRAME_COUNT)
            self.assertEqual(len(blank), FRAME_COUNT)
            for index, (a, b) in enumerate(zip(positive, blank)):
                with self.subTest(index=index):
                    self.assertEqual(a.shape, (360, 640, 3))
                    self.assertEqual(a.shape, b.shape)
                    if index in TEXT_WINDOW:
                        self.assertGreater(np.count_nonzero(a[..., 0] > 200), 100)
                        self.assertEqual(np.count_nonzero(b[..., 0] > 200), 0)
                    else:
                        np.testing.assert_array_equal(a, b)
            with self.assertRaises(FileExistsError):
                generate(root)


    def test_ingest_preserves_control_roles_and_timestamps(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "controls"
            experiment = Path(directory) / "scratch"
            manifest = generate(root)
            for clip, role in zip(manifest["clips"], ("synthetic_positive", "synthetic_negative")):
                record = add_capture(experiment, root / clip["file"], "video", role,
                                     all_frames=True, max_frames=FRAME_COUNT, deduplicate=False)
                capture = record["captures"][-1]
                saved = capture["frames"]
                self.assertEqual(len(saved), FRAME_COUNT)
                self.assertEqual([frame["frame_index"] for frame in saved], list(range(FRAME_COUNT)))
                self.assertEqual([saved[i]["timestamp_ms"] for i in (0, 8, 15, 23)], [0, 1000, 1875, 2875])
                self.assertEqual(capture["label"], role)
                self.assertEqual(capture["metadata"]["footage_class"], "calibration_fixture")
                self.assertEqual(
                    [(warning["code"], warning["severity"]) for warning in capture["provenance_warnings"]],
                    [("fixture_or_non_primary_footage", "info")],
                )
            summary = capture_protocol_summary(record["captures"])
            self.assertFalse(summary["primary_wall_projection"])
            self.assertTrue(summary["fixture_only"])

    def test_explicit_primary_class_cannot_make_a_synthetic_control_empirical(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "controls"
            generate(root)
            manifest = add_capture(
                Path(directory) / "scratch", root / "no-text-speckle.avi", "video", "synthetic_negative",
                max_frames=1, capture_metadata={"footage_class": "primary_wall_projection"},
            )
            self.assertEqual(manifest["captures"][0]["metadata"]["footage_class"], "calibration_fixture")
            manifest = add_capture(
                Path(directory) / "scratch", root / "known-text.avi", "video", "laser",
                max_frames=1, capture_metadata={"footage_class": "primary_wall_projection"},
            )
            capture = manifest["captures"][-1]
            self.assertEqual(capture["metadata"]["footage_class"], "primary_wall_projection")
            self.assertIn("laser_safety_not_acknowledged", {warning["code"] for warning in capture["provenance_warnings"]})
