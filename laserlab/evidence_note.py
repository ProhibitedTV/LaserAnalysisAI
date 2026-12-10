"""Small, path-free candidate receipts for explicitly unblinded reviews."""
from __future__ import annotations

import re
from typing import Any

from .manifest import BASELINE_PROFILE, WIDE_PROFILE

_PROFILES = (BASELINE_PROFILE, WIDE_PROFILE)
_VARIANTS = {variant["name"] for profile in _PROFILES for variant in profile["variants"]}
_BOX_KEYS = ("x", "y", "width", "height")


def explicitly_unblinded(report: dict[str, Any]) -> bool:
    state = report.get("review_state")
    return isinstance(state, dict) and state.get("unblinded") is True


def _uint(value: Any) -> bool:
    return type(value) is int and 0 <= value <= 2**53 - 1


def frame_time_label(candidate: dict[str, Any]) -> str:
    value = candidate.get("timestamp_ms")
    if not _uint(value):
        return "not recorded"
    seconds, millis = divmod(value, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


def _box_label(box: Any) -> str | None:
    if not isinstance(box, dict) or not all(_uint(box.get(key)) for key in _BOX_KEYS):
        return None
    if box["width"] == 0 or box["height"] == 0:
        return None
    return ", ".join(f"{key}={box[key]}" for key in _BOX_KEYS)


def _token(value: Any, pattern: str) -> bool:
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def candidate_evidence_note(report: dict[str, Any], candidate: dict[str, Any]) -> str:
    """Render only enumerated metadata; never copy OCR text, filenames or notes."""
    if not explicitly_unblinded(report):
        raise ValueError("The candidate's source is still sealed.")
    lines = ["LaserLab candidate evidence (metadata only)"]
    blind_id = candidate.get("blind_id")
    if _token(blind_id, r"B[0-9]{6,12}"):
        lines.append(f"Candidate (within this run): {blind_id}")
    version = report.get("laserlab_version")
    if _token(version, r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}"):
        lines.append(f"Analysis version: {version}")
    frame = candidate.get("frame_index")
    lines.append(f"Frame index (zero-based): {frame if _uint(frame) else 'not recorded'}")
    lines.append(f"Source time (estimated): {frame_time_label(candidate)}")
    profile = report.get("profile")
    if profile in ("baseline", "wide"):
        lines.append(f"Preprocessing profile: {profile}")
    variant = candidate.get("preprocessing_variant")
    if isinstance(variant, str) and variant in _VARIANTS:
        lines.append(f"Preprocessing variant: {variant}")
    config = report.get("analysis_configuration")
    if isinstance(config, dict):
        fingerprint = config.get("preprocessing_profile_sha256")
        if _token(fingerprint, r"[0-9a-f]{64}"):
            lines.append(f"Preprocessing profile SHA-256: {fingerprint}")
        analysis_box = _box_label(config.get("roi"))
        if analysis_box:
            lines.append(f"Run ROI (pixels; source frame): {analysis_box}")
    rois = candidate.get("candidate_rois")
    if isinstance(rois, list) and rois and isinstance(rois[0], dict):
        box = _box_label(rois[0].get("bbox"))
        if box:
            lines.append(f"First candidate crop (pixels; relative to the analyzed image): {box}")
    lines.append("OCR output is a machine suggestion, not proof that text was present.")
    return "\n".join(lines)
