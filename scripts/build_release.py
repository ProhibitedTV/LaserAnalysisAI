"""Build and verify a native LaserLab release archive for the current host."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALID_TARGETS = {
    "windows-x86_64",
    "linux-x86_64",
    "macos-x86_64",
    "macos-arm64",
}
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from laserlab import __version__  # noqa: E402
from laserlab.fixtures import FIXTURE_CATALOG, validate_fixture_catalog  # noqa: E402
from laserlab.branding import BRAND_FONT_VARIANTS, KNOWN_FONT_SHA256  # noqa: E402
from laserlab.diagnostics import BUILD_IDENTITY_RESOURCE, build_info_lines  # noqa: E402

BUNDLED_METADATA = ("fixture_manifest.json", "ATTRIBUTION.md", "optical_benchmark_reference.json",
                    "optical_benchmark_observations.json")
FONT_RIGHTS_NOTICE = "CODEOFREALITY-PERMISSION.txt"
CLI_SMOKE_VARIANTS = ("oracle", "classic")
VENDORED_FONT_ARCHIVE = Path("assets/codeofreality/CodeOfReality-authorized-fonts.tar.xz")
VENDORED_FONT_ARCHIVE_SHA256 = "ad07981b0bdf10d2d6c51a9a2cfe1f3ffc00bac1f7920a19fd491884d7b7a2a7"
VENDORED_FONT_ATTESTATION = Path("docs/CODEOFREALITY_DISTRIBUTION_ATTESTATION.md")


def _git(*arguments: str, allow_missing: bool = False) -> str:
    try:
        result = subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        if allow_missing and isinstance(exc, subprocess.CalledProcessError) and exc.returncode == 1:
            return ""
        raise RuntimeError("Release qualification requires a Git checkout with available source history.") from exc
    return result.stdout.strip()


def _source_state() -> dict[str, str]:
    if Path(_git("rev-parse", "--show-toplevel")).resolve() != ROOT:
        raise RuntimeError("Git source history does not belong to this checkout root.")
    if _git("status", "--porcelain=v1", "--untracked-files=all"):
        raise RuntimeError("Release qualification requires a clean checkout. Commit or preserve source changes first.")
    return {"source_revision": _git("rev-parse", "HEAD"), "source_tree": _git("rev-parse", "HEAD^{tree}")}


def _release_context(release_tag: str | None = None) -> dict[str, object]:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+[A-Za-z0-9.+-]*", __version__):
        raise ValueError("The application version is not a supported archive identifier.")
    ref = os.environ.get("GITHUB_REF", "")
    workflow_tag = ref[len("refs/tags/"):] if ref.startswith("refs/tags/") else None
    if workflow_tag and release_tag and workflow_tag != release_tag:
        raise ValueError("The release tag must match the workflow tag.")
    tag = workflow_tag or release_tag
    if tag and tag != f"v{__version__}":
        raise ValueError("The release tag must exactly match the application version.")
    source = _source_state()
    if tag and _git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}") != source["source_revision"]:
        raise ValueError("The release tag does not identify the checked-out source revision.")
    channel = ("release" if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", __version__) else "prerelease") if tag else "candidate"
    return {"version": __version__, **source, "source_dirty": False, "build_channel": channel, "release_tag": tag}


def _assert_source_unchanged(context: dict[str, object]) -> None:
    current = _source_state()
    if any(current[key] != context[key] for key in current):
        raise RuntimeError("Source changed during packaging. The candidate cannot be qualified.")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stage_resources(build_root: Path) -> Path:
    destination = build_root / "resources" / "sample_media"
    destination.mkdir(parents=True)
    names = set(BUNDLED_METADATA) | {str(item["filename"]) for item in FIXTURE_CATALOG if item.get("redistributable")}
    media_root = ROOT / "sample_media"
    for name in sorted(names):
        source = media_root / name
        if Path(name).name != name or source.is_symlink() or not source.resolve().is_relative_to(media_root):
            raise ValueError("A bundled resource is not a managed fixture file.")
        shutil.copy2(source, destination / name)
    if validate_fixture_catalog(destination, require_bundled_files=True):
        raise ValueError("Bundled fixture validation failed. No release archive was created.")
    return destination


def _expected_font_hashes() -> dict[str, str]:
    """Verify the seven externally supplied font files against reviewed inputs."""
    manifest = ROOT / "docs" / "codeofreality_font_manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    records = data["filenames"]
    expected = {spec[1] for spec in BRAND_FONT_VARIANTS.values()}
    if set(records) != expected:
        raise ValueError("The CodeOfReality font manifest is incomplete or has unexpected entries")
    return {name: records[name]["sha256"] for name in sorted(expected)}


def _stage_vendored_codeofreality_fonts(build_root: Path) -> Path | None:
    """Stage the seven maintainer-authorized fonts from a pinned source archive.

    Inspect archive members and checksums before writing. Never use tarfile's
    extractall: only regular, exact-name, bounded members are permitted.
    """
    archive = ROOT / VENDORED_FONT_ARCHIVE
    if not archive.is_file():
        return None
    notice = ROOT / VENDORED_FONT_ATTESTATION
    if archive.is_symlink() or notice.is_symlink() or not notice.is_file():
        raise ValueError("Vendored CodeOfReality archive or authorization attestation is unsafe or missing")
    if not 1024 <= archive.stat().st_size <= 2 * 1024 * 1024:
        raise ValueError("Vendored CodeOfReality archive size is outside expected limits")
    if _sha256(archive) != VENDORED_FONT_ARCHIVE_SHA256:
        raise ValueError("Vendored CodeOfReality archive fingerprint mismatch")
    notice_text = notice.read_text(encoding="utf-8")
    if "direct permission" not in notice_text or "Discord" not in notice_text:
        raise ValueError("Vendored CodeOfReality authorization attestation is incomplete")

    expected = _expected_font_hashes()
    destination = build_root / "resources" / "fonts"
    try:
        with tarfile.open(archive, "r:xz") as records:
            members = records.getmembers()
            named = {member.name: member for member in members}
            if len(named) != len(members) or set(named) != set(expected):
                raise ValueError("Vendored CodeOfReality archive does not contain exactly the seven reviewed fonts")
            for name, member in named.items():
                if not member.isfile() or not 1024 <= member.size <= 2 * 1024 * 1024:
                    raise ValueError(f"Unsafe font archive member: {name}")
            destination.mkdir(parents=True, exist_ok=False)
            for name in sorted(expected):
                source = records.extractfile(named[name])
                if source is None:
                    raise ValueError(f"Missing font bytes in archive: {name}")
                with source, (destination / name).open("xb") as output:
                    shutil.copyfileobj(source, output)
                if _sha256(destination / name) != expected[name]:
                    raise ValueError(f"Vendored font fingerprint mismatch: {name}")
    except (tarfile.TarError, EOFError) as exc:
        raise ValueError("Vendored CodeOfReality archive cannot be decoded") from exc
    shutil.copy2(notice, destination / FONT_RIGHTS_NOTICE)
    return destination


def _stage_authorized_fonts(build_root: Path) -> Path | None:
    """Optional release-only font staging; never ingest arbitrary source files.

    Release operators must explicitly attest they hold distribution permission.
    Without both the local source directory and authorization flag, normal
    public builds remain free of third-party fonts.
    """
    source_value = os.environ.get("LASERLAB_RELEASE_FONTS_DIR", "").strip()
    if not source_value:
        return _stage_vendored_codeofreality_fonts(build_root)
    if os.environ.get("LASERLAB_FONT_REDISTRIBUTION_CONFIRMED") != "yes":
        raise ValueError("Set LASERLAB_FONT_REDISTRIBUTION_CONFIRMED=yes only with permission to redistribute all fonts")
    source_dir = Path(source_value).expanduser().resolve()
    if not source_dir.is_dir():
        raise ValueError("The authorized font source directory does not exist")
    notice_file = source_dir / FONT_RIGHTS_NOTICE
    if not notice_file.is_file() or notice_file.is_symlink():
        raise ValueError(f"Authorized font bundle must include {FONT_RIGHTS_NOTICE}")
    if not 40 <= notice_file.stat().st_size <= 64 * 1024:
        raise ValueError("The font rights notice is missing or outside expected text limits")
    try:
        notice_text = notice_file.read_text(encoding="utf-8")
    except UnicodeError as exc:
        raise ValueError("The font rights notice must be UTF-8 text") from exc
    if len(notice_text.strip()) < 40:
        raise ValueError("The font rights notice must identify relevant permission terms")
    destination = build_root / "resources" / "fonts"
    filenames = sorted({spec[1] for spec in BRAND_FONT_VARIANTS.values()})
    fingerprints = _expected_font_hashes()
    for name in filenames:
        source = source_dir / name
        if source.is_symlink() or not source.is_file() or not source.resolve().is_relative_to(source_dir):
            raise ValueError(f"Required authorized font file missing or unsafe: {name}")
        if source.stat().st_size > 2 * 1024 * 1024 or source.stat().st_size < 1024:
            raise ValueError(f"Invalid or unexpected authorized font size: {name}")
        if _sha256(source) != fingerprints[name]:
            raise ValueError(f"Authorized font checksum mismatch: {name}")
    destination.mkdir(parents=True, exist_ok=False)
    for name in filenames:
        shutil.copy2(source_dir / name, destination / name)
    shutil.copy2(notice_file, destination / FONT_RIGHTS_NOTICE)
    return destination


def default_target() -> str:
    system = {
        "Windows": "windows",
        "Darwin": "macos",
        "Linux": "linux",
    }.get(platform.system(), platform.system().lower())
    machine = platform.machine().lower()
    architecture = "arm64" if machine in {"arm64", "aarch64"} else "x86_64"
    return f"{system}-{architecture}"


def executable_name(name: str) -> str:
    return f"{name}.exe" if platform.system() == "Windows" else name


def _run(command: list[str]) -> None:
    print("+", subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def _pyinstaller_command(
    launcher: str,
    name: str,
    dist_dir: Path,
    work_dir: Path,
    spec_dir: Path,
    windowed: bool,
    *,
    media_dir: Path | None = None,
    fonts_dir: Path | None = None,
    identity_file: Path | None = None,
) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        name,
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--collect-all",
        "cv2",
        "--collect-all",
        "pytesseract",
        "--collect-all",
        "PIL",
        "--add-data",
        f"{media_dir or ROOT / 'sample_media'}{os.pathsep}sample_media",
    ]
    if fonts_dir is not None:
        command.extend(["--add-data", f"{fonts_dir}{os.pathsep}fonts"])
    if identity_file is not None:
        command.extend(["--add-data", f"{identity_file}{os.pathsep}."])
    if windowed:
        # Qt's binary hooks do not include the distribution metadata queried
        # by System Check. Only the desktop package ships the Qt runtime.
        command.extend(["--windowed", "--copy-metadata", "PyQt5"])
    command.append(str(ROOT / launcher))
    return command


def _copy_product(source: Path, destination: Path) -> None:
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        shutil.copy2(source, destination)


def _gui_product(dist_dir: Path) -> Path:
    app_bundle = dist_dir / "LaserLab.app"
    if app_bundle.exists():
        return app_bundle
    return dist_dir / executable_name("LaserLab")


def _assert_packaged_codeofreality_diagnostics(record: dict[str, object]) -> None:
    """Fail native qualification if bundled fonts are not visible to the OCR diagnostics."""
    ocr = record.get("ocr", {})
    if not isinstance(ocr, dict) or not isinstance(ocr.get("tesseract"), dict):
        raise RuntimeError("Packaged OCR diagnostics omitted independent Tesseract state")
    font = ocr.get("codeofreality", {})
    expected = set(BRAND_FONT_VARIANTS)
    if not isinstance(font, dict):
        raise RuntimeError("Packaged CodeOfReality OCR diagnostics are missing")
    statuses = font.get("variant_statuses")
    selected = font.get("selected_variants")
    if (
        font.get("selection") != "enabled"
        or font.get("reference_check") != "completed"
        or font.get("total_variants") != len(expected)
        or font.get("verified_variants") != len(expected)
        or not isinstance(selected, list)
        or len(selected) != len(expected)
        or set(selected) != expected
        or not isinstance(statuses, dict)
        or set(statuses) != expected
        or any(value != "verified" for value in statuses.values())
        or font.get("scientific_accuracy_validated") is not False
        or font.get("tesseract_language_model") is not False
    ):
        raise RuntimeError(
            "Packaged CodeOfReality OCR diagnostics did not confirm seven "
            "selected and verified independent reference templates"
        )


def _assert_packaged_selected_references(
    record: dict[str, object], variants: tuple[str, ...], *, command: str,
) -> None:
    """Check frozen output against the reviewed pins, not its own serializer."""
    from laserlab.font_ocr import TEMPLATE_VERSION

    expected = [
        {
            "variant": variant,
            "engine_id": f"codeofreality-template:{variant}",
            "engine_version": TEMPLATE_VERSION,
            "expected_font_sha256": KNOWN_FONT_SHA256[BRAND_FONT_VARIANTS[variant][1]],
        }
        for variant in variants
    ]
    if record.get("selected_references") != expected:
        raise RuntimeError(f"Packaged {command} omitted or misreported the reviewed selected reference identities")


def _assert_packaged_desktop_font_subset(record: object) -> None:
    variants = ("oracle", "symbols-outline")
    if (not isinstance(record, dict) or record.get("selected_variants") != list(variants)
            or record.get("sealed") is not True or record.get("blank_abstained") is not True):
        raise RuntimeError("Packaged GUI did not complete its sealed font-subset analysis")
    _assert_packaged_selected_references(record, variants, command="GUI")


def _assert_packaged_template_attempts(
    record: dict[str, object], *, blank: bool, variants: tuple[str, ...] = tuple(BRAND_FONT_VARIANTS)
) -> None:
    """Verify actual template execution, not empirical recognition accuracy."""
    _assert_packaged_selected_references(record, variants, command="font-ocr")
    attempts = record.get("attempts")
    expected = [f"codeofreality-template:{variant}" for variant in variants]
    if (
        not isinstance(attempts, list)
        or any(not isinstance(item, dict) for item in attempts)
        or [item.get("engine_id") for item in attempts] != expected
    ):
        raise RuntimeError("Packaged font OCR did not return exactly the requested templates in order: "
                           + ", ".join(variants))
    for item in attempts:
        settings = item.get("settings")
        if (
            item.get("available") is not True
            or "failure_reason" not in item
            or item["failure_reason"] is not None
            or "text" not in item
            or "confidence" not in item
            or item["confidence"] is not None
            or not isinstance(settings, dict)
            or "language" not in settings
            or settings["language"] is not None
            or "script" not in settings
            or settings["script"] is not None
        ):
            raise RuntimeError("Packaged font OCR attempt failed or reported misleading metadata")
        if blank and (item["text"] not in (None, "") or item.get("character_boxes") or item.get("word_boxes")):
            raise RuntimeError("Packaged font OCR unexpectedly accepted a blank control")


def _smoke_template_execution(cli_product: Path, cwd: Path) -> None:
    from PIL import Image, ImageDraw

    # Synthetic inputs only; do not use or persist participant recordings.
    blank = Image.new("L", (128, 128), 0)
    shape = blank.copy()
    draw = ImageDraw.Draw(shape)
    draw.line([(36, 92), (64, 30), (92, 92)], fill=255, width=6)
    draw.line([(48, 66), (80, 66)], fill=255, width=6)
    env = os.environ.copy()
    env.pop("LASERLAB_BRAND_FONT_PATH", None)  # Qualify the packaged font, not a host override.
    fixtures = (("blank", blank), ("shape", shape))
    for name, image in fixtures:
        path = cwd / f"template-smoke-{name}.png"
        image.save(path)
        result = subprocess.run(
            [str(cli_product), "font-ocr", "--image", str(path), "--variant", "all"],
            cwd=cwd, env=env, check=True, timeout=120, capture_output=True, text=True,
        )
        _assert_packaged_template_attempts(json.loads(result.stdout), blank=name == "blank")

    path = cwd / "template-smoke-blank.png"
    subset = CLI_SMOKE_VARIANTS
    command = [str(cli_product), "font-ocr", "--image", str(path), "--variant"]
    result = subprocess.run(
        [*command, ",".join(subset)], cwd=cwd, env=env, check=True,
        timeout=120, capture_output=True, text=True,
    )
    _assert_packaged_template_attempts(json.loads(result.stdout), blank=True, variants=subset)
    invalid = subprocess.run(
        [*command, "all,oracle"], cwd=cwd, env=env, check=False,
        timeout=120, capture_output=True, text=True,
    )
    if invalid.returncode != 2 or invalid.stdout.strip() or "Unknown CodeOfReality font selection" not in invalid.stderr:
        raise RuntimeError("Packaged font OCR did not reject a subset that mixes 'all' with a font")


def _assert_packaged_font_calibration(record: dict[str, object]) -> None:
    """Require positive software witnesses without imposing a footage accuracy gate."""
    _assert_packaged_selected_references(record, CLI_SMOKE_VARIANTS, command="font-calibrate")
    rows = record.get("variants")
    if (
        record.get("purpose") != "synthetic-font-self-consistency-only"
        or record.get("independent_laser_capture_count") != 0
        or record.get("empirical_accuracy_validated") is not False
        or record.get("evaluated_variants") != len(CLI_SMOKE_VARIANTS)
        or not isinstance(rows, list)
        or any(not isinstance(row, dict) for row in rows)
        or tuple(row.get("variant") for row in rows) != CLI_SMOKE_VARIANTS
    ):
        raise RuntimeError("Packaged font calibration did not report the requested synthetic subset")
    for row in rows:
        if (
            row.get("status") != "evaluated"
            or not isinstance(row.get("correct_matches"), int) or row["correct_matches"] <= 0
            or row.get("failed_attempts") != 0
            or row.get("negative_control_failed_attempts") != 0
            or row.get("negative_control_count") != 3
        ):
            raise RuntimeError("Packaged font calibration lacked a positive witness or complete synthetic controls")


def _smoke_template_calibration(cli_product: Path, cwd: Path) -> None:
    env = os.environ.copy()
    env.pop("LASERLAB_BRAND_FONT_PATH", None)
    check = subprocess.run(
        [str(cli_product), "font-calibrate", "--variant", ",".join(CLI_SMOKE_VARIANTS)],
        cwd=cwd, env=env, check=True, timeout=120, capture_output=True, text=True,
    )
    _assert_packaged_font_calibration(json.loads(check.stdout))


def _assert_packaged_symbol_controls(record: dict[str, object]) -> None:
    """Check a synthetic tie and an unavailable blank are not pooled as two distances."""
    _assert_packaged_selected_references(record, CLI_SMOKE_VARIANTS, command="symbol-compare")
    rows = record.get("font_attempts")
    if (
        not isinstance(rows, list)
        or any(not isinstance(row, dict) for row in rows)
        or tuple(row.get("variant") for row in rows) != CLI_SMOKE_VARIANTS
        or "tesseract" not in record or record["tesseract"] is not None
    ):
        raise RuntimeError("Packaged symbol comparison did not preserve the template subset without Tesseract")
    for row in rows:
        for role in ("laser", "reported_symbol"):
            attempt = row.get(role)
            if (not isinstance(attempt, dict) or attempt.get("available") is not True
                    or attempt.get("engine_id") != f"codeofreality-template:{row['variant']}"
                    or attempt.get("failure_reason") is not None):
                raise RuntimeError("Packaged symbol comparison omitted a requested template attempt")
    controls = record.get("control_comparisons") or []
    summary = record.get("control_summary") or {}
    if (
        len(controls) != 2
        or controls[0]["comparison"]["status"] != "unavailable"
        or controls[0]["difference_in_normalized_pixel_distance"] is not None
        or controls[1]["comparison"]["status"] != "measured"
        or controls[1]["difference_in_normalized_pixel_distance"] != 0
        or summary.get("measured_control_count") != 1
        or summary.get("unavailable_control_count") != 1
        or summary.get("laser_equal_to_control_count") != 1
        or record.get("matched_negative_controls") != 0
        or record.get("independent_replicates") != 0
        or record.get("statistical_significance_estimated") is not False
    ):
        raise RuntimeError("Packaged symbol comparison confused unavailable controls, ties, or evidence claims")


def _smoke_symbol_controls(cli_product: Path, cwd: Path) -> None:
    # Reuse the temporary synthetic fixtures from _smoke_template_execution.
    shape = str(cwd / "template-smoke-shape.png")
    blank = str(cwd / "template-smoke-blank.png")
    env = os.environ.copy()
    env.pop("LASERLAB_BRAND_FONT_PATH", None)
    check = subprocess.run(
        [str(cli_product), "symbol-compare", "--laser-image", shape, "--reported-symbol-image", shape,
         "--control-laser-image", blank, "--control-laser-image", shape,
         "--variant", ",".join(CLI_SMOKE_VARIANTS), "--no-tesseract"],
        cwd=cwd, env=env, check=True, timeout=120, capture_output=True, text=True,
    )
    _assert_packaged_symbol_controls(json.loads(check.stdout))


def _assert_packaged_build_identity(
    observed: object, expected: dict[str, object] | None, *, product: str,
) -> None:
    if expected is not None and observed != expected:
        raise RuntimeError(f"Packaged {product} diagnostics omitted or misreported the embedded build identity")


def _smoke_linux_gui_without_log(gui_executable: Path, cwd: Path) -> None:
    """Qualify the packaged startup path when the normal log cannot open."""

    state_home = cwd / "laserlab-smoke-state"
    log_dir = state_home / "laserlab" / "logs"
    log_dir.parent.mkdir(parents=True)
    # A file in place of the directory is an unwritable path even as root.
    log_dir.touch()
    env = os.environ.copy()
    env["XDG_STATE_HOME"] = str(state_home)
    result = subprocess.run(
        [str(gui_executable), "--smoke"], cwd=cwd, env=env,
        check=False, timeout=60, capture_output=True, text=True,
    )
    if result.returncode != 0 or "LaserLab GUI smoke OK" not in result.stdout:
        raise RuntimeError(f"Packaged Linux GUI failed to launch without a saved log (exit {result.returncode})")
    if "LaserLab will continue without a saved log." not in result.stderr:
        raise RuntimeError("Packaged Linux GUI did not report the diagnostic log fallback")
    if str(state_home) in result.stdout or str(state_home) in result.stderr:
        raise RuntimeError("Packaged Linux GUI exposed the unusable state path")
    print("LaserLab packaged Linux GUI rendered without a writable diagnostic log")


def _smoke(
    gui_product: Path, cli_product: Path, *, fonts_included: bool = False,
    build_identity: dict[str, object] | None = None,
) -> None:
    gui_executable = gui_product
    if gui_product.suffix == ".app":
        gui_executable = gui_product / "Contents" / "MacOS" / "LaserLab"
    with tempfile.TemporaryDirectory(prefix="laserlab-release-smoke-") as temporary:
        unrelated_cwd = Path(temporary)
        subprocess.run([str(gui_executable), "--smoke"], cwd=unrelated_cwd, check=True, timeout=60)
        if sys.platform.startswith("linux"):
            _smoke_linux_gui_without_log(gui_executable, unrelated_cwd)
        subprocess.run([str(gui_executable), "--smoke-resources"], cwd=unrelated_cwd, check=True, timeout=60)
        subprocess.run([str(gui_executable), "--smoke-demo"], cwd=unrelated_cwd, check=True, timeout=120)
        subprocess.run([str(gui_executable), "--smoke-first-run"], cwd=unrelated_cwd, check=True, timeout=150)
        subprocess.run([str(gui_executable), "--smoke-ocr-controls"], cwd=unrelated_cwd, check=True, timeout=300)
        subprocess.run([str(cli_product), "--help"], cwd=unrelated_cwd, check=True, timeout=60)
        details = subprocess.run([str(cli_product), "build-info"], cwd=unrelated_cwd, check=True,
                                 capture_output=True, text=True, timeout=60)
        if details.stdout.splitlines() != build_info_lines(__version__, build_identity):
            raise RuntimeError("Packaged CLI build details do not match the release")
        if fonts_included:
            font_smoke_env = os.environ.copy()
            font_smoke_env["QT_QPA_PLATFORM"] = "offscreen"
            font_result = subprocess.run(
                [str(gui_executable), "--smoke-fonts"],
                cwd=unrelated_cwd, env=font_smoke_env, check=False, timeout=120,
            )
            font_report_path = unrelated_cwd / "laserlab-font-smoke.json"
            if not font_report_path.is_file():
                raise RuntimeError(
                    f"Packaged GUI font smoke exited {font_result.returncode} without its diagnostic record"
                )
            font_report = json.loads(font_report_path.read_text(encoding="utf-8"))
            if font_result.returncode != 0 or font_report.get("status") != "passed":
                # Only build identity and font/Qt facts; no experiment data.
                raise RuntimeError("Packaged GUI font smoke failed: " + json.dumps(font_report, sort_keys=True))
            _assert_packaged_build_identity(font_report.get("build_identity"), build_identity, product="GUI")
            _assert_packaged_desktop_font_subset(font_report.get("desktop_font_subset"))
            checked = subprocess.run(
                [str(cli_product), "font-verify", "--require-all"],
                cwd=unrelated_cwd, check=True, timeout=120,
                capture_output=True, text=True,
            )
            qualification = json.loads(checked.stdout)
            if (
                qualification.get("total_variants") != len(BRAND_FONT_VARIANTS)
                or qualification.get("verified_variants") != len(BRAND_FONT_VARIANTS)
                or qualification.get("all_verified") is not True
                or qualification.get("scientific_accuracy_validated") is not False
            ):
                raise RuntimeError("Packaged CodeOfReality OCR reference qualification failed")
        # Exercise the opt-in packaged matcher status independently of the
        # optional Tesseract installation (which can be absent on clean hosts).
        diagnostic_env = os.environ.copy()
        if fonts_included:
            diagnostic_env["LASERLAB_FONT_OCR_VARIANTS"] = "all"
        diagnostics = subprocess.run(
            [str(cli_product), "diagnostics", "--format", "json"],
            cwd=unrelated_cwd,
            env=diagnostic_env,
            check=True,
            timeout=120 if fonts_included else 60,
            capture_output=True,
            text=True,
        )
        record = json.loads(diagnostics.stdout)
        _assert_packaged_build_identity(record.get("runtime", {}).get("build_identity"), build_identity, product="CLI")
        if fonts_included:
            _assert_packaged_codeofreality_diagnostics(record)
            _smoke_template_execution(cli_product, unrelated_cwd)
            _smoke_template_calibration(cli_product, unrelated_cwd)
            _smoke_symbol_controls(cli_product, unrelated_cwd)
        fixtures = record.get("fixtures", {})
        if not fixtures.get("catalog_valid") or fixtures.get("bundled_file_count") != fixtures.get("redistributable_count"):
            raise RuntimeError("Packaged diagnostics did not find every bundled fixture")
        pack = unrelated_cwd / "synthetic-probes"
        report_path = unrelated_cwd / "benchmark.json"
        subprocess.run([str(cli_product), "benchmark", "generate", "--output", str(pack)], cwd=unrelated_cwd, check=True, timeout=60)
        subprocess.run([str(cli_product), "benchmark", "run", "--pack", str(pack), "--output", str(report_path)],
                       cwd=unrelated_cwd, check=True, timeout=60)
        benchmark = json.loads(report_path.read_text(encoding="utf-8"))
        if benchmark.get("case_count") != 10 or benchmark.get("probe_count") != 40 or benchmark.get("empirical_capture_count") != 0:
            raise RuntimeError("Packaged synthetic benchmark did not preserve its scope")


def _write_archive(bundle_dir: Path, archive_path: Path) -> None:
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(bundle_dir.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(bundle_dir.parent))


def build_release(output_dir: Path, target: str, *, release_tag: str | None = None) -> Path:
    if target not in VALID_TARGETS:
        raise ValueError(f"Unsupported release target: {target}")
    if target != default_target():
        raise ValueError("The native target must match the build host's operating system and architecture.")
    context = _release_context(release_tag)
    identity = f"v{__version__}"
    if context["build_channel"] == "candidate":
        identity += f"-candidate-{str(context['source_revision'])[:12]}"
    bundle_name = f"LaserLab-{identity}-{target}"
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if output_dir.is_relative_to(ROOT) and _git("check-ignore", "--", str(output_dir), allow_missing=True) == "":
        raise ValueError("Choose an ignored output directory such as dist, or a directory outside the checkout.")
    bundle_dir = output_dir / bundle_name
    archive_path = output_dir / f"{bundle_name}.zip"
    checksum_path = output_dir / f"{archive_path.name}.sha256"
    if any(path.exists() for path in (bundle_dir, archive_path, checksum_path)):
        raise FileExistsError("Release outputs already exist. Choose a fresh output directory; existing outputs are preserved.")
    build_parent = ROOT / "build"
    if build_parent.resolve() != ROOT / "build":
        raise ValueError("The release build directory must remain inside the checkout.")
    build_parent.mkdir(exist_ok=True)
    build_root = Path(tempfile.mkdtemp(prefix=f"release-{target}-", dir=build_parent))
    dist_dir = build_root / "pyinstaller"
    work_dir = build_root / "work"
    spec_dir = build_root / "spec"
    dist_dir.mkdir(parents=True)
    work_dir.mkdir(parents=True)
    spec_dir.mkdir(parents=True)
    media_dir = _stage_resources(build_root)
    fonts_dir = _stage_authorized_fonts(build_root)
    build_identity = {key: context[key] for key in ("version", "source_revision", "build_channel")}
    build_identity["target"] = target
    identity_file = build_root / BUILD_IDENTITY_RESOURCE
    identity_file.write_text(json.dumps(build_identity, sort_keys=True) + "\n", encoding="utf-8")

    _run(_pyinstaller_command("laserlab_launcher.py", "LaserLab", dist_dir, work_dir / "gui", spec_dir, True,
                              media_dir=media_dir, fonts_dir=fonts_dir, identity_file=identity_file))
    _run(_pyinstaller_command("laserlab_cli_launcher.py", "LaserLabCLI", dist_dir, work_dir / "cli", spec_dir, False,
                              media_dir=media_dir, fonts_dir=fonts_dir, identity_file=identity_file))

    gui_product = _gui_product(dist_dir)
    cli_product = dist_dir / executable_name("LaserLabCLI")
    for product in (gui_product, cli_product):
        if not product.exists():
            raise FileNotFoundError(f"PyInstaller product missing: {product}")
    _smoke(gui_product, cli_product, fonts_included=fonts_dir is not None, build_identity=build_identity)
    _assert_source_unchanged(context)

    bundle_dir.mkdir()
    _copy_product(gui_product, bundle_dir / gui_product.name)
    _copy_product(cli_product, bundle_dir / cli_product.name)
    shutil.copy2(ROOT / "README.md", bundle_dir / "README.md")
    shutil.copy2(ROOT / "LICENSE", bundle_dir / "LICENSE")
    shutil.copytree(media_dir, bundle_dir / "sample_media")
    if fonts_dir is not None:
        shutil.copytree(fonts_dir, bundle_dir / "fonts")
    (bundle_dir / "BUILD-INFO.json").write_text(
        json.dumps(
            {
                **context,
                "target": target,
                "python": platform.python_version(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "built_at_utc": datetime.now(timezone.utc).isoformat(),
                "checksums_file": "SHA256SUMS",
                "bundled_codeofreality_font_count": (len(BRAND_FONT_VARIANTS) if fonts_dir is not None else 0),
                "font_redistribution_attested_by_release_builder": fonts_dir is not None,
                "codeofreality_distribution_record": (
                    str(VENDORED_FONT_ATTESTATION)
                    if fonts_dir is not None and not os.environ.get("LASERLAB_RELEASE_FONTS_DIR", "").strip()
                    else None
                ),
                "qualification": "headless startup/resources/demo/diagnostics/benchmark; native UI acceptance is separate",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    with (bundle_dir / "SHA256SUMS").open("x", encoding="utf-8", newline="\n") as handle:
        for path in sorted(bundle_dir.rglob("*")):
            if path.is_file() and path != bundle_dir / "SHA256SUMS":
                handle.write(f"{_sha256(path)}  {path.relative_to(bundle_dir).as_posix()}\n")
    _assert_source_unchanged(context)
    _write_archive(bundle_dir, archive_path)
    _assert_source_unchanged(context)
    with checksum_path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(f"{_sha256(archive_path)}  {archive_path.name}\n")
    print(f"Built and verified {archive_path}")
    return archive_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    parser.add_argument("--target", choices=sorted(VALID_TARGETS), default=default_target())
    parser.add_argument("--release-tag", help="Optional matching v<version> tag at this exact commit; untagged builds are candidates.")
    args = parser.parse_args()
    archive = build_release(args.output_dir, args.target, release_tag=args.release_tag)
    if os.environ.get("GITHUB_OUTPUT"):
        info = json.loads((archive.with_suffix("") / "BUILD-INFO.json").read_text(encoding="utf-8"))
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"prerelease={str(info['build_channel'] != 'release').lower()}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
