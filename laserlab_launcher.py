"""PyInstaller-friendly GUI entrypoint for LaserLab."""

from __future__ import annotations

import sys
from pathlib import Path

from laserlab.diagnostics import configure_logging, embedded_build_identity

try:
    configure_logging()
except OSError:
    pass

from gui.lab_dashboard import main
from laserlab.runtime import default_experiments_dir, resource_path


if __name__ == "__main__":
    if "--smoke-ocr-controls" in sys.argv:
        from gui.first_run_smoke import smoke_ocr_controls
        smoke_ocr_controls()
        print("LaserLab sealed OCR practice, reveal and matched previews OK")
        raise SystemExit(0)
    if "--smoke-first-run" in sys.argv:
        from gui.first_run_smoke import smoke_first_run
        smoke_first_run()
        print("LaserLab desktop guide, practice review and canceled reveal OK")
        raise SystemExit(0)
    if "--smoke-demo" in sys.argv:
        from laserlab.demo_smoke import smoke_bundled_demo
        smoke_bundled_demo()
        print("LaserLab offline bundled demo smoke OK")
        raise SystemExit(0)
    if "--smoke" in sys.argv:
        raise SystemExit(main(smoke=True))
    if "--smoke-fonts" in sys.argv:
        # A Windows PyInstaller --windowed executable has no console stderr or
        # stdout. Write a small deterministic diagnostic to the *test cwd* so
        # native release qualification can report actual Qt failure causes.
        import json
        report = {
            "schema_version": "1.0", "status": "failed", "variants": [],
            "build_identity": embedded_build_identity(),
        }
        try:
            from PyQt5.QtWidgets import QApplication
            from PyQt5.QtGui import QFontDatabase
            from laserlab.branding import BRAND_FONT_VARIANTS, BRAND_STYLED_VARIANTS, load_brand_font
            from laserlab.font_qualification import inspect_font_resources
            app = QApplication.instance() or QApplication(["LaserLab"])
            resources = inspect_font_resources()
            report["verified_variants"] = resources["verified_variants"]
            report["all_verified"] = resources["all_verified"]
            if not resources["all_verified"]:
                report["error"] = "At least one bundled font could not be verified"
            else:
                for variant, (_, _filename, named_family) in BRAND_FONT_VARIANTS.items():
                    actual_family = load_brand_font(variant)
                    styled = BRAND_STYLED_VARIANTS.get(variant)
                    expected_family = styled[0] if styled is not None else named_family
                    requested_style = styled[1] if styled is not None else None
                    available_styles = (
                        QFontDatabase().styles(actual_family) if actual_family else []
                    )
                    report["variants"].append({
                        "variant": variant, "expected_family": expected_family,
                        "registered_family": actual_family,
                        "requested_style": requested_style,
                        "available_styles": available_styles if requested_style else None,
                        "style_available": requested_style is None or requested_style in available_styles,
                    })
                report["status"] = (
                    "passed" if all(
                        item["expected_family"] == item["registered_family"]
                        and item["style_available"]
                        for item in report["variants"]
                    ) else "failed"
                )
                if report["status"] != "passed":
                    report["error"] = "One or more Qt font-family registrations did not match"
                else:
                    from gui.font_subset_smoke import smoke_desktop_font_subset
                    report["desktop_font_subset"] = smoke_desktop_font_subset()
        except Exception as exc:
            report["error"] = type(exc).__name__
            report["status"] = "failed"
        try:
            Path("laserlab-font-smoke.json").write_text(
                json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
            )
        except OSError:
            raise SystemExit(3)
        raise SystemExit(0 if report["status"] == "passed" else 2)
    if "--smoke-resources" in sys.argv:
        fixture_names = (
            "commons-double-slit-experiment.webm",
            "commons-focused-laguerre-gaussian.webm",
            "commons-two-pinhole-laser-interference.webm",
            "commons-young-double-slit.ogv",
        )
        missing = [name for name in fixture_names if not resource_path("sample_media", name).is_file()]
        if missing:
            raise SystemExit("Missing bundled fixtures: " + ", ".join(missing))
        workspace = default_experiments_dir().resolve()
        install_dir = Path(sys.executable).resolve().parent
        if bool(getattr(sys, "frozen", False)) and (workspace == install_dir or install_dir in workspace.parents):
            raise SystemExit("Frozen experiment workspace resolves inside the install directory")
        print(f"LaserLab resource smoke OK / fixtures={len(fixture_names)} / workspace={workspace}")
        raise SystemExit(0)
    raise SystemExit(main())
