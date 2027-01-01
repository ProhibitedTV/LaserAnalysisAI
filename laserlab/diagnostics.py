"""Privacy-preserving diagnostics and support logging for LaserLab."""

from __future__ import annotations

import io
import json
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from importlib import metadata
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType
from typing import Any, Callable

from . import __version__
from .runtime import resource_path


DIAGNOSTIC_SCHEMA = "laserlab.diagnostics"
DIAGNOSTIC_SCHEMA_VERSION = 1
PATH_REDACTION_VERSION = "filesystem-paths-v2"
SUPPORT_LOG_BYTES = 256 * 1024
BUILD_IDENTITY_RESOURCE = "laserlab-build-identity.json"
_LOGGER_NAME = "laserlab"
_FIXED_ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "numpy": ("numpy",),
    "opencv": (
        "opencv-python",
        "opencv-python-headless",
        "opencv-contrib-python",
        "opencv-contrib-python-headless",
    ),
    "PyQt5": ("PyQt5",),
    "pytesseract": ("pytesseract",),
}


def get_state_dir() -> Path:
    """Return the platform-appropriate per-user LaserLab state directory."""

    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Local") / "LaserLab"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "LaserLab"
    base = os.environ.get("XDG_STATE_HOME")
    return (Path(base) if base else Path.home() / ".local" / "state") / "laserlab"


def get_log_path() -> Path:
    """Return the default rotating application log path without creating it."""

    return get_state_dir() / "logs" / "laserlab.log"


class _RedactingFormatter(logging.Formatter):
    converter = time.gmtime

    def format(self, record: logging.LogRecord) -> str:
        return _redact_text(super().format(record))


def configure_logging(
    log_path: str | os.PathLike[str] | None = None,
    *,
    level: int = logging.INFO,
    max_bytes: int = 1_000_000,
    backup_count: int = 3,
    install_hook: bool = True,
) -> logging.Logger:
    """Configure LaserLab's rotating, path-redacting application log."""

    path = Path(log_path) if log_path is not None else get_log_path()
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False

    managed = [item for item in logger.handlers if getattr(item, "_laserlab_managed", False)]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        resolved = str(path.resolve())
        selected = next((item for item in managed if getattr(item, "baseFilename", None) == resolved), None)
        if selected is None:
            selected = RotatingFileHandler(
                path,
                maxBytes=max(1, int(max_bytes)),
                backupCount=max(0, int(backup_count)),
                encoding="utf-8",
            )
        file_unavailable = False
    except (OSError, RuntimeError):
        # Logging is optional. Filesystem failures must not prevent startup,
        # and neither the warning nor the console should leak local paths.
        selected = next((item for item in managed if getattr(item, "_laserlab_fallback", False)), None)
        file_unavailable = selected is None
        if selected is None:
            selected = logging.StreamHandler(sys.stderr) if sys.stderr is not None else logging.NullHandler()
            selected._laserlab_fallback = True  # type: ignore[attr-defined]

    for item in managed:
        if item is not selected:
            logger.removeHandler(item)
            item.close()
    selected._laserlab_managed = True  # type: ignore[attr-defined]
    if selected not in logger.handlers:
        logger.addHandler(selected)
    selected.setLevel(level)
    selected.setFormatter(
        _RedactingFormatter("%(asctime)sZ %(levelname)s %(name)s: %(message)s", "%Y-%m-%dT%H:%M:%S")
    )
    if file_unavailable:
        logger.warning("The application log is not writable. LaserLab will continue without a saved log.")
    if install_hook:
        install_exception_hook(logger)
    return logger


def install_exception_hook(logger: logging.Logger | None = None) -> Callable[..., Any]:
    """Log uncaught exceptions and retain the behavior of the previous hook."""

    logger = logger or logging.getLogger(_LOGGER_NAME)
    current = sys.excepthook
    if getattr(current, "_laserlab_exception_hook", False):
        return current

    previous = current

    def laserlab_exception_hook(
        exc_type: type[BaseException],
        exc_value: BaseException,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if not issubclass(exc_type, KeyboardInterrupt):
                logger.critical("Uncaught exception", exc_info=(exc_type, exc_value, traceback))
        finally:
            previous(exc_type, exc_value, traceback)

    laserlab_exception_hook._laserlab_exception_hook = True  # type: ignore[attr-defined]
    laserlab_exception_hook._laserlab_previous_hook = previous  # type: ignore[attr-defined]
    sys.excepthook = laserlab_exception_hook
    return laserlab_exception_hook


def collect_diagnostics(experiment_dir: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Collect a JSON-safe support record without reading experiment contents."""

    record: dict[str, Any] = {
        "schema": DIAGNOSTIC_SCHEMA,
        "schema_version": DIAGNOSTIC_SCHEMA_VERSION,
        "timestamp_utc": _utc_now(),
        "laserlab_version": __version__,
        "runtime": {
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "frozen": bool(getattr(sys, "frozen", False)),
            "entrypoint": _entrypoint_kind(),
            "platform": platform.platform(),
            "machine": platform.machine() or "unknown",
            "build_identity": embedded_build_identity(),
        },
        "dependencies": {name: _dependency_record(distributions) for name, distributions in _DEPENDENCIES.items()},
        "native_runtime": {"opencv_import": _opencv_import_record()},
        "ocr": {
            "optional": True,
            "required_for_core_analysis": False,
            "tesseract": _tesseract_record(),
            "codeofreality": _codeofreality_record(),
        },
        "fixtures": _fixture_record(),
        "experiment": _experiment_record(experiment_dir),
        "privacy": {
            "paths_redacted": True,
            "path_redaction_version": PATH_REDACTION_VERSION,
            "manifest_read": False,
            "source_media_included": False,
        },
    }
    redacted = _redact_value(record)
    json.dumps(redacted, allow_nan=False)
    return redacted


def export_support_bundle(
    output_path: str | os.PathLike[str],
    experiment_dir: str | os.PathLike[str] | None = None,
) -> Path:
    """Create a deterministic, media-free support ZIP without overwriting files."""

    destination = Path(output_path)
    exists_message = "A file already exists at that destination. Choose a new filename for the support bundle."
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(exists_message)
    destination.parent.mkdir(parents=True, exist_ok=True)
    diagnostics = collect_diagnostics(experiment_dir)
    diagnostic_bytes = (
        json.dumps(diagnostics, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    ).encode("utf-8")

    members: list[tuple[str, bytes]] = [("diagnostics.json", diagnostic_bytes)]
    log_path = get_log_path()
    try:
        if log_path.is_file():
            recent_log = _read_recent_log(log_path)
            if recent_log:
                members.append(("laserlab.log", _redact_text(recent_log).encode("utf-8")))
    except OSError:
        pass

    # Finish the bounded diagnostics/log archive before creating its destination.
    # Support export deliberately does not read manifests or capture sources to
    # decide which existing files are safe to replace: it replaces none of them.
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, content in sorted(members):
            info = zipfile.ZipInfo(name, date_time=_FIXED_ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o600 << 16
            bundle.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    try:
        stream = destination.open("xb")
    except FileExistsError:
        # Exclusive creation also protects a file created after the preflight.
        raise FileExistsError(exists_message) from None
    try:
        with stream:
            stream.write(archive.getvalue())
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return destination


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _entrypoint_kind() -> str:
    if not bool(getattr(sys, "frozen", False)):
        return "source"
    executable_name = Path(sys.executable).stem.lower()
    return "cli" if executable_name.endswith("cli") else "gui"


def embedded_build_identity() -> dict[str, str] | None:
    """Report only the frozen executable's bounded, allowlisted build fields."""
    root = getattr(sys, "_MEIPASS", None)
    if not getattr(sys, "frozen", False) or not root:
        return None
    # Deliberately ignore the working directory, resource overrides, and a
    # neighboring BUILD-INFO.json that might belong to a different binary.
    resource = Path(root) / BUILD_IDENTITY_RESOURCE
    if resource.is_symlink() or not resource.is_file():
        return None
    try:
        with resource.open("rb") as handle:
            raw = handle.read(4097)
        if len(raw) > 4096:
            return None
        record = json.loads(raw)
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(record, dict) or record.get("version") != __version__:
        return None
    revision, target, channel = (record.get(key) for key in ("source_revision", "target", "build_channel"))
    if (not isinstance(revision, str) or re.fullmatch(r"[a-f0-9]{40}", revision) is None
            or target not in ("windows-x86_64", "linux-x86_64", "macos-x86_64", "macos-arm64")
            or channel not in ("candidate", "release", "prerelease")):
        return None
    return {"version": __version__, "source_revision": revision, "target": target, "build_channel": channel}


def build_info_lines(version: str, identity: dict[str, str] | None) -> list[str]:
    """Format the version and allowlisted embedded identity for sharing."""
    lines = [f"LaserLab {version}"]
    if identity:
        lines.extend([
            f"Build: {identity['build_channel']} / {identity['target']}",
            f"Source revision: {identity['source_revision']}",
        ])
    else:
        lines.append("Source revision: not recorded")
    return lines


def _opencv_import_record() -> dict[str, Any]:
    """Probe Linux OpenCV in a child process so native loader errors cannot crash System Check.

    Never export the child process stderr: it can contain private paths.
    Packaged executables cannot be invoked using Python's -c flag.
    """
    if sys.platform != "linux":
        return {"status": "not_checked", "reason": "linux_source_only"}
    if getattr(sys, "frozen", False):
        return {"status": "not_checked", "reason": "packaged_executable"}
    if not sys.executable:
        return {"status": "probe_failed"}

    try:
        result = subprocess.run(
            [sys.executable, "-c", "import cv2"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=10,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"status": "probe_failed"}

    if result.returncode == 0:
        return {"status": "available"}

    error = result.stderr or b""
    if isinstance(error, bytes):
        error = error.decode("utf-8", errors="replace")
    shared_library_missing = any(
        marker in error.lower()
        for marker in (
            "cannot open shared object file",
            "undefined symbol",
            "error while loading shared libraries",
        )
    )
    if shared_library_missing:
        failure = "shared_library_load_failed"
    elif result.returncode < 0:
        failure = "native_process_terminated"
    else:
        failure = "import_failed"
    return {"status": "failed", "failure": failure, "exit_code": result.returncode}

def _dependency_record(distributions: tuple[str, ...]) -> dict[str, Any]:
    for distribution in distributions:
        try:
            version = metadata.version(distribution)
        except metadata.PackageNotFoundError:
            continue
        except Exception as exc:  # pragma: no cover - package metadata backends vary
            return {"available": False, "version": None, "status": "probe_failed", "failure": type(exc).__name__}
        return {"available": True, "version": str(version), "status": "available"}
    return {"available": False, "version": None, "status": "unavailable"}


def _codeofreality_record() -> dict[str, Any]:
    """Report configured glyph matcher and local reference readiness without paths.

    Tesseract's English traineddata and the optional CodeOfReality font-template
    matcher are separate engines. An enabled preference does not prove that
    any glyph was recognized or even that the selected fonts are installed.
    """
    from .branding import BRAND_FONT_VARIANTS
    from .font_ocr import FONT_OCR_ENV, configured_font_ocr_adapters
    from .font_qualification import inspect_font_resources

    requested = bool(os.environ.get(FONT_OCR_ENV, "").strip())
    selected = [adapter.variant for adapter in configured_font_ocr_adapters()]
    selection = "enabled" if selected else ("invalid_selection" if requested else "disabled")
    record: dict[str, Any] = {
        "selection": selection,
        "selected_variants": selected,
        "reference_check": "not_checked",
        "verified_variants": 0,
        "total_variants": len(BRAND_FONT_VARIANTS),
        "variant_statuses": {},
        "scientific_accuracy_validated": False,
        "tesseract_language_model": False,
    }
    try:
        check = inspect_font_resources()
    except Exception:
        # Do not serialize exception messages: font loader errors can include
        # absolute paths, and this record is included in redacted support ZIPs.
        record["reference_check"] = "failed"
        return record
    record["reference_check"] = "completed"
    record["verified_variants"] = int(check["verified_variants"])
    record["variant_statuses"] = {
        item["variant"]: item["status"] for item in check["fonts"]
    }
    return record


def _tesseract_record() -> dict[str, Any]:
    executable = shutil.which("tesseract")
    if not executable:
        return {"available": False, "version": None, "status": "unavailable", "failure": "executable not found"}
    try:
        result = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"available": False, "version": None, "status": "probe_failed", "failure": "version probe timed out"}
    except Exception as exc:
        return {"available": False, "version": None, "status": "probe_failed", "failure": type(exc).__name__}

    output = (result.stdout or result.stderr or "").strip().splitlines()
    if result.returncode != 0:
        return {
            "available": False,
            "version": None,
            "status": "probe_failed",
            "failure": f"version probe exited with code {result.returncode}",
        }
    version = output[0].strip() if output else "unknown"
    return {"available": True, "version": version, "status": "available", "failure": None}


def _fixture_record() -> dict[str, Any]:
    try:
        from .fixtures import FIXTURE_CATALOG, validate_fixture_catalog

        media_dir = _fixture_media_dir()
        redistributable = [item for item in FIXTURE_CATALOG if item.get("redistributable")]
        present_count = sum(
            1 for item in redistributable if item.get("filename") and (media_dir / str(item["filename"])).is_file()
        )
        errors = validate_fixture_catalog(media_dir, require_bundled_files=True)
        return {
            "catalog_count": len(FIXTURE_CATALOG),
            "redistributable_count": len(redistributable),
            "bundled_file_count": present_count,
            "bundled_manifest_present": (media_dir / "fixture_manifest.json").is_file(),
            "catalog_valid": not errors,
            "validation_error_count": len(errors),
            "validation_errors": errors,
        }
    except Exception as exc:
        return {
            "catalog_count": 0,
            "redistributable_count": 0,
            "bundled_file_count": 0,
            "bundled_manifest_present": False,
            "catalog_valid": False,
            "validation_error_count": 1,
            "validation_errors": [f"fixture validation failed: {type(exc).__name__}"],
        }


def _fixture_media_dir() -> Path:
    return resource_path("sample_media")


def _experiment_record(experiment_dir: str | os.PathLike[str] | None) -> dict[str, Any]:
    if experiment_dir is None:
        return {"provided": False, "exists": False, "manifest_present": False}
    try:
        path = Path(experiment_dir).expanduser()
        return {
            "provided": True,
            "exists": path.exists(),
            "manifest_present": (path / "manifest.json").is_file() if path.is_dir() else False,
        }
    except (OSError, TypeError, ValueError):
        return {"provided": True, "exists": False, "manifest_present": False, "status": "probe_failed"}


def _read_recent_log(path: Path, limit: int = SUPPORT_LOG_BYTES) -> str:
    with path.open("rb") as handle:
        size = path.stat().st_size
        if size > limit:
            handle.seek(size - limit)
            handle.readline()
        return handle.read(limit).decode("utf-8", errors="replace")


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return _redact_text(value)
    if isinstance(value, dict):
        return {_redact_text(str(key)): _redact_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_value(item) for item in value]
    return value


def _redact_text(value: str) -> str:
    # Preserve useful root categories, but never retain private descendants.
    roots = _redaction_roots()

    def path_label(path: str) -> str:
        marker = re.match(r"<(HOME|TEMP|INSTALL|PATH)>", path)
        if marker:
            return marker.group()
        normalized = path.replace("\\", "/").casefold()
        for root, replacement in roots:
            root = root.replace("\\", "/").rstrip("/").casefold()
            if normalized == root or normalized.startswith(root + "/"):
                return replacement
        return "<PATH>"

    # Respect escaped quotes in Python exception repr and JSON log strings.
    # Also sanitize older masked roots without retaining their descendants.
    file_uri = r"(?i:file:)(?:[\\/]|[A-Za-z]:[\\/])"
    start = rf"(?:{file_uri}|[A-Za-z]:[\\/]|\\\\|/|<(?:HOME|TEMP|INSTALL|PATH)>)"
    redacted = re.sub(
        rf"(?P<quote>[\"'])(?P<path>{start}(?:\\[^\r\n]|(?!(?P=quote))[^\\\r\n])*)(?P=quote)",
        lambda match: match["quote"] + path_label(match["path"]) + match["quote"],
        str(value),
    )
    # Unquoted paths have no reliable end boundary: spaces, apostrophes and '='
    # can all occur in names. Consume the rest of that line rather than guess;
    # error classes and context on surrounding lines remain available.
    tail = r"[^\r\n]*"
    redacted = re.sub(
        rf"(?i)(?<![A-Za-z0-9:/])(?:{file_uri}|[A-Z]:[\\/]|\\\\|/|<(?:HOME|TEMP|INSTALL)>[\\/]|<PATH>[ \\/]){tail}",
        lambda match: path_label(match.group()), redacted,
    )
    return redacted


def _redaction_roots() -> list[tuple[str, str]]:
    candidates: list[tuple[Path, str]] = []
    try:
        candidates.append((Path(__file__).resolve().parents[1], "<INSTALL>"))
    except OSError:
        pass
    for raw, replacement in (
        (getattr(sys, "_MEIPASS", None), "<INSTALL>"),
        (getattr(sys, "prefix", None), "<INSTALL>"),
        (getattr(sys, "base_prefix", None), "<INSTALL>"),
        (Path(sys.executable).parent if sys.executable else None, "<INSTALL>"),
        (tempfile.gettempdir(), "<TEMP>"),
        (Path.home(), "<HOME>"),
    ):
        if raw:
            candidates.append((Path(raw), replacement))

    unique: dict[str, str] = {}
    for path, replacement in candidates:
        raw_text = str(path.expanduser())
        try:
            resolved_text = str(path.expanduser().resolve())
        except (OSError, RuntimeError):
            resolved_text = raw_text
        for text in (raw_text, resolved_text):
            if len(text) > 2:
                unique[text] = replacement
    return sorted(unique.items(), key=lambda item: len(item[0]), reverse=True)


__all__ = [
    "build_info_lines",
    "collect_diagnostics",
    "configure_logging",
    "embedded_build_identity",
    "export_support_bundle",
    "get_log_path",
    "get_state_dir",
    "install_exception_hook",
]
