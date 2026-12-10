"""Generate two local video controls with known ground truth (no source media)."""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

SEED = 472
FPS = 8
SIZE = (640, 360)
FRAME_COUNT = 24
TEXT_WINDOW = range(8, 16)
TEXT = "TEST 472"


def generate(output: Path) -> dict:
    # Require a new destination so a QA run can never replace existing media.
    output.mkdir(parents=True, exist_ok=False)
    paths = [output / name for name in ("known-text.avi", "no-text-speckle.avi")]
    writers = []
    try:
        for path in paths:
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, SIZE)
            writers.append(writer)
            if not writer.isOpened():
                raise RuntimeError("This OpenCV build cannot encode the MJPG controls.")
        rng = np.random.default_rng(SEED)
        width, height = SIZE
        for index in range(FRAME_COUNT):
            gray = rng.integers(0, 95, (height, width), dtype=np.uint8)
            gray = cv2.GaussianBlur(gray, (3, 3), 0)
            blank = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
            positive = blank.copy()
            if index in TEXT_WINDOW:
                cv2.putText(positive, TEXT, (80, 205), cv2.FONT_HERSHEY_SIMPLEX,
                            2.3, (245, 245, 245), 4, cv2.LINE_AA)
            writers[0].write(positive)
            writers[1].write(blank)
    finally:
        for writer in writers:
            writer.release()

    if any(not path.is_file() or path.stat().st_size == 0 for path in paths):
        raise RuntimeError("One or more synthetic clips were not written.")
    manifest = {
        "schema_version": 1,
        "synthetic": True,
        "seed": SEED,
        "fps": FPS,
        "frame_count": FRAME_COUNT,
        "size_px": list(SIZE),
        "clips": [
            {"file": paths[0].name, "text": TEXT, "text_frames_zero_based": list(TEXT_WINDOW)},
            {"file": paths[1].name, "text": None, "text_frames_zero_based": []},
        ],
        "note": "A probe for the review workflow and false positives, not a measure of accuracy on real footage.",
    }
    (output / "ground-truth.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
