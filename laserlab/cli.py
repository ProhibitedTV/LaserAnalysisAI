"""Command line interface for LaserAnalysisAI v2."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .bundle import export_review_bundle
from .diagnostics import collect_diagnostics, configure_logging, export_support_bundle
from .ingest import init_experiment
from .manifest import latest_run_dir, load_manifest
from .pipeline import run_experiment, unblind_latest_run
from .protocols import describe_protocol, list_protocol_presets
from .report import build_report, write_report_json
from .artifacts import load_json
from .fixtures import fetch_fixtures, list_fixtures
from .ingest import CAPTURE_ROLES


LOGGER = logging.getLogger("laserlab.cli")


def main(argv: list[str] | None = None) -> int:
    try:
        configure_logging()
    except OSError:
        pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "glyph-replay-selection":
            from .glyph_replay import save_discovery_selection
            save_discovery_selection(Path(args.discovery), Path(args.output), blind_id=args.blind_id,
                                     variant=args.variant, roi_id=args.roi_id)
            print("Saved a local Glyph Replay selection; no holdout was read.")
            return 0
        if args.command == "glyph-replay":
            from .glyph_replay import glyph_replay, read_discovery_selection, selection_ids
            ids = (args.blind_id, args.variant, args.roi_id)
            receipt = None
            if args.selection:
                if any(value is not None for value in ids):
                    raise ValueError("Choose the saved selection or manual IDs, not both.")
                receipt = read_discovery_selection(Path(args.selection))
                ids = selection_ids(receipt)
            elif not all(ids):
                raise ValueError("Provide a saved --selection or all three manual discovery IDs.")
            report, _ = glyph_replay(Path(args.discovery), Path(args.holdout), blind_id=ids[0],
                                     variant=ids[1], roi_id=ids[2], selection_receipt=receipt)
            print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
            return 0
        if args.command == "symbol-compare":
            import cv2
            from .symbol_comparison import compare_reported_and_laser_symbols
            laser = cv2.imread(str(args.laser_image), cv2.IMREAD_COLOR)
            reported = cv2.imread(str(args.reported_symbol_image), cv2.IMREAD_COLOR)
            if laser is None or reported is None:
                raise ValueError("Cannot read one or both symbol comparison images")
            if len(args.control_laser_image) > 32:
                raise ValueError("At most 32 control laser crops can be compared per diagnostic")
            controls = []
            for control_path in args.control_laser_image:
                control = cv2.imread(str(control_path), cv2.IMREAD_COLOR)
                if control is None:
                    raise ValueError("Cannot read one of the supplied control laser images")
                controls.append(control)
            result = compare_reported_and_laser_symbols(
                laser, reported, variant=args.variant,
                with_tesseract=not args.no_tesseract,
                control_laser_images=controls if controls else None,
            )
            print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
            return 0
        if args.command == "font-calibrate":
            from .font_calibration import calibrate_reference_fonts
            record = calibrate_reference_fonts(args.variant)
            print(json.dumps(record, indent=2, sort_keys=True, allow_nan=False))
            return 0 if record["evaluated_variants"] == record["variant_count"] else 2
        if args.command == "font-verify":
            from .font_qualification import inspect_font_resources
            result = inspect_font_resources()
            print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
            return 0 if result["all_verified"] or not args.require_all else 2
        if args.command == "font-install":
            from .branding import install_font_archive, install_local_fonts
            result = (
                install_font_archive(args.archive)
                if args.archive else install_local_fonts(args.source)
            )
            print(json.dumps({"status": "local-only", **result}, sort_keys=True))
            return 0
        if args.command == "font-ocr":
            import cv2
            from .font_ocr import CodeOfRealityTemplateAdapter, reference_font_identity, resolve_font_variants
            from .ocr_adapters import OCRRequest, run_ocr_ensemble
            image = cv2.imread(str(args.image), cv2.IMREAD_COLOR)
            if image is None:
                raise ValueError("Cannot read font OCR input image")
            variants = resolve_font_variants(args.variant)
            adapters = [CodeOfRealityTemplateAdapter(variant) for variant in variants]
            results = run_ocr_ensemble(adapters, OCRRequest(
                image=image, roi_reference={"id": "font_calibration"},
                preprocessing_metadata={"research_only": True, "user_supplied_image": True},
            ))
            # An abstention is a completed comparison, but missing resources
            # and engine errors are not. Preserve all attempts for diagnostics.
            incomplete = any(
                not attempt["available"] or attempt["failure_reason"] is not None
                for attempt in results["attempts"]
            )
            results["comparison_complete"] = not incomplete
            results["scientific_accuracy_validated"] = False
            results["selected_references"] = [reference_font_identity(variant) for variant in variants]
            print(json.dumps(results, indent=2, allow_nan=False))
            return 2 if incomplete else 0
        if args.command == "exchange":
            from .research_exchange import prepare_exchange, export_exchange
            if (args.reference_kind is None) != (args.reference_id is None):
                raise ValueError("Provide both a linked reference kind and numeric ID, or leave both unset.")
            reference = ({"source": "veilbreak", "record_type": args.reference_kind, "record_id": args.reference_id}
                         if args.reference_kind is not None else None)
            if args.exchange_action == "preview":
                preview = prepare_exchange(Path(args.experiment), include_source_hashes=args.include_source_hashes, reference=reference)
                print(json.dumps({"review_token": preview["_snapshot_sha256"], "document": preview["document"]}, indent=2, allow_nan=False))
            else:
                print(export_exchange(Path(args.experiment), Path(args.output), expected_snapshot=args.review_token,
                                     privacy_acknowledged=args.acknowledge_privacy,
                                     include_source_hashes=args.include_source_hashes, reference=reference))
            return 0
        if args.command == "init":
            manifest = init_experiment(
                source=Path(args.source),
                kind=args.kind,
                label=args.label,
                experiment_dir=Path(args.experiment),
                frame_interval=1 if args.all_frames else args.frame_interval,
                max_frames=args.max_frames,
                capture_metadata={"independent_pair_id": args.independent_pair_id,
                                  "pair_exchangeability_acknowledged": args.acknowledge_pair_exchangeability,
                                  **({"acquisition_source_sha256": args.acquisition_source_sha256} if args.acquisition_source_sha256 else {})},
                sampling_profile=args.sampling_profile,
                sampling_mode="all_frames" if args.all_frames and args.max_frames is None else "capped_all_frames" if args.all_frames else args.sampling_mode,
                deduplicate=not args.keep_duplicates,
                scene_change_threshold=args.scene_change_threshold,
            )
            print(f"Experiment ready: {Path(args.experiment) / 'manifest.json'}")
            print(f"Captures: {len(manifest['captures'])}")
            warnings = manifest["captures"][-1].get("provenance_warnings", [])
            print(f"Provenance warnings: {len(warnings)}")
            for warning in warnings:
                print(f"  {warning.get('code')}: {warning.get('message')}")
            return 0
        if args.command == "run":
            run_record = run_experiment(
                experiment_dir=Path(args.experiment),
                profile_name=args.profile,
                blind_seed=args.blind_seed,
                protocol=args.protocol,
                roi=_parse_roi(args.roi),
                primary_metric=args.primary_metric,
                preprocessing_intensity=args.preprocessing_intensity,
                control_generation=args.control_generation,
            )
            latest = Path(args.experiment) / "runs" / run_record["run_id"]
            print(f"Run complete: {latest}")
            print("Review state: blinded; labels and control statistics are sealed")
            print(f"Report: {latest / 'report.html'}")
            return 0
        if args.command == "unblind":
            run_record = unblind_latest_run(Path(args.experiment))
            unblinded_at = run_record.get("review_state", {}).get("unblinded_at") or "legacy run"
            print(f"Review state: unblinded at {unblinded_at}")
            print(f"Evidence ladder: {run_record['aggregate_statistics']['evidence_ladder']}")
            print(run_record["aggregate_statistics"].get("null_result_language", ""))
            return 0
        if args.command == "report":
            manifest = load_manifest(Path(args.experiment))
            run_dir = latest_run_dir(Path(args.experiment), manifest)
            run_record = load_json(run_dir / "results.json")
            report = build_report(Path(args.experiment), run_dir, run_record)
            if args.format in {"json", "both"}:
                write_report_json(run_dir / "report.json", report)
                print(run_dir / "report.json")
            if args.format in {"html", "both"}:
                print(run_dir / "report.html")
            return 0
        if args.command == "fixtures":
            if args.fixture_action == "list":
                for item in list_fixtures(include_restricted=args.include_restricted):
                    marker = "redistributable" if item["redistributable"] else "external/manual"
                    print(f"{item['id']}: {item['title']} [{marker}]")
                    print(f"  source: {item['source_page']}")
                    print(f"  license: {item['license']}")
                return 0
            if args.fixture_action == "fetch":
                fetched = fetch_fixtures(
                    output_dir=Path(args.output),
                    fixture_ids=args.id,
                    include_restricted=args.include_restricted,
                )
                for item in fetched:
                    print(f"{item['status']}: {item['id']} -> {item.get('path', item.get('reason', ''))}")
                return 0
        if args.command == "sessions":
            from .replication import record_replication_plan, compare_sessions, export_comparison, public_comparison
            if args.session_action == "plan":
                record_replication_plan(Path(args.experiment), args.hypothesis_token, args.declare_independent_acquisition,
                                        args.protocol, args.primary_metric)
                print("Local pre-run replication commitment recorded; independence and external preregistration are not verified.")
                return 0
            directories = [Path(value) for value in args.experiments]
            if args.output:
                print(export_comparison(directories, Path(args.output), privacy_acknowledged=args.acknowledge_privacy))
            else:
                print(json.dumps(public_comparison(compare_sessions(directories)), indent=2, sort_keys=True))
            return 0
        if args.command == "review-controls":
            from .review_clips import generate
            generate(Path(args.output))
            print(f"Generated two local synthetic controls: {Path(args.output) / 'ground-truth.json'}")
            return 0
        if args.command == "benchmark":
            from .optical_benchmark import generate_benchmark_pack, evaluate_benchmark_pack
            if args.benchmark_action == "generate":
                manifest = generate_benchmark_pack(Path(args.output))
                print(f"Generated {len(manifest['cases'])} synthetic cases: {Path(args.output) / 'benchmark_manifest.json'}")
                return 0
            from .ocr_adapters import TesseractAdapter
            adapter = TesseractAdapter() if args.ocr == "tesseract" else None
            record = evaluate_benchmark_pack(Path(args.pack), ocr_adapter=adapter)
            destination = Path(args.output)
            if destination.exists():
                raise FileExistsError("Choose a new benchmark report path; existing reports are preserved.")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(f"Evaluated {record['probe_count']} synthetic probes; OCR {record['ocr_mode']}: {destination}")
            return 0
        if args.command == "protocols":
            if args.protocol_action == "list":
                for item in list_protocol_presets():
                    print(f"{item['id']}: {item['name']} [{item['primary_metric']}]")
                    print(f"  {item['description']}")
                return 0
            if args.protocol_action == "describe":
                print(describe_protocol(args.preset))
                return 0
        if args.command == "bundle":
            path = export_review_bundle(
                Path(args.experiment),
                Path(args.output),
                include_media=args.include_media,
                privacy_acknowledged=args.acknowledge_privacy,
            )
            print(path)
            return 0
        if args.command == "diagnostics":
            experiment = Path(args.experiment) if args.experiment else None
            record = collect_diagnostics(experiment)
            serialized = json.dumps(record, indent=2, sort_keys=True) + "\n"
            if args.output:
                destination = Path(args.output)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(serialized, encoding="utf-8")
                print(destination)
            elif args.format == "json":
                print(serialized, end="")
            else:
                _print_diagnostics(record)
            return 0
        if args.command == "support-bundle":
            experiment = Path(args.experiment) if args.experiment else None
            print(export_support_bundle(Path(args.output), experiment))
            return 0
    except Exception as exc:
        LOGGER.exception("CLI command failed")
        print(f"laserlab error: {exc}", file=sys.stderr)
        return 2
    parser.print_help()
    return 1


def _font_selection_arg(value: str) -> str:
    from .font_ocr import resolve_font_variants

    try:
        resolve_font_variants(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m laserlab.cli",
        description="Blinded signal validation pipeline for laser captures.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    replay = subparsers.add_parser("glyph-replay", help="Compare a saved shape against a separate local run.")
    replay.add_argument("--discovery", required=True, help="Folder of the unblinded discovery experiment.")
    replay.add_argument("--holdout", required=True, help="Folder of a different unblinded holdout experiment.")
    replay.add_argument("--selection", help="Local receipt from glyph-replay-selection, instead of manual IDs.")
    replay.add_argument("--blind-id", help="Saved discovery frame's blind ID.")
    replay.add_argument("--variant", help="Saved preprocessing variant for both runs.")
    replay.add_argument("--roi-id", help="Saved discovery candidate crop ID.")
    freeze = subparsers.add_parser("glyph-replay-selection", help="Save local discovery crop and method before replay.")
    freeze.add_argument("--discovery", required=True)
    freeze.add_argument("--blind-id", required=True)
    freeze.add_argument("--variant", required=True)
    freeze.add_argument("--roi-id", required=True)
    freeze.add_argument("--output", required=True, help="New local selection JSON; existing files are preserved.")

    from .branding import BRAND_FONT_VARIANTS
    compare_symbols = subparsers.add_parser(
        "symbol-compare", help="Experimental visual comparison of reported and laser symbol crops."
    )
    compare_symbols.add_argument("--laser-image", required=True, help="A local cropped laser-light symbol image.")
    compare_symbols.add_argument("--reported-symbol-image", required=True, help="A separately supplied reported-symbol crop.")
    font_selection = {
        "type": _font_selection_arg, "default": "all", "metavar": "ALL_OR_FONT_IDS",
        "help": "Use all (default) or comma-separated font IDs: " + ", ".join(BRAND_FONT_VARIANTS),
    }
    compare_symbols.add_argument("--variant", **font_selection)
    compare_symbols.add_argument(
        "--control-laser-image", action="append", default=[], metavar="IMAGE",
        help="Optional laser control crop. Repeat for up to 32 separate controls; matching and independence are unverified."
    )
    compare_symbols.add_argument("--no-tesseract", action="store_true", help="Omit standard Tesseract OCR baselines.")
    font_calibrate = subparsers.add_parser(
        "font-calibrate", help="Measure CodeOfReality self-rendered glyph matches; NOT validation on laser captures."
    )
    font_calibrate.add_argument("--variant", **font_selection)
    font_verify = subparsers.add_parser("font-verify", help="Audit all seven optional CodeOfReality glyph references and checksums.")
    font_verify.add_argument("--require-all", action="store_true", help="Exit with failure unless every reviewed font is renderable.")
    font_install = subparsers.add_parser("font-install", help="Install all seven verified CodeOfReality files to local user storage.")
    font_input = font_install.add_mutually_exclusive_group(required=True)
    font_input.add_argument("--source", help="Folder containing the seven supplied OTF/TTF files.")
    font_input.add_argument("--archive", help="The original authorized seven-font .tar.xz archive.")
    font_ocr = subparsers.add_parser("font-ocr", help="Experimental CodeOfReality reference-font OCR on one local image.")
    font_ocr.add_argument("--image", required=True, help="Local image containing isolated CodeOfReality glyphs.")
    font_ocr.add_argument("--variant", **font_selection)
    
    exchange = subparsers.add_parser("exchange", help="Preview and save a reviewed, media-free local results exchange.")
    exchange_actions = exchange.add_subparsers(dest="exchange_action", required=True)
    for action in ("preview", "export"):
        command = exchange_actions.add_parser(action)
        command.add_argument("--experiment", required=True)
        command.add_argument("--include-source-hashes", action="store_true", help="Opt in to recorded media hashes that can link recordings.")
        command.add_argument("--reference-kind", choices=["protocol", "experiment"], help="Optional reference already linked locally.")
        command.add_argument("--reference-id", type=int)
        if action == "export":
            command.add_argument("--output", required=True, help="New local JSON file; existing files are preserved.")
            command.add_argument("--review-token", required=True, help="Token from the exact preview with these options.")
            command.add_argument("--acknowledge-privacy", action="store_true")

    sessions = subparsers.add_parser("sessions", help="Local unblinded session comparison; no pooled significance or upload.")
    session_actions = sessions.add_subparsers(dest="session_action", required=True)
    session_plan = session_actions.add_parser("plan", help="Record a hypothesis commitment before the first run.")
    session_plan.add_argument("--experiment", required=True)
    session_plan.add_argument("--hypothesis-token", required=True, help="Non-identifying token shared by planned sessions.")
    session_plan.add_argument("--declare-independent-acquisition", action="store_true", help="Declare independently acquired original sessions; copies/derived clips are not repeats.")
    session_plan.add_argument("--protocol", choices=["anomaly", "diffraction", "speckle", "ocr"])
    session_plan.add_argument("--primary-metric", choices=["structure_score", "fft_peak_prominence", "speckle_contrast", "ocr_symbol_score"])
    session_compare = session_actions.add_parser("compare", help="Compare two to eight explicitly unblinded local experiments.")
    session_compare.add_argument("--experiments", nargs="+", required=True)
    session_compare.add_argument("--output", help="Optional new local summary file; requires privacy acknowledgement.")
    session_compare.add_argument("--acknowledge-privacy", action="store_true")

    review_controls = subparsers.add_parser(
        "review-controls", help="Generate matched known-text and no-text clips locally.",
    )
    review_controls.add_argument("--output", required=True, help="A new output directory.")
    benchmark = subparsers.add_parser("benchmark", help="Offline synthetic optical probes; never empirical research evidence.")
    benchmark_actions = benchmark.add_subparsers(dest="benchmark_action", required=True)
    generate = benchmark_actions.add_parser("generate", help="Generate a deterministic pack into a new directory.")
    generate.add_argument("--output", required=True)
    evaluate = benchmark_actions.add_parser("run", help="Verify hashes/recipe and report descriptive feature errors.")
    evaluate.add_argument("--pack", required=True)
    evaluate.add_argument("--output", required=True)
    evaluate.add_argument("--ocr", choices=["off", "tesseract"], default="off", help="Optional real OCR. Missing/failed OCR remains unscored.")

    init_parser = subparsers.add_parser("init", help="Create or append to an experiment manifest.")
    init_parser.add_argument("--independent-pair-id", help="Non-identifying predeclared ID shared by one independently acquired laser/control pair.")
    init_parser.add_argument("--acquisition-source-sha256", help="Known original acquisition SHA-256; leave unknown lineage unset. Shared/derived originals cannot establish independent sessions.")
    init_parser.add_argument("--acknowledge-pair-exchangeability", action="store_true", help="Declare a justified design in which conditions are exchangeable within each independent pair under the null.")
    init_parser.add_argument("--source", required=True, help="Video file or directory/file of images.")
    init_parser.add_argument("--kind", required=True, choices=["video", "image-set"])
    init_parser.add_argument("--label", required=True, choices=sorted(CAPTURE_ROLES))
    init_parser.add_argument("--experiment", required=True, help="Experiment output directory.")
    init_parser.add_argument("--sampling-profile", choices=["quick", "baseline", "wide", "exhaustive"], default="baseline")
    init_parser.add_argument("--sampling-mode", choices=["interval", "scene_change"], default=None)
    init_parser.add_argument("--frame-interval", type=int, default=None, help="Override the sampling profile frame interval.")
    init_parser.add_argument("--all-frames", action="store_true", help="Extract every frame from video sources.")
    init_parser.add_argument("--max-frames", type=int, default=None, help="Optional maximum frames to ingest.")
    init_parser.add_argument("--scene-change-threshold", type=float, default=None, help="Normalized scene-change threshold from 0 to 1.")
    init_parser.add_argument("--keep-duplicates", action="store_true", help="Keep near-duplicate frames instead of suppressing them.")

    run_parser = subparsers.add_parser("run", help="Score a sealed blinded review without source attribution.")
    run_parser.add_argument("--experiment", required=True, help="Experiment directory containing manifest.json.")
    run_parser.add_argument("--profile", default="baseline", help="Preprocessing profile name. Default: baseline.")
    run_parser.add_argument("--blind-seed", type=int, default=1, help="Seed for deterministic blinding.")
    run_parser.add_argument("--protocol", choices=["diffraction", "speckle", "ocr", "anomaly"], default=None)
    run_parser.add_argument("--primary-metric", default=None, help="Override protocol primary metric.")
    run_parser.add_argument("--preprocessing-intensity", choices=["standard", "wide"], default=None)
    run_parser.add_argument("--control-generation", choices=["none", "standard", "strict"], default=None)
    run_parser.add_argument("--roi", default=None, help="Optional ROI as x,y,width,height.")

    unblind_parser = subparsers.add_parser("unblind", help="Explicitly reveal the latest run and compute control statistics.")
    unblind_parser.add_argument("--experiment", required=True, help="Experiment directory containing a sealed run.")

    report_parser = subparsers.add_parser("report", help="Regenerate report artifacts for the latest run.")
    report_parser.add_argument("--experiment", required=True, help="Experiment directory containing manifest.json.")
    report_parser.add_argument("--format", choices=["html", "json", "both"], default="html")

    fixtures_parser = subparsers.add_parser("fixtures", help="List or download public fixture footage.")
    fixtures_subparsers = fixtures_parser.add_subparsers(dest="fixture_action", required=True)

    fixtures_list = fixtures_subparsers.add_parser("list", help="List fixture footage candidates.")
    fixtures_list.add_argument("--include-restricted", action="store_true", help="Include manual/external sources.")

    fixtures_fetch = fixtures_subparsers.add_parser("fetch", help="Download redistributable fixture footage.")
    fixtures_fetch.add_argument("--output", default="sample_media", help="Output directory. Default: sample_media.")
    fixtures_fetch.add_argument("--id", action="append", help="Fixture ID to fetch. Repeat for multiple IDs.")
    fixtures_fetch.add_argument("--include-restricted", action="store_true", help="Include entries without direct downloads as skipped records.")

    protocols_parser = subparsers.add_parser("protocols", help="List or describe scientific protocol presets.")
    protocols_subparsers = protocols_parser.add_subparsers(dest="protocol_action", required=True)
    protocols_subparsers.add_parser("list", help="List protocol presets.")
    protocol_describe = protocols_subparsers.add_parser("describe", help="Describe a protocol preset.")
    protocol_describe.add_argument("preset", choices=["diffraction", "speckle", "ocr", "anomaly"])

    bundle_parser = subparsers.add_parser("bundle", help="Export a local-first community review bundle.")
    bundle_parser.add_argument("--experiment", required=True, help="Experiment directory containing a completed run.")
    bundle_parser.add_argument("--output", required=True, help="Output zip path.")
    bundle_parser.add_argument("--include-media", action="store_true", help="Include original source media where available.")
    bundle_parser.add_argument(
        "--acknowledge-privacy",
        action="store_true",
        help="Confirm that participant, subjective, and community context was reviewed before unblinded export.",
    )

    diagnostics_parser = subparsers.add_parser(
        "diagnostics",
        help="Inspect local runtime, dependency, fixture, and optional OCR readiness.",
    )
    diagnostics_parser.add_argument("--experiment", help="Optional experiment directory to probe without reading its manifest.")
    diagnostics_parser.add_argument("--format", choices=["text", "json"], default="text")
    diagnostics_parser.add_argument("--output", help="Optional JSON output file. No media or manifest content is included.")

    support_parser = subparsers.add_parser(
        "support-bundle",
        help="Export redacted diagnostics and a sanitized recent log without media.",
    )
    support_parser.add_argument("--output", required=True, help="Support ZIP output path.")
    support_parser.add_argument("--experiment", help="Optional experiment directory existence probe.")

    return parser


def _parse_roi(raw: str | None) -> dict[str, int] | None:
    if not raw:
        return None
    parts = [int(part.strip()) for part in raw.split(",")]
    if len(parts) != 4:
        raise ValueError("--roi must be x,y,width,height")
    return {"x": parts[0], "y": parts[1], "width": parts[2], "height": parts[3]}


def _print_diagnostics(record: dict[str, object]) -> None:
    runtime = record.get("runtime", {}) if isinstance(record.get("runtime"), dict) else {}
    dependencies = record.get("dependencies", {}) if isinstance(record.get("dependencies"), dict) else {}
    ocr = record.get("ocr", {}) if isinstance(record.get("ocr"), dict) else {}
    tesseract = ocr.get("tesseract", {}) if isinstance(ocr.get("tesseract"), dict) else {}
    font_ocr = ocr.get("codeofreality", {}) if isinstance(ocr.get("codeofreality"), dict) else {}
    fixtures = record.get("fixtures", {}) if isinstance(record.get("fixtures"), dict) else {}
    print(f"LaserLab {record.get('laserlab_version', 'unknown')}")
    print(f"Python {runtime.get('python_version', 'unknown')} / packaged={bool(runtime.get('frozen'))}")
    build = runtime.get("build_identity")
    if build:
        print(f"build: {build['build_channel']} / {build['target']} / source {build['source_revision']}")
    for name in ("numpy", "opencv", "PyQt5", "pytesseract"):
        item = dependencies.get(name, {}) if isinstance(dependencies.get(name), dict) else {}
        version = f" {item.get('version')}" if item.get("version") else ""
        if name == "PyQt5" and runtime.get("entrypoint") == "cli" and item.get("status") == "unavailable":
            version = " (carried by the separate GUI executable)"
        print(f"{name}: {item.get('status', 'unknown')}{version}")
    print(
        "fixtures: "
        + ("ready" if fixtures.get("catalog_valid") else "check failed")
        + f" ({fixtures.get('bundled_file_count', 0)}/{fixtures.get('redistributable_count', 0)})"
    )
    print(f"tesseract: {tesseract.get('status', 'unknown')} (optional; default eng)")
    print(
        f"codeofreality templates: {font_ocr.get('selection', 'unknown')} "
        f"({font_ocr.get('verified_variants', 0)}/{font_ocr.get('total_variants', 7)} verified)"
    )
    selected = font_ocr.get("selected_variants", [])
    print(f"selected template variants: {', '.join(selected) if selected else 'none'}")
    print("note: .ttf glyph templates do not train Tesseract or validate decoded language")
    print("privacy: no telemetry, uploads, source media, or manifest content")


if __name__ == "__main__":
    raise SystemExit(main())
