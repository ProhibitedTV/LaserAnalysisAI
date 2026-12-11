"""Local, label-free shape replay across two explicitly unblinded saved runs."""
from __future__ import annotations

import hashlib
import io
import json
import re
from pathlib import Path
from typing import Any

from .artifacts import checked_image_artifact, load_json
from .capture_inference import sample_class
from .font_ocr import _normalise_glyph, _source_mask
from .manifest import latest_run_dir

METHOD = "glyph-replay-mask-iou-v1"
SELECTION_SCHEMA = "laserlab-glyph-replay-selection-v1"
GROUPS = ("empirical_laser", "declared_matched_control", "generated_null")
MAX_CROPS = 5000
GALLERY_LIMIT = 6
LIMIT = (
    "Exploratory shape similarity only. No OCR labels, identification threshold, p-value, or replication "
    "claim. Multiple candidates from one recording are not independent trials. Hash checks detect exact "
    "reuse, not re-encoded or related footage."
)


def _hash(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _load_run(experiment: Path) -> tuple[Path, dict[str, Any]]:
    manifest_path = (experiment / "manifest.json").resolve()
    if not manifest_path.is_relative_to(experiment):
        raise ValueError("Saved experiment manifest must remain inside its local folder.")
    manifest = load_json(manifest_path)
    outputs = manifest.get("outputs", {}) if isinstance(manifest, dict) else None
    if not isinstance(outputs, dict):
        raise ValueError("The saved experiment manifest has invalid output metadata. Reopen the correct experiment.")
    if outputs.get("review_state") == "blinded":
        raise ValueError("Explicitly unblind both saved runs before Glyph Replay.")
    folder = latest_run_dir(experiment, manifest)
    artifact = (folder / "results.json").resolve()
    if artifact.parent != folder:
        raise ValueError("Saved run results must remain inside the run folder.")
    saved = load_json(artifact)
    review = saved.get("review_state", {}) if isinstance(saved, dict) else None
    if not isinstance(review, dict):
        raise ValueError("The saved Glyph Replay run has an invalid review state. Restore it or choose a different run.")
    if review.get("unblinded") is not True:
        raise ValueError("Explicitly unblind both saved runs before Glyph Replay.")
    if saved.get("run_id") != folder.name or not isinstance(saved.get("results"), list):
        raise ValueError("Saved run results do not match the selected run.")
    for row in saved["results"]:
        roi_rows = row.get("candidate_rois", []) if isinstance(row, dict) else None
        if not isinstance(roi_rows, list) or any(not isinstance(roi, dict) for roi in roi_rows):
            raise ValueError("The saved Glyph Replay run has invalid candidate records. Restore it or choose a different run.")
    return folder, saved


def _sources(rows: list[dict[str, Any]]) -> tuple[set[str], set[str]]:
    captures, frames = set(), set()
    for row in rows:
        if sample_class(row) not in GROUPS[:2]:
            continue
        capture, frame = row.get("capture_source_sha256"), row.get("source_sha256")
        if not _hash(capture) or not _hash(frame):
            raise ValueError("Laser and matched-control rows need saved capture and frame hashes.")
        captures.add(capture)
        frames.add(frame)
    return captures, frames


def _crop(experiment: Path, folder: Path, input_path: Any):
    from PIL import Image

    try:
        path = checked_image_artifact(experiment, folder / "candidates", input_path)
        if path is None or path.suffix.lower() != ".png" or path.stat().st_size > 4 * 1024 * 1024:
            return None
        with Image.open(path, formats=["PNG"]) as src:
            if min(src.size) < 8 or max(src.size) > 1024:
                return None
            return src.convert("L")
    except (OSError, ValueError, RuntimeError, Image.DecompressionBombError):
        return None


def _mask(image):
    import numpy as np

    foreground = _source_mask(np.asarray(image)) if image is not None else None
    if foreground is None:
        return None
    mask = _normalise_glyph(foreground) > 127
    return mask if mask.any() else None


def _thumbnail(image) -> bytes | None:
    if image is None:
        return None
    copy = image.copy()
    copy.thumbnail((300, 240))
    buffer = io.BytesIO()
    copy.save(buffer, format="PNG")
    return buffer.getvalue()


def discovery_choices(experiment: Path, run_id: str, limit: int = 300) -> list[tuple[str, str, str]]:
    """List saved laser crop IDs without ranking by OCR or detector scores."""
    _, saved = _load_run(Path(experiment).resolve())
    if saved["run_id"] != run_id:
        raise ValueError("The discovery run changed. Reopen Review before selecting a candidate.")
    choices = []
    for row in saved["results"]:
        if sample_class(row) != "empirical_laser":
            continue
        for roi in row.get("candidate_rois", []):
            key = (row.get("blind_id"), row.get("preprocessing_variant"), roi.get("id"))
            if roi.get("processed_crop_path") and all(isinstance(value, str) and value for value in key):
                choices.append(key)
                if len(choices) >= limit:
                    return choices
    return choices


def _select_shape(experiment: Path, folder: Path, saved: dict[str, Any],
                  blind_id: str, variant: str, roi_id: str):
    selected = [(row, roi) for row in saved["results"]
                if row.get("blind_id") == blind_id and row.get("preprocessing_variant") == variant
                and sample_class(row) == "empirical_laser"
                for roi in row.get("candidate_rois", []) if roi.get("id") == roi_id]
    if len(selected) != 1:
        raise ValueError("Choose one saved discovery laser crop using its blind ID, variant and ROI ID.")
    source, roi = selected[0]
    profile = source.get("preprocessing_hash")
    if not _hash(profile):
        raise ValueError("The discovery crop lacks a saved preprocessing fingerprint.")
    crop = _crop(experiment, folder, roi.get("processed_crop_path"))
    mask = _mask(crop)
    if mask is None:
        raise ValueError("This discovery crop has no usable isolated shape. Try a different saved candidate.")
    digest = hashlib.sha256(f"{crop.width}x{crop.height}:L:".encode() + crop.tobytes()).hexdigest()
    receipt = {"schema_version": SELECTION_SCHEMA, "method": METHOD, "discovery_run_id": saved["run_id"],
               "blind_id": blind_id, "preprocessing_variant": variant, "roi_id": roi_id,
               "preprocessing_fingerprint": profile, "processed_crop_pixel_sha256": digest}
    return roi, crop, mask, receipt


def save_discovery_selection(experiment: Path, output: Path, *, blind_id: str, variant: str, roi_id: str,
                             discovery_run_id: str | None = None) -> None:
    """Save an explicit local selection without ever reading a holdout."""
    experiment = Path(experiment).resolve()
    folder, saved = _load_run(experiment)
    if discovery_run_id is not None and saved["run_id"] != discovery_run_id:
        raise ValueError("The discovery run changed. Reopen Review and select its candidate again.")
    _, _, _, receipt = _select_shape(experiment, folder, saved, blind_id, variant, roi_id)
    with Path(output).open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2, sort_keys=True)
        handle.write("\n")


def read_discovery_selection(path: Path) -> dict[str, Any]:
    if path.stat().st_size > 16384:
        raise ValueError("Glyph Replay selection receipt is too large.")
    receipt = load_json(path)
    selection_ids(receipt)
    return receipt


def selection_ids(receipt: Any) -> tuple[str, str, str]:
    """Check format before extracting the three saved selection IDs."""
    if not isinstance(receipt, dict) or receipt.get("schema_version") != SELECTION_SCHEMA:
        raise ValueError("Expected a Glyph Replay selection receipt.")
    keys = ("blind_id", "preprocessing_variant", "roi_id")
    if any(not isinstance(receipt.get(key), str) or not receipt[key] for key in keys):
        raise ValueError("The Glyph Replay selection receipt has invalid candidate IDs.")
    return tuple(receipt[key] for key in keys)


def glyph_replay(
    discovery: Path, holdout: Path, *, blind_id: str, variant: str, roi_id: str,
    discovery_run_id: str | None = None, with_previews: bool = False,
    selection_receipt: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Scan same-variant saved candidate crops; return a path-free summary and local thumbnails."""
    import numpy as np

    discovery, holdout = Path(discovery).resolve(), Path(holdout).resolve()
    if discovery == holdout:
        raise ValueError("Choose a different experiment as the holdout, not a rerun in the same folder.")
    first_dir, first = _load_run(discovery)
    if discovery_run_id is not None and first["run_id"] != discovery_run_id:
        raise ValueError("The discovery run changed. Reopen Review and select its candidate again.")
    source_roi, target, reference, expected_receipt = _select_shape(discovery, first_dir, first, blind_id, variant, roi_id)
    if selection_receipt is not None and selection_receipt != expected_receipt:
        raise ValueError("The saved selection no longer matches the discovery run, crop, or matcher.")
    profile = expected_receipt["preprocessing_fingerprint"]
    second_dir, second = _load_run(holdout)
    if first["run_id"] == second["run_id"]:
        raise ValueError("Choose a separate saved holdout run, not a copy of the discovery run.")
    first_rows, second_rows = first["results"], second["results"]
    first_captures, first_frames = _sources(first_rows)
    second_captures, second_frames = _sources(second_rows)
    if first_captures & second_captures or first_frames & second_frames:
        raise ValueError("The saved runs share a recording or an exact frame. Choose a different holdout.")
    if not all(any(sample_class(row) == group for row in second_rows) for group in GROUPS[:2]):
        raise ValueError("The holdout needs declared laser and matched-control recordings.")
    laser_rows = [row for row in second_rows if sample_class(row) == "empirical_laser"]
    control_rows = [row for row in second_rows if sample_class(row) == "declared_matched_control"]
    laser_captures, laser_frames = _sources(laser_rows)
    control_captures, control_frames = _sources(control_rows)
    if laser_captures & control_captures or laser_frames & control_frames:
        raise ValueError("The holdout laser and matched control reuse a recording or an exact frame.")
    groups = {kind: {"frames": 0, "candidate_crops": 0, "measured_crops": 0,
                     "unavailable_crops": 0, "frames_without_candidates": 0,
                     "frames_with_measured_crops": 0, "frames_with_only_unavailable_crops": 0, "closest": []}
              for kind in GROUPS}
    matching_rows = [(sample_class(row), row) for row in second_rows
                     if row.get("preprocessing_variant") == variant and row.get("preprocessing_hash") == profile
                     and sample_class(row) in GROUPS]
    if not all(any(kind == group for kind, _ in matching_rows) for group in GROUPS[:2]):
        raise ValueError("Both holdout roles need the same saved preprocessing variant and profile as discovery.")
    planned = sum(len(row.get("candidate_rois", [])) for _, row in matching_rows)
    if planned > MAX_CROPS:
        raise ValueError(f"Glyph Replay supports at most {MAX_CROPS} saved crops per scan; use a shorter holdout.")
    seen = set()
    for kind, row in matching_rows:
        blind = row.get("blind_id")
        if not isinstance(blind, str) or blind in seen:
            raise ValueError("Holdout frames must have distinct saved blind IDs for the selected variant.")
        seen.add(blind)
        counts = groups[kind]
        counts["frames"] += 1
        rois = row.get("candidate_rois", [])
        if not rois:
            counts["frames_without_candidates"] += 1
            continue
        measured_before = counts["measured_crops"]
        for roi in rois:
            counts["candidate_crops"] += 1
            crop = _crop(holdout, second_dir, roi.get("processed_crop_path"))
            mask = _mask(crop)
            if mask is None:
                counts["unavailable_crops"] += 1
                continue
            counts["measured_crops"] += 1
            overlap = float(np.logical_and(reference, mask).sum() / np.logical_or(reference, mask).sum())
            ordinal = sum(g["candidate_crops"] for g in groups.values())
            entry = {"number": ordinal, "blind_id": str(blind), "roi_id": str(roi.get("id", "")),
                     "frame_index": row.get("frame_index") if type(row.get("frame_index")) is int else None,
                     "foreground_iou": round(overlap, 6)}
            ranked = counts["closest"]
            ranked.append((overlap, entry, roi, crop if with_previews else None))
            ranked.sort(key=lambda item: (-item[0], item[1]["number"]))
            del ranked[GALLERY_LIMIT:]
        if counts["measured_crops"] > measured_before:
            counts["frames_with_measured_crops"] += 1
        else:
            counts["frames_with_only_unavailable_crops"] += 1
    previews = {}
    if with_previews:
        previews["discovery"] = (
            _thumbnail(_crop(discovery, first_dir, source_roi.get("crop_path"))), _thumbnail(target),
        )
        previews["holdout"] = {}
    for counts in groups.values():
        ranked = counts["closest"]
        if with_previews:
            for _, entry, roi, measured_crop in ranked:
                previews["holdout"][entry["number"]] = (
                    _thumbnail(_crop(holdout, second_dir, roi.get("crop_path"))),
                    _thumbnail(measured_crop),
                )
        counts["closest"] = [entry for _, entry, _, _ in ranked]
    return {
        "method": METHOD, "status": "exploratory", "preprocessing_variant": variant,
        "verified_selection_receipt": selection_receipt is not None,
        "discovery": {"blind_id": blind_id, "roi_id": roi_id},
        "groups": groups, "limitations": LIMIT,
    }, previews
