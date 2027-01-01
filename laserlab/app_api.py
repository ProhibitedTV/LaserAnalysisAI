"""GUI-safe facade over the LaserLab engine."""

from __future__ import annotations

import csv
import shutil
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .artifacts import load_json, relative_to, write_json
from .bundle import export_review_bundle as _export_review_bundle
from .ingest import init_experiment
from .manifest import latest_run_dir, load_manifest, load_or_create_manifest, write_manifest
from .pipeline import run_experiment, unblind_latest_run as _unblind_latest_run
from .protocols import describe_protocol, list_protocol_presets as _list_protocol_presets
from .report import build_report, PAIR_QUALITY_REPORT_VERSION
from .report import recorded_analysis_build, write_html_report
from .capture_inference import STATISTICS_VERSION
from .metric_validity import METRIC_VALIDITY_VERSION
from .capture_protocol import normalize_study_context
from .community_data import (
    export_symbol_transcriptions_csv as _export_symbol_transcriptions_csv,
    load_external_references,
    load_symbol_transcriptions,
)
from .psychophysics import load_trial_file


def create_experiment(experiment_dir: Path) -> dict[str, Any]:
    """Create or open an experiment manifest."""
    # The manifest loader persists new experiments and necessary upgrades.
    # Opening an already current manifest should not require another write.
    return load_or_create_manifest(Path(experiment_dir))


@contextmanager
def _new_practice_experiment(experiment_base: Path):
    base = Path(experiment_base).expanduser().resolve()
    base.parent.mkdir(parents=True, exist_ok=True)
    # Reserve a unique sibling; never use or remove an existing experiment.
    experiment_dir = Path(tempfile.mkdtemp(prefix=base.name + "-", dir=base.parent))
    try:
        manifest = create_experiment(experiment_dir)
        manifest["experiment_purpose"] = "demo"
        write_manifest(experiment_dir, manifest)
        yield experiment_dir
    except Exception:
        cleanup_target = experiment_dir.resolve()
        if cleanup_target != experiment_dir or cleanup_target.parent != base.parent:
            raise RuntimeError("Practice folder location changed; it was left untouched for review.")
        shutil.rmtree(cleanup_target)
        raise


def run_bundled_demo(experiment_base: Path, max_frames: int = 8, protocol: str = "anomaly") -> dict[str, Any]:
    """Run practice fixtures in a fresh folder without changing any existing experiment."""
    from .fixtures import fixture_metadata
    from .runtime import resource_path

    with _new_practice_experiment(experiment_base) as experiment_dir:
        for fixture_id, filename, role in (
            ("commons-young-double-slit", "commons-young-double-slit.ogv", "laser"),
            ("commons-double-slit-experiment", "commons-double-slit-experiment.webm", "control"),
        ):
            add_capture(
                experiment_dir, resource_path("sample_media", filename), "video", role,
                all_frames=True, max_frames=max_frames,
                capture_metadata=fixture_metadata(fixture_id),
            )
        preset = next(item for item in list_protocol_presets() if item["id"] == protocol)
        run = run_analysis(
            experiment_dir, profile=preset["profile"], protocol=protocol,
            primary_metric=preset["primary_metric"], control_generation="standard", blind_seed=20260710,
        )
        return {"experiment_dir": str(experiment_dir), "run": run}


def run_review_controls(experiment_base: Path) -> dict[str, Any]:
    """Practice OCR review on known text and blank speckle, entirely offline."""
    from . import review_clips
    from .protocols import get_protocol_preset

    with _new_practice_experiment(experiment_base) as experiment_dir:
        manifest = load_manifest(experiment_dir)
        manifest["practice_kind"] = "matched_ocr_controls"
        write_manifest(experiment_dir, manifest)
        # Persist the generated inputs for later replay, but avoid storing the
        # filename-to-answer mapping in the folder used for blinded review.
        media = experiment_dir / "practice-inputs"
        media.mkdir()
        with tempfile.TemporaryDirectory(prefix="laserlab-control-input-") as temporary:
            clips = Path(temporary) / "clips"
            review_clips.generate(clips)
            for filename, role in (
                ("known-text.avi", "synthetic_positive"),
                ("no-text-speckle.avi", "synthetic_negative"),
            ):
                source = media / f"clip-{uuid.uuid4().hex}.avi"
                shutil.copyfile(clips / filename, source)
                add_capture(
                    experiment_dir, source, "video", role,
                    frame_interval=review_clips.FPS,
                    max_frames=3, deduplicate=False,
                    capture_metadata={"footage_class": "calibration_fixture"},
                )
        preset = get_protocol_preset("ocr")
        run = run_analysis(
            experiment_dir, profile=preset["profile"], protocol="ocr",
            primary_metric=preset["primary_metric"], control_generation="none",
        )
        return {"experiment_dir": str(experiment_dir), "run": run}


def load_review_control_pair(experiment_dir: Path, *, expected_run_id: str | None = None) -> list[dict[str, Any]]:
    """Read the same time and processing variant from both unblinded practice clips."""
    experiment_dir = Path(experiment_dir).resolve()
    if (experiment_dir / "manifest.json").is_symlink():
        return []
    manifest = load_manifest(experiment_dir)
    if (manifest.get("experiment_purpose") != "demo"
            or manifest.get("practice_kind") != "matched_ocr_controls"
            or not isinstance(manifest.get("outputs"), dict)
            or manifest.get("outputs", {}).get("review_state") != "unblinded"):
        return []
    run_dir = latest_run_dir(experiment_dir, manifest)
    results = run_dir / "results.json"
    if results.is_symlink() or (expected_run_id is not None and expected_run_id != run_dir.name):
        return []
    run = load_json(results)
    if (not isinstance(run, dict) or run.get("run_id") != run_dir.name
            or not manifest.get("experiment_id") or run.get("experiment_id") != manifest["experiment_id"]
            or not isinstance(run.get("review_state"), dict) or run["review_state"].get("unblinded") is not True
            or not isinstance(run.get("results"), list)):
        return []
    roles = ("synthetic_positive", "synthetic_negative")
    matched: dict[str, dict[str, dict[str, Any]]] = {role: {} for role in roles}
    for frame in run["results"]:
        if not isinstance(frame, dict):
            return []
        role = frame.get("unblinded_label")
        variant = frame.get("preprocessing_variant")
        if isinstance(role, str) and role in matched and frame.get("timestamp_ms") == 1000 and isinstance(variant, str):
            if variant in matched[role]:
                return []
            matched[role][variant] = frame
    common = set(matched[roles[0]]) & set(matched[roles[1]])
    if not common:
        return []
    variant = "grayscale" if "grayscale" in common else min(common)
    pair = [matched[role][variant] for role in roles]
    if not pair[0].get("preprocessing_hash") or pair[0]["preprocessing_hash"] != pair[1].get("preprocessing_hash"):
        return []
    return pair


def record_replication_plan(experiment_dir: Path, hypothesis_token: str, independent_acquisition: bool,
                            protocol: str | None = None, primary_metric: str | None = None) -> dict[str, Any]:
    from .replication import record_replication_plan as record_plan
    return record_plan(Path(experiment_dir), hypothesis_token, independent_acquisition, protocol, primary_metric)


def compare_sessions(experiment_dirs: list[Path]) -> dict[str, Any]:
    from .replication import compare_sessions as compare
    return compare([Path(directory) for directory in experiment_dirs])


def prepare_research_exchange(experiment_dir: Path, *, include_source_hashes: bool = False,
                              reference: dict[str, Any] | None = None) -> dict[str, Any]:
    from .research_exchange import prepare_exchange
    return prepare_exchange(Path(experiment_dir), include_source_hashes=include_source_hashes, reference=reference)


def export_research_exchange(experiment_dir: Path, output_path: Path, *, expected_snapshot: str,
                             privacy_acknowledged: bool = False, include_source_hashes: bool = False,
                             reference: dict[str, Any] | None = None) -> Path:
    from .research_exchange import export_exchange
    return export_exchange(Path(experiment_dir), Path(output_path), expected_snapshot=expected_snapshot,
                           privacy_acknowledged=privacy_acknowledged, include_source_hashes=include_source_hashes,
                           reference=reference)


def export_session_comparison(experiment_dirs: list[Path], output_path: Path, *, privacy_acknowledged: bool = False,
                              expected_snapshot: str | None = None) -> Path:
    from .replication import export_comparison
    return export_comparison(experiment_dirs, Path(output_path), privacy_acknowledged=privacy_acknowledged,
                             expected_snapshot=expected_snapshot)


def add_capture(
    experiment_dir: Path,
    source: Path,
    kind: str,
    label: str,
    all_frames: bool = False,
    frame_interval: int | None = None,
    max_frames: int | None = None,
    capture_metadata: dict[str, Any] | None = None,
    sampling_profile: str = "baseline",
    sampling_mode: str | None = None,
    deduplicate: bool = True,
    scene_change_threshold: float | None = None,
) -> dict[str, Any]:
    """Ingest a video or image set into an experiment."""
    return init_experiment(
        source=Path(source),
        kind=kind,
        label=label,
        experiment_dir=Path(experiment_dir),
        frame_interval=1 if all_frames else frame_interval,
        max_frames=max_frames,
        capture_metadata=capture_metadata,
        sampling_profile=sampling_profile,
        sampling_mode=("capped_all_frames" if max_frames is not None else "all_frames") if all_frames else sampling_mode,
        deduplicate=deduplicate,
        scene_change_threshold=scene_change_threshold,
    )


def assess_pair_quality(experiment_dir: Path) -> dict[str, Any]:
    """Read-only, bounded setup check; never open sealed source mappings."""
    from .pair_quality import assess_experiment

    experiment_dir = Path(experiment_dir)
    manifest = load_manifest(experiment_dir)
    _require_editable_manifest(manifest, "checking source-specific pair quality")
    return assess_experiment(experiment_dir, manifest)


def run_analysis(
    experiment_dir: Path,
    profile: str = "baseline",
    blind_seed: int = 1,
    protocol: str | None = None,
    roi: dict[str, int] | None = None,
    primary_metric: str | None = None,
    preprocessing_intensity: str | None = None,
    control_generation: str | None = None,
) -> dict[str, Any]:
    """Run the blinded analysis pipeline and return the run record."""
    return run_experiment(
        Path(experiment_dir),
        profile_name=profile,
        blind_seed=blind_seed,
        protocol=protocol,
        roi=roi,
        primary_metric=primary_metric,
        preprocessing_intensity=preprocessing_intensity,
        control_generation=control_generation,
    )


def list_protocol_presets() -> list[dict[str, Any]]:
    return _list_protocol_presets()


def describe_protocol_preset(protocol_id: str) -> str:
    return describe_protocol(protocol_id)


def update_analysis_plan(
    experiment_dir: Path,
    protocol: str,
    primary_metric: str,
    preprocessing_intensity: str,
    control_generation: str,
    frame_sampling_mode: str = "interval",
    roi: dict[str, int] | None = None,
) -> dict[str, Any]:
    manifest = load_or_create_manifest(Path(experiment_dir))
    if manifest.get("outputs", {}).get("review_state") == "blinded":
        raise ValueError("The latest review is still blinded. Explicitly unblind it before changing the plan.")
    manifest["protocol"] = protocol
    manifest.setdefault("analysis_plan", {}).update(
        {
            "protocol": protocol,
            "primary_metric": primary_metric,
            "preprocessing_intensity": preprocessing_intensity,
            "control_generation": control_generation,
            "frame_sampling_mode": frame_sampling_mode,
            "roi": roi,
        }
    )
    write_manifest(Path(experiment_dir), manifest)
    return manifest


def update_study_context(experiment_dir: Path, context: dict[str, Any]) -> dict[str, Any]:
    """Store optional subjective context separately from detector evidence."""
    experiment_dir = Path(experiment_dir)
    manifest = load_or_create_manifest(experiment_dir)
    if manifest.get("outputs", {}).get("review_state") == "blinded":
        raise ValueError("The latest review is still blinded. Explicitly unblind it before changing study context.")
    normalized = normalize_study_context(context)
    manifest["study_context"] = normalized
    if normalized["mode"] == "footage_only":
        manifest["subjective_reports"] = []
    else:
        manifest["subjective_reports"] = [
            {
                "pseudonymous_session_id": normalized.get("pseudonymous_session_id"),
                "observation_context": normalized["mode"],
                "perception_notes": normalized.get("perception_notes", ""),
                "confidence": normalized.get("confidence"),
                "privacy_acknowledged": normalized.get("privacy_acknowledged", False),
                "ethics_review_reference": normalized.get("ethics_review_reference"),
                "evidence_role": "context_only",
            }
        ]
    write_manifest(experiment_dir, manifest)
    return manifest


def import_psychophysics_trials(experiment_dir: Path, source_path: Path) -> dict[str, Any]:
    """Attach a local, pre-declared yes/no trial set as sealed psychophysics evidence."""

    experiment_dir = Path(experiment_dir)
    manifest = load_or_create_manifest(experiment_dir)
    _require_editable_manifest(manifest, "importing psychophysics trials")
    payload = load_trial_file(Path(source_path))
    manifest["psychophysics_trials"] = payload
    manifest["psychophysics_analysis"] = payload["analysis"]
    write_manifest(experiment_dir, manifest)
    return payload


def import_external_dataset_reference(
    experiment_dir: Path,
    source_path: Path,
    *,
    privacy_status: str = "not_reviewed",
    redaction_status: str = "not_reviewed",
) -> dict[str, Any]:
    """Import allow-listed context from a user-supplied local JSON or CSV file."""

    experiment_dir = Path(experiment_dir)
    manifest = load_or_create_manifest(experiment_dir)
    _require_editable_manifest(manifest, "importing external community metadata")
    payload = load_external_references(
        Path(source_path),
        privacy_status=privacy_status,
        redaction_status=redaction_status,
    )
    references = [
        record
        for record in manifest.get("external_dataset_references", [])
        if record.get("source_sha256") != payload["source_sha256"]
    ]
    references.append(payload)
    manifest["external_dataset_references"] = references
    write_manifest(experiment_dir, manifest)
    return payload



def link_veilbreak_reference(
    experiment_dir: Path,
    public_record: dict[str, Any],
) -> dict[str, Any]:
    """Attach a selected public Veilbreak protocol/experiment as context only.

    No network is accessed here: the caller must explicitly browse the public
    catalog first. Neither measurements nor user footage are sent externally.
    """
    from .veilbreak_bridge import linked_record

    experiment_dir = Path(experiment_dir)
    manifest = load_or_create_manifest(experiment_dir)
    _require_editable_manifest(manifest, "linking a Veilbreak reference")
    reference = linked_record(public_record)
    existing = [
        item for item in manifest.get("external_dataset_references", [])
        if not (
            item.get("source") == "veilbreak"
            and item.get("record_type") == reference["record_type"]
            and item.get("record_id") == reference["record_id"]
        )
    ]
    existing.append(reference)
    manifest["external_dataset_references"] = existing
    write_manifest(experiment_dir, manifest)
    return reference


def import_symbol_transcriptions(
    experiment_dir: Path,
    source_path: Path,
    *,
    privacy_status: str = "not_reviewed",
    redaction_status: str = "not_reviewed",
) -> dict[str, Any]:
    """Import pseudonymous symbol transcriptions as context-only records."""

    experiment_dir = Path(experiment_dir)
    manifest = load_or_create_manifest(experiment_dir)
    _require_editable_manifest(manifest, "importing symbol transcriptions")
    payload = load_symbol_transcriptions(
        Path(source_path),
        privacy_status=privacy_status,
        redaction_status=redaction_status,
    )
    manifest["symbol_transcriptions"] = payload
    write_manifest(experiment_dir, manifest)
    return payload


def export_symbol_transcriptions_csv(
    experiment_dir: Path,
    output_path: Path,
    *,
    privacy_acknowledged: bool = False,
) -> Path:
    """Export attached transcriptions after an explicit privacy acknowledgement."""

    if not privacy_acknowledged:
        raise ValueError("Review pseudonymous IDs and privacy risk before exporting transcriptions.")
    manifest = load_manifest(Path(experiment_dir))
    payload = manifest.get("symbol_transcriptions")
    if not payload or not payload.get("records"):
        raise ValueError("No symbol transcriptions are attached to this experiment.")
    return _export_symbol_transcriptions_csv(payload, Path(output_path))


def _require_editable_manifest(manifest: dict[str, Any], action: str) -> None:
    if manifest.get("outputs", {}).get("review_state") == "blinded":
        raise ValueError(f"Explicitly unblind the latest review before {action}.")


def estimate_run(
    experiment_dir: Path,
    profile: str = "baseline",
    protocol: str | None = None,
    control_generation: str | None = None,
) -> dict[str, Any]:
    manifest = load_or_create_manifest(Path(experiment_dir))
    profile_record = manifest.get("preprocessing_profiles", {}).get(profile, {})
    variants = len(profile_record.get("variants", [])) or 1
    source_frames = sum(len(capture.get("frames", [])) for capture in manifest.get("captures", []))
    control_generation = control_generation or manifest.get("analysis_plan", {}).get("control_generation", "standard")
    controls_per_laser = {"none": 0, "standard": 3, "strict": 5}.get(control_generation, 3)
    generated_controls = sum(
        len(capture.get("frames", [])) * controls_per_laser
        for capture in manifest.get("captures", [])
        if capture.get("label") == "laser"
    )
    synthetic = 1
    sample_count = source_frames + generated_controls + synthetic
    detector_records = sample_count * variants
    return {
        "protocol": protocol or manifest.get("protocol", "anomaly"),
        "profile": profile,
        "control_generation": control_generation,
        "sample_count": sample_count,
        "preprocessing_variants": variants,
        "detector_records": detector_records,
        "runtime_label": "short" if detector_records < 250 else "medium" if detector_records < 2000 else "long",
    }


def preview_source_frames(source: Path, kind: str, output_dir: Path | None = None, max_frames: int = 4) -> list[Path]:
    """Extract lightweight preview images for a source without ingesting it."""
    import cv2

    source = Path(source)
    output_dir = Path(output_dir or tempfile.mkdtemp(prefix="laserlab-preview-"))
    output_dir.mkdir(parents=True, exist_ok=True)
    previews: list[Path] = []
    if kind == "image-set":
        from .artifacts import list_images

        for index, image_path in enumerate(list_images(source)[:max_frames]):
            destination = output_dir / f"preview_{index:02d}{image_path.suffix.lower() or '.png'}"
            image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
            if image is not None:
                cv2.imwrite(str(destination), image)
                previews.append(destination)
        return previews

    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        raise ValueError(f"Could not open source for preview: {source}")
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    step = max(1, total // max(1, max_frames)) if total else 1
    frame_index = 0
    try:
        while len(previews) < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            if frame_index % step == 0:
                destination = output_dir / f"preview_{len(previews):02d}.png"
                cv2.imwrite(str(destination), frame)
                previews.append(destination)
            frame_index += 1
    finally:
        cap.release()
    return previews


def load_latest_report(experiment_dir: Path) -> dict[str, Any]:
    """Load the latest run report and attach useful local artifact paths."""
    experiment_dir = Path(experiment_dir)
    manifest = load_manifest(experiment_dir)
    run_dir = latest_run_dir(experiment_dir, manifest)
    results_path = run_dir / "results.json"
    report_path = run_dir / "report.json"
    if any(path.is_symlink() for path in (results_path, report_path, run_dir / "report.html")):
        raise ValueError("Saved reports and results must be regular files in the selected run.")
    if not report_path.exists():
        run_record = load_json(results_path)
        report = build_report(experiment_dir, run_dir, run_record)
    else:
        report = load_json(report_path)
    html_path = run_dir / "report.html"
    old_statistics = report.get("aggregate_statistics", {}).get("statistics_version") != STATISTICS_VERSION
    aggregate = report.get("aggregate_statistics", {})
    old_metric = (aggregate.get("primary_metric") == "ocr_symbol_score"
                  and aggregate.get("primary_metric_validity", {}).get("version") != METRIC_VALIDITY_VERSION)
    old_pair_quality = report.get("pair_quality_report_version") != PAIR_QUALITY_REPORT_VERSION
    needs_existing_migration = old_statistics or old_metric or old_pair_quality
    provenance_only = "analysis_build" not in report and results_path.is_file() and not needs_existing_migration
    if needs_existing_migration or provenance_only:
        # Preserve the original files; build the view from the saved run, not
        # from the version of whichever app happens to open it today.
        suffix = ("metric-validity-v1" if old_metric else "statistics-v2" if old_statistics else
                  "pair-quality-v1" if old_pair_quality else "analysis-build-v1")
        view_report = run_dir / f"report.{suffix}.json"
        view_html = run_dir / f"report.{suffix}.html"
        try:
            archived = load_json(results_path)
            if not isinstance(archived, dict):
                raise ValueError("Saved run results must be a JSON object.")
            if provenance_only:
                if archived.get("run_id") != run_dir.name or report.get("run_id") != run_dir.name:
                    raise ValueError("Build provenance must come from the same saved run.")
                # Keep the recorded review and findings. Adding a build label
                # must not re-evaluate the analysis or change its review state.
                updated = {**report, "analysis_build": recorded_analysis_build(archived)}
            else:
                updated = build_report(experiment_dir, run_dir, archived, write_html=False)
            updated["artifacts"] = {**updated["artifacts"],
                                    "report_json": relative_to(view_report, experiment_dir),
                                    "report_html": relative_to(view_html, experiment_dir)}
            # A restored archive may have links in place of the derived views.
            # Never write through them to the original analysis or other files.
            with tempfile.TemporaryDirectory(dir=run_dir) as staging:
                json_copy = Path(staging) / view_report.name
                html_copy = Path(staging) / view_html.name
                write_json(json_copy, updated)
                write_html_report(html_copy, updated)
                json_copy.replace(view_report)
                html_copy.replace(view_html)
        except (OSError, ValueError, KeyError, TypeError):
            if needs_existing_migration:
                raise
            # A legacy report can still be opened when the saved run is
            # missing needed fields or an archive is read-only.
        else:
            report, report_path, html_path = updated, view_report, view_html
    report["local_paths"] = {
        "run_dir": str(run_dir),
        "results_json": str(results_path),
        "report_json": str(report_path),
        "report_html": str(html_path),
    }
    return report


def unblind_latest_run(experiment_dir: Path) -> dict[str, Any]:
    """Explicitly reveal source roles and compute control statistics for the latest run."""
    _unblind_latest_run(Path(experiment_dir))
    return load_latest_report(Path(experiment_dir))


def save_review_annotation(
    experiment_dir: Path,
    blind_id: str,
    note: str = "",
    flags: list[str] | None = None,
) -> dict[str, Any]:
    """Persist a source-safe annotation against a blinded candidate ID."""
    from .review import save_annotation

    return save_annotation(Path(experiment_dir), blind_id=blind_id, note=note, flags=flags)


def complete_review(experiment_dir: Path) -> dict[str, Any]:
    """Mark candidate inspection complete without revealing source roles."""
    from .review import complete_review as _complete_review

    return _complete_review(Path(experiment_dir))


def export_candidates_csv(experiment_dir: Path, output_path: Path) -> Path:
    """Export the latest report's top candidates to CSV."""
    report = load_latest_report(Path(experiment_dir))
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    unblinded = bool(report.get("review_state", {}).get("unblinded", True))
    fields = [
        "rank",
        "blind_id",
        "sample_id",
        "primary_metric",
        "primary_metric_score",
        "primary_metric_status",
        "structure_score",
        "persistence_score",
        "preprocessing_variant",
        "ocr_confidence",
        "ocr_text",
        "ocr_attempt_count",
        "ocr_engines",
        "roi_count",
        "review_flags",
        "review_note",
        "q_value",
        "detector_family_scores",
        "processed_path",
        "roi_overlay_path",
    ]
    if unblinded:
        fields[3:3] = ["unblinded_label", "source_class", "source_path", "frame_index", "control_type"]
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for rank, item in enumerate(report.get("top_candidates", []), 1):
            record = {
                    "rank": rank,
                    "blind_id": item.get("blind_id", ""),
                    "sample_id": item.get("sample_id", ""),
                    "primary_metric": item.get("primary_metric", ""),
                    "primary_metric_score": item.get("primary_metric_score", ""),
                    "primary_metric_status": item.get("primary_metric_measurement", {}).get("status", "unknown"),
                    "structure_score": item.get("structure_score", ""),
                    "persistence_score": item.get("persistence_score", ""),
                    "preprocessing_variant": item.get("preprocessing_variant", ""),
                    "ocr_confidence": item.get("ocr_confidence", ""),
                    "ocr_text": item.get("ocr_text", ""),
                    "ocr_attempt_count": len(item.get("ocr_attempts", [])),
                    "ocr_engines": ",".join(item.get("ocr_ensemble", {}).get("engine_ids", [])),
                    "roi_count": len(item.get("candidate_rois", [])),
                    "review_flags": ",".join(item.get("review_annotation", {}).get("flags", [])),
                    "review_note": item.get("review_annotation", {}).get("note", ""),
                    "q_value": item.get("q_value", ""),
                    "detector_family_scores": item.get("detector_family_scores", ""),
                    "processed_path": item.get("processed_path", ""),
                    "roi_overlay_path": item.get("roi_overlay_path", ""),
                }
            if unblinded:
                record.update(
                    {
                        "unblinded_label": item.get("unblinded_label", ""),
                        "source_class": item.get("source_class", "unverified_origin"),
                        "source_path": item.get("source_path", ""),
                        "frame_index": item.get("frame_index", ""),
                        "control_type": item.get("control_type", ""),
                    }
                )
            writer.writerow(record)
    return output_path


def export_review_bundle(
    experiment_dir: Path,
    output_path: Path,
    include_media: bool = False,
    privacy_acknowledged: bool = False,
) -> Path:
    path = _export_review_bundle(
        Path(experiment_dir),
        Path(output_path),
        include_media=include_media,
        privacy_acknowledged=privacy_acknowledged,
    )
    manifest = load_manifest(Path(experiment_dir))
    manifest.setdefault("community_export", {})["last_bundle"] = str(path)
    manifest["community_export"]["include_media"] = include_media
    write_manifest(Path(experiment_dir), manifest)
    return path
