"""LaserLab community science dashboard."""

from __future__ import annotations

import logging
import math
import os
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from PyQt5.QtCore import QLocale, QThread, Qt, QUrl, pyqtSignal
from PyQt5.QtGui import QCloseEvent, QDesktopServices, QFont, QFontDatabase, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QAction,
    QActionGroup,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QInputDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from laserlab import __version__, app_api
from laserlab.branding import (
    BRAND_FONT_VARIANTS, BRAND_STYLED_VARIANTS, BRAND_WORDMARK,
    brand_font_path, install_local_fonts, load_brand_font,
)
from laserlab.font_ocr import FONT_OCR_ENV, configured_font_ocr_adapters
from laserlab.font_qualification import inspect_font_resources
from laserlab.artifacts import IMAGE_EXTENSIONS, checked_image_artifact, load_json
from laserlab.capture_inference import sample_class, source_class_label
from laserlab.evidence_note import candidate_evidence_note, explicitly_unblinded, frame_time_label
from laserlab.report import font_control_html, pair_quality_html
from laserlab.replication import comparison_html
from laserlab.catalog_cache import CatalogCache, refresh_catalog, open_saved_catalog
from laserlab.veilbreak_refresh import LinkComparison, apply_comparison, compare_link, saved_links
from laserlab.diagnostics import (
    _opencv_import_record,
    collect_diagnostics,
    configure_logging,
    export_support_bundle as write_support_bundle,
    get_state_dir,
)
from laserlab.fixtures import list_fixtures
from laserlab.manifest import latest_run_dir, load_manifest
from laserlab.localization import (LANGUAGE_CHOICES, control_hint, is_translatable_label, label as localized_label,
                                   normalize_language_choice, resolved_language, right_to_left)
from laserlab.preferences import (load_preferences, remember_experiment, set_brand_font_variant as save_brand_font_variant,
                                  set_accessibility_preferences, set_interface_language, set_last_source_directory, set_veilbreak_cache_enabled)
from laserlab.runtime import default_experiments_dir
from laserlab.theme import (APPEARANCE_LABELS, TEXT_SCALES, badge_strip_html, dashboard_stylesheet, evidence_tone,
                            normalize_appearance, normalize_text_scale, quality_checklist_html)
from .veilbreak_catalog import VeilbreakCatalogDialog, optical_summary
from .confirmation import ConfirmationDialog
from .walkthrough import HelpDialog, WalkthroughDialog
from .research_exchange import ResearchExchangeDialog


VEILBREAK_API_KEY_PAGE = "https://veilbreak.ai/api-access"
SUPPORT_PAGE = "https://github.com/ProhibitedTV/LaserAnalysisAI/wiki/Troubleshooting"
ISSUE_FORMS_PAGE = "https://github.com/ProhibitedTV/LaserAnalysisAI/issues/new/choose"


LOGGER = logging.getLogger("laserlab.gui")


def _unblinded_font_summary_html(report: dict[str, Any] | None) -> str:
    # Despite permissive legacy defaults elsewhere, never show source-class
    # counts without an explicit, affirmative unblinding flag on this report.
    if not isinstance(report, dict):
        return ""
    state = report.get("review_state")
    if not isinstance(state, dict) or state.get("unblinded") is not True:
        return ""
    try:
        return font_control_html(report.get("font_control_summary"))
    except (KeyError, TypeError):
        return ""  # An old or incomplete report has no usable summary.


def _validate_open_manifest(manifest: dict[str, Any]) -> None:
    """Check data used by the dashboard before changing the active experiment."""
    def mapping(value: Any, field: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError(f"Cannot open experiment: {field} must be an object.")
        return value

    def sequence(value: Any, field: str) -> list[Any]:
        if not isinstance(value, list):
            raise ValueError(f"Cannot open experiment: {field} must be a list.")
        return value

    plan = mapping(manifest.get("analysis_plan", {}), "analysis_plan")
    for field in ("primary_metric", "control_generation", "preprocessing_intensity", "frame_sampling_mode"):
        if field in plan and not isinstance(plan[field], str):
            raise ValueError(f"Cannot open experiment: analysis_plan.{field} must be text.")
    context = mapping(manifest.get("study_context", {}), "study_context")
    try:
        confidence = float(context.get("confidence") or 0.0)
        if not math.isfinite(confidence):
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Cannot open experiment: study_context.confidence must be a finite number.") from None
    for capture in sequence(manifest.get("captures", []), "captures"):
        capture = mapping(capture, "captures entry")
        metadata = mapping(capture.get("metadata", {}), "capture metadata")
        for value, field in ((capture.get("label"), "capture label"),
                             (metadata.get("footage_class"), "capture footage_class")):
            if value is not None and not isinstance(value, str):
                raise ValueError(f"Cannot open experiment: {field} must be text.")
        sequence(capture.get("frames", []), "capture frames")
        sequence(capture.get("provenance_warnings", []), "capture provenance_warnings")
    profiles = mapping(manifest.get("preprocessing_profiles", {}), "preprocessing_profiles")
    for profile in profiles.values():
        profile = mapping(profile, "preprocessing profile")
        sequence(profile.get("variants", []), "preprocessing variants")
    analysis = mapping(manifest.get("psychophysics_analysis") or {}, "psychophysics_analysis")
    mapping(analysis.get("metrics", {}), "psychophysics metrics")
    trials = mapping(manifest.get("psychophysics_trials") or {}, "psychophysics_trials")
    mapping(trials.get("source", {}), "psychophysics source")
    sequence(manifest.get("external_dataset_references", []), "external_dataset_references")
    symbols = mapping(manifest.get("symbol_transcriptions") or {}, "symbol_transcriptions")
    sequence(symbols.get("records", []), "symbol records")
    mapping(manifest.get("outputs", {}), "outputs")


def _validate_open_report(report: dict[str, Any]) -> None:
    """Reject malformed sealed display data before touching the active view."""
    def mapping(value: Any, field: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError(f"Cannot open sealed review: {field} must be an object.")
        return value

    def sequence(value: Any, field: str) -> list[Any]:
        if not isinstance(value, list):
            raise ValueError(f"Cannot open sealed review: {field} must be a list.")
        return value

    def text(value: Any, field: str) -> None:
        if not isinstance(value, str):
            raise ValueError(f"Cannot open sealed review: {field} must be text.")

    def number(value: Any, field: str) -> None:
        try:
            if not math.isfinite(float(0.0 if value is None else value)):
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"Cannot open sealed review: {field} must be a finite number or unset.") from None

    for field in ("review_state", "review_session", "summary", "aggregate_statistics"):
        mapping(report.get(field, {}), field)
    interpretation = mapping(report.get("interpretation", {}), "interpretation")
    for field in ("what_this_means", "what_this_does_not_mean"):
        text(interpretation.get(field, ""), f"interpretation.{field}")
    sequence(report.get("badges", []), "badges")
    for candidate in sequence(report.get("top_candidates", []), "top_candidates"):
        candidate = mapping(candidate, "candidate")
        for field in ("primary_metric_measurement", "detector_family_scores", "ocr_ensemble"):
            mapping(candidate.get(field, {}), field)
        for field in ("primary_metric_score", "structure_score", "persistence_score"):
            number(candidate.get(field), field)
        for value in candidate.get("detector_family_scores", {}).values():
            number(value, "detector family score")
        for field in ("blind_id", "preprocessing_variant", "ocr_text"):
            text(candidate.get(field, ""), field)
        for field in ("review_image_path", "source_path", "processed_path", "roi_overlay_path"):
            if candidate.get(field) is not None:
                text(candidate[field], field)
        annotation = mapping(candidate.get("review_annotation") or {}, "review_annotation")
        for flag in sequence(annotation.get("flags", []), "review flags"):
            text(flag, "review flag")
        text(annotation.get("note", ""), "review note")
        sequence(candidate.get("ocr_attempts", []), "ocr_attempts")
        for roi in sequence(candidate.get("candidate_rois", []), "candidate_rois"):
            roi = mapping(roi, "candidate ROI")
            for field in ("processed_crop_path", "crop_path"):
                if roi.get(field) is not None:
                    text(roi[field], field)


def _ocr_readiness_lines(ocr: dict[str, Any]) -> list[str]:
    """Human-readable, local-only status; these are two separate OCR engines."""
    tesseract = ocr.get("tesseract", {})
    reference = ocr.get("codeofreality", {})
    selected = reference.get("selected_variants", [])
    statuses = reference.get("variant_statuses", {})
    selection = reference.get("selection", "unknown")
    total = reference.get("total_variants", len(BRAND_FONT_VARIANTS))
    verified = reference.get("verified_variants", 0)
    lines = [
        f"Tesseract OCR: {tesseract.get('status', 'unknown')} (optional, defaults to English / eng)",
        f"CodeOfReality template OCR: {selection}",
        f"  Verified local font references: {verified}/{total} ({reference.get('reference_check', 'unknown')})",
        f"  Selected glyph variants: {', '.join(selected) if selected else 'none'}",
    ]
    not_verified = [
        f"{name}: {status}" for name, status in sorted(statuses.items())
        if status != "verified"
    ]
    if not_verified:
        lines.append("  Unverified references: " + "; ".join(not_verified))
    if selection == "invalid_selection":
        lines.append("  Invalid CodeOfReality selection; no template adapters are active.")
    elif selection == "disabled":
        lines.append("  To opt in for the next run: Appearance > Compare CodeOfReality glyphs (experimental).")
    lines.extend([
        "  .ttf glyph references do not replace or train Tesseract's English OCR model.",
        "  Font verification is not experimental accuracy or proof of a decoded language.",
    ])
    return lines


def _saved_ocr_mode_lines(attempts: list[dict[str, Any]]) -> list[str]:
    """Describe engines actually recorded for one candidate, not current settings."""
    templates = [
        attempt for attempt in attempts if isinstance(attempt, dict)
        and str(attempt.get("engine_id", "")).startswith("codeofreality-template:")
    ]
    baseline = [
        attempt for attempt in attempts if isinstance(attempt, dict)
        and attempt.get("engine_id") == "tesseract"
    ]
    lines = [""]
    if baseline:
        languages = sorted({
            str((attempt.get("settings") or {}).get("language") or "unrecorded")
            for attempt in baseline if isinstance(attempt.get("settings") or {}, dict)
        })
        lines.append(
            f"Tesseract baseline: {len(baseline)} attempts; requested language(s): "
            + (", ".join(languages) or "unrecorded")
            + ". This is separate from CodeOfReality template comparisons."
        )
    else:
        lines.append("Tesseract baseline: no attempts recorded for this candidate.")
    if not templates:
        lines.append(
            "CodeOfReality templates: no attempts recorded for this saved candidate."
        )
    else:
        lines.append(f"CodeOfReality templates: {len(templates)} attempts recorded (experimental).")
    return lines


def _saved_font_comparison_lines(attempts: list[dict[str, Any]], provenance: Any) -> list[str]:
    """Display candidate-local outcomes in saved selection order, not live preference order."""
    prefix = "codeofreality-template:"
    by_variant: dict[str, list[dict[str, Any]]] = {}
    for attempt in attempts:
        if not isinstance(attempt, dict):
            continue
        engine = attempt.get("engine_id")
        if isinstance(engine, str) and engine.startswith(prefix):
            by_variant.setdefault(engine[len(prefix):], []).append(attempt)

    selected = None
    if isinstance(provenance, dict) and provenance.get("schema_version") == 1:
        refs = provenance.get("selected_references")
        if isinstance(refs, list) and all(
            isinstance(ref, dict) and isinstance(ref.get("variant"), str)
            and ref["variant"] in BRAND_FONT_VARIANTS for ref in refs
        ):
            selected = list(dict.fromkeys(ref["variant"] for ref in refs))

    lines = ["", "Experimental CodeOfReality reference-shape comparisons (NOT validated decoding):"]
    if selected is None:
        lines.append("  This run did not record which fonts were selected.")
    elif not selected:
        lines.append("  No reference fonts were selected for this run.")
    else:
        lines.append("  Selected for this run: " + ", ".join(selected))

    for variant in dict.fromkeys((selected or []) + list(by_variant)):
        recorded = by_variant.get(variant, [])
        if not recorded:
            lines.append(f"  {variant}: selected, no attempt recorded for this candidate.")
        for attempt in recorded:
            roi = attempt.get("roi_reference") or {}
            roi_id = roi.get("id", "unknown") if isinstance(roi, dict) else "unknown"
            failure = attempt.get("failure_reason")
            if attempt.get("available") is False:
                outcome = "unavailable" + (f" ({str(failure)[:120]})" if failure else "")
            elif failure:
                outcome = "failed"
            elif attempt.get("available") is not True:
                outcome = "availability not recorded"
            elif attempt.get("text"):
                outcome = f"possible glyph match: {str(attempt['text'])[:80]}"
            else:
                outcome = "abstained (no unambiguous glyph match)"
            lines.append(f"  {variant} / ROI {roi_id}: {outcome}")
    return lines


class ApiWorker(QThread):
    finished_ok = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, task: Callable[[], Any]):
        super().__init__()
        self._task = task
        self.result: Any = None
        self.error: str | None = None

    def run(self) -> None:
        try:
            self.result = self._task()
            self.finished_ok.emit(self.result)
        except Exception as exc:  # pragma: no cover - exercised by manual GUI use
            LOGGER.exception("Background task failed")
            self.error = str(exc)
            self.failed.emit(self.error)


class DashboardTabs(QTabWidget):
    def heightForWidth(self, width: int) -> int:
        # QTabWidget otherwise reserves height for hidden pages with wrapped text.
        page = self.currentWidget()
        if page is not None and page.hasHeightForWidth():
            return page.heightForWidth(max(1, width - 4)) + self.tabBar().sizeHint().height() + 4
        return super().heightForWidth(width)


class LabDashboardWindow(QMainWindow):
    """Guided desktop dashboard for community LaserLab experiments."""

    def __init__(self, preferences: dict[str, Any] | None = None):
        super().__init__()
        self.experiment_dir: Path | None = None
        self._pending_reference: dict[str, Any] | None = None
        self.is_demo_experiment = False
        self.latest_report: dict[str, Any] | None = None
        self.worker: ApiWorker | None = None
        self._busy = False
        self.session_comparison: dict[str, Any] | None = None
        self.comparison_directories: list[Path] = []
        self.preferences = preferences if preferences is not None else load_preferences()
        self.appearance = normalize_appearance(self.preferences.get("appearance"))
        self.text_scale = normalize_text_scale(self.preferences.get("text_scale"))
        self._last_quality_lines = None
        self.language_choice = normalize_language_choice(self.preferences.get("interface_language"))
        self.language = resolved_language(self.language_choice, QLocale.system().name())
        self.protocol_presets = app_api.list_protocol_presets()
        self.brand_font_variant = self.preferences.get("brand_font_variant", "classic")
        if self.brand_font_variant != "system" and self.brand_font_variant not in BRAND_FONT_VARIANTS:
            self.brand_font_variant = "classic"
        self.brand_font_family = load_brand_font(self.brand_font_variant)
        self._font_ocr_selection = [adapter.variant for adapter in configured_font_ocr_adapters()]
        self._build_ui()
        self._apply_style()
        self._load_fixtures()
        self._protocol_changed()
        screen = self.screen()
        if screen is None:
            self.resize(1420, 900)
        else:
            work_area = screen.availableGeometry()
            # Leave room for window decorations on small displays. The
            # dashboard scroll area keeps the remaining controls reachable.
            self.resize(min(1420, max(1, work_area.width() - 24)),
                        min(900, max(1, work_area.height() - 48)))

    def _build_ui(self) -> None:
        self.setWindowTitle("LaserLab Community Science")

        file_menu = self.menuBar().addMenu("File")
        open_report = QAction("Open Latest Report", self)
        open_report.triggered.connect(self.open_report_html)
        file_menu.addAction(open_report)
        export_bundle = QAction("Export Review Bundle", self)
        export_bundle.triggered.connect(self.export_bundle)
        file_menu.addAction(export_bundle)
        self.recent_menu = file_menu.addMenu("Open Recent")
        self._refresh_recent_menu()
        file_menu.addSeparator()
        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        appearance_menu = self.menuBar().addMenu("Appearance")
        font_menu = appearance_menu.addMenu("Wordmark font")
        self.brand_font_actions = QActionGroup(self)
        self.brand_font_actions.setExclusive(True)
        for variant, label in [("system", "System default"), *[(key, spec[0]) for key, spec in BRAND_FONT_VARIANTS.items()]]:
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(variant == self.brand_font_variant)
            action.triggered.connect(lambda _checked=False, selected=variant: self.change_brand_font(selected))
            self.brand_font_actions.addAction(action)
            font_menu.addAction(action)
        install_fonts_action = QAction("Install all seven CodeOfReality fonts…", self)
        install_fonts_action.setToolTip(
            "Select a local folder of seven original font files; verifies each SHA-256 before installing."
        )
        install_fonts_action.triggered.connect(self.install_codeofreality_fonts)
        appearance_menu.addAction(install_fonts_action)
        appearance_menu.addSeparator()
        self.experimental_font_ocr = QAction("Compare CodeOfReality glyphs (experimental)", self)
        self.experimental_font_ocr.setCheckable(True)
        self.experimental_font_ocr.setChecked(bool(self._font_ocr_selection))
        self.experimental_font_ocr.setToolTip(
            "Add opt-in reference-shape OCR attempts on the next run; not a validated decoder."
        )
        self.experimental_font_ocr.triggered.connect(self.toggle_experimental_font_ocr)
        appearance_menu.addAction(self.experimental_font_ocr)
        self.font_ocr_options = QAction("OCR reference fonts…", self)
        self.font_ocr_options.setToolTip("Choose which CodeOfReality templates to compare in the next run.")
        self.font_ocr_options.triggered.connect(self.choose_font_ocr_variants)
        appearance_menu.addAction(self.font_ocr_options)

        accessibility = self.menuBar().addMenu("Accessibility")
        themes = accessibility.addMenu("Theme")
        self.theme_actions = QActionGroup(self)
        self.theme_actions.setExclusive(True)
        for key, label in APPEARANCE_LABELS.items():
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(self.appearance == key)
            action.triggered.connect(lambda _checked=False, value=key: self._change_accessibility(appearance=value))
            self.theme_actions.addAction(action)
            themes.addAction(action)
        sizes = accessibility.addMenu("Text size")
        self.text_size_actions = QActionGroup(self)
        self.text_size_actions.setExclusive(True)
        for size in TEXT_SCALES:
            action = QAction(f"{size}%", self)
            action.setCheckable(True)
            action.setChecked(self.text_scale == size)
            action.triggered.connect(lambda _checked=False, value=size: self._change_accessibility(text_scale=value))
            self.text_size_actions.addAction(action)
            sizes.addAction(action)
        languages = accessibility.addMenu("Language")
        self.language_actions = QActionGroup(self)
        self.language_actions.setExclusive(True)
        for key, name in LANGUAGE_CHOICES.items():
            action = QAction(name, self)
            action.setData(key)
            action.setCheckable(True)
            action.setChecked(key == self.language_choice)
            action.triggered.connect(lambda _checked=False, value=key: self._change_language(value))
            self.language_actions.addAction(action)
            languages.addAction(action)
        accessibility.addSeparator()
        self.control_help_action = QAction("Explain focused control", self)
        self.control_help_action.setShortcut("F1")
        self.control_help_action.triggered.connect(self._show_control_help)
        accessibility.addAction(self.control_help_action)
        jump_menu = accessibility.addMenu("Go to tab")
        for index, name in enumerate(("Setup", "Run", "Review", "Compare", "Export")):
            jump = QAction(name, self)
            jump.setShortcut(f"Ctrl+{index + 1}")
            jump.triggered.connect(lambda _checked=False, target=index: self._jump_to_tab(target))
            jump_menu.addAction(jump)

        help_menu = self.menuBar().addMenu("Help")
        walkthrough = QAction("First-time walkthrough", self)
        walkthrough.triggered.connect(self.show_quick_start)
        help_menu.addAction(walkthrough)
        for title, url in (("Troubleshooting guide", SUPPORT_PAGE), ("Report a problem...", ISSUE_FORMS_PAGE)):
            action = QAction(title, self)
            action.triggered.connect(lambda _checked=False, page=url: self.open_support_page(page))
            help_menu.addAction(action)
        help_menu.addSeparator()
        api_key_action = QAction("Get optional Veilbreak API key...", self)
        api_key_action.triggered.connect(self.open_veilbreak_api_key_page)
        help_menu.addAction(api_key_action)
        help_menu.addSeparator()
        self.system_check_action = QAction("System Check", self)
        self.system_check_action.triggered.connect(self.show_system_check)
        help_menu.addAction(self.system_check_action)
        self.support_bundle_action = QAction("Export Support Bundle", self)
        self.support_bundle_action.triggered.connect(self.export_support_bundle)
        help_menu.addAction(self.support_bundle_action)
        open_logs = QAction("Open Log Folder", self)
        open_logs.triggered.connect(self.open_log_folder)
        help_menu.addAction(open_logs)
        help_menu.addSeparator()
        about = QAction("About LaserLab", self)
        about.triggered.connect(self.show_about)
        help_menu.addAction(about)

        self.tabs = DashboardTabs()
        self.tabs.addTab(self._setup_tab(), "Setup")
        self.tabs.addTab(self._run_tab(), "Run")
        self.tabs.addTab(self._review_tab(), "Review")
        self.tabs.addTab(self._compare_tab(), "Compare")
        self.tabs.addTab(self._export_tab(), "Export")
        self.tabs.currentChanged.connect(self._fit_current_page)
        self._fit_current_page(0)
        central = QWidget()
        central_layout = QVBoxLayout(central)
        self.demo_banner = QWidget()
        banner_layout = QHBoxLayout(self.demo_banner)
        self.demo_notice = QLabel(
            "Practice demo: these samples cannot establish findings about real footage."
        )
        self.demo_notice.setWordWrap(True)
        banner_layout.addWidget(self.demo_notice, 1)
        self.try_own_button = QPushButton("Try your own footage")
        self.try_own_button.clicked.connect(self.analyze_my_footage)
        banner_layout.addWidget(self.compare_ocr_controls_button)
        banner_layout.addWidget(self.try_own_button)
        self.demo_banner.setVisible(False)
        central_layout.addWidget(self.demo_banner)
        central_layout.addWidget(self.tabs)
        # Large text and long translated labels must not force the window
        # wider than the display. Keep every tab reachable through scrolling.
        self.dashboard_scroll = QScrollArea()
        self.dashboard_scroll.setWidgetResizable(True)
        self.dashboard_scroll.setAccessibleName("Dashboard content")
        self.dashboard_scroll.setWidget(central)
        self.setCentralWidget(self.dashboard_scroll)

        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage(f"Ready / LaserLab v{__version__}")
        self._capture_language_sources()
        self._apply_language()

    def _fit_current_page(self, current: int) -> None:
        # A wide, hidden report must not push the start buttons off screen.
        for index in range(self.tabs.count()):
            policy = QSizePolicy.Preferred if index == current else QSizePolicy.Ignored
            self.tabs.widget(index).setSizePolicy(policy, policy)
        self.tabs.updateGeometry()

    def _describe_controls(self) -> None:
        """Use the same plain-language help for hover and assistive tools."""
        for key, english in (
            ("home_demo_button", "Try the app with included sample clips. It does not use your recordings."),
            ("try_ocr_controls_button", "Practice reading text with two locally generated clips. One contains text and the other only speckle. No uploads or personal files."),
            ("compare_ocr_controls_button", "After revealing the sources, compare the same frame and processing settings in both practice clips."),
            ("home_analyze_button", "Set up an experiment using a video or a folder of images on this device."),
            ("home_open_button", "Open a folder that already contains a saved LaserLab experiment."),
            ("home_walkthrough_button", "See a short explanation of the steps from setup to results."),
            ("setup_toggle", "Show or hide folder, recording, analysis plan and practice settings. Your choices are preserved."),
            ("review_reference", "Review the selected public record and the current destination before saving locally."),
            ("dismiss_reference", "Forget the unsaved selection. Previously linked records are unchanged."),
            ("home_veilbreak_button", "Browse published experiment guides. No login or upload is required."),
            ("check_link_button", "Compare one saved reference with Veilbreak. Review changes before updating it locally."),
            ("experiment_path", "Choose where LaserLab saves this experiment. Pick a separate folder from your original images."),
            ("source_path", "Choose one video or a folder that contains the images you want to check."),
            ("kind_combo", "Pick Video for a movie file or Image set for a folder of still images."),
            ("label_combo", "Say what this recording is for. A matched comparison is a separate recording made under similar conditions. These labels stay hidden during blind review."),
            ("footage_class_combo", "Describe what the recording shows. Choose a fixture type for a practice or calibration sample."),
            ("wavelength_nm", "Record the laser wavelength from the label or documentation, in nanometres. Leave it at Unknown if unsure."),
            ("safety_ack_check", "Mark this only if you already reviewed safety. This box records your review; it does not check the equipment."),
            ("sampling_profile", "Choose a starting point for how many frames to keep. Quick uses fewer frames; wider checks use more time and storage."),
            ("all_frames", "Try every frame instead of skipping frames. The frame limit can still stop the import."),
            ("frame_interval", "When skipping frames, use every Nth frame. For example, 5 keeps one out of every five frames."),
            ("max_frames", "Stop after this many imported frames. To remove the limit, choose All frames and set this to zero."),
            ("deduplicate_frames", "Skip frames that look almost the same to save space. Different frames from one video are still one recording."),
            ("add_capture_button", "Add this recording to the current experiment with the settings shown above. This does not run the analysis."),
            ("capture_advanced_button", "Show optional details about how the recording was made and how frames are selected."),
            ("protocol_combo", "Choose what kind of pattern to look for. The description below explains each choice."),
            ("protocol_advanced_button", "Show optional settings for what to measure and which part of the image to check."),
            ("primary_metric_combo", "Choose the main number used to compare results, such as pattern strength or text-like shapes. A high score is not proof of a message."),
            ("preprocessing_intensity", "Choose how many ways to adjust the image before checking it. Wide tries more adjustments and takes longer."),
            ("control_generation", "Choose whether the app makes extra test images for comparison. They do not replace a separate matched recording."),
            ("frame_sampling_mode", "Choose how video frames are picked: at regular intervals, when the scene changes, or one by one."),
            ("roi_enabled", "Check only a rectangle inside each image. Leave this off to check the whole image."),
            ("roi_x", "Where the rectangle starts, in pixels from the left edge."),
            ("roi_y", "Where the rectangle starts, in pixels from the top edge."),
            ("roi_w", "Width of the selected rectangle, in pixels."),
            ("roi_h", "Height of the selected rectangle, in pixels."),
            ("apply_protocol_button", "Save these analysis choices for this experiment. This does not start a run."),
            ("profile_combo", "Choose how many versions of each image to check. Wide tries more; Auto follows the preset."),
            ("blind_seed", "Use the same number with the same inputs if you want to repeat the hidden-label shuffle."),
            ("pair_quality_button", "Check for missing details or differences between the recording and its comparison before running."),
            ("run_button", "Check the images using the saved plan. The app hides which recording each result came from until you reveal it."),
            ("review_family_filter", "Show only one kind of pattern in the results list. This does not change the analysis."),
            ("review_variant_filter", "Show results from one way of preparing the images. Choose All to see every version."),
            ("review_ocr_filter", "Filter the list by whether the text reader returned anything. Text output can be wrong; no output does not mean no pattern."),
            ("review_min_score", "Hide results below this score. This changes the list, not the analysis; the score is not a probability."),
            ("review_min_persistence", "Hide results that show up less consistently across frames. Repeated frames do not count as separate recordings."),
            ("show_processed_overlay", "Draw boxes around areas the app flagged, without changing the saved image."),
            ("show_crop_overlay", "Show a close-up of the area the app flagged."),
            ("complete_review_button", "Mark your first look complete while recording labels are still hidden."),
            ("unblind_button", "Reveal which recording each result came from so you can compare them. Do this after your first review."),
            ("save_review_button", "Save your note about this result locally. It does not change the scores."),
            ("font_summary_button", "See how often each reference font found a possible shape match, found none, or could not run. Possible matches are not decoded text."),
            ("session_compare_button", "Compare saved runs whose recording labels have already been revealed. Reusing the same footage is not an independent repeat."),
            ("export_csv_button", "Save the candidate list as a file a spreadsheet can open. Nothing is uploaded."),
            ("export_bundle_button", "Save a ZIP with the report and review files on this device. It does not upload them."),
            ("include_media", "Add original recordings to the ZIP after you reveal the labels. Leave off to keep originals out. Check privacy and permission before sharing."),
            ("system_check_button", "See which build you opened and whether the app can read media and use optional text-reading tools."),
            ("support_bundle_button", "Save troubleshooting details without original recordings. Check the contents before sharing."),
        ):
            widget = getattr(self, key)
            hint = control_hint(self.language, key, english)
            widget.setToolTip(hint)
            widget.setAccessibleDescription(hint)

    def _capture_language_sources(self) -> None:
        """Capture original UI labels once, before any experiment data loads."""
        self._language_sources: list[tuple[Callable[[str], None], str]] = []
        for kind in (QLabel, QPushButton, QCheckBox, QAction, QGroupBox, QMenu):
            for control in self.findChildren(kind):
                if kind in (QGroupBox, QMenu):
                    self._language_sources.append((control.setTitle, control.title()))
                elif control not in (self.unblind_button, self.complete_review_button):
                    self._language_sources.append((control.setText, control.text()))
        for tabs in (self.tabs, self.setup_steps):
            for index in range(tabs.count()):
                self._language_sources.append(
                    (lambda text, target=tabs, item=index: target.setTabText(item, text), tabs.tabText(index))
                )
        # Only translate combo displays whose logic uses the stable item data.
        for combo in (self.kind_combo, self.label_combo):
            for index in range(combo.count()):
                self._language_sources.append(
                    (lambda text, target=combo, item=index: target.setItemText(item, text), combo.itemText(index))
                )

    def _apply_language(self) -> None:
        for setter, english in self._language_sources:
            translated = localized_label(self.language, english)
            # Leave live labels with no catalog entry untouched during a language change.
            if is_translatable_label(english):
                setter(translated)
        self.setLayoutDirection(Qt.RightToLeft if right_to_left(self.language) else Qt.LeftToRight)
        # Paths and measured numbers keep the same order under RTL layout.
        self.source_path.setLayoutDirection(Qt.LeftToRight)
        self.experiment_path.setLayoutDirection(Qt.LeftToRight)
        self._describe_controls()
        self._apply_review_captions()
        self._show_setup_steps(self.setup_toggle.isChecked())
        self._reflow_start_actions()
        self._render_capture_guidance()
        self._render_pending_reference()

    def _change_language(self, choice: str) -> None:
        self.language_choice = normalize_language_choice(choice)
        self.language = resolved_language(self.language_choice, QLocale.system().name())
        self._apply_language()
        try:
            self.preferences = set_interface_language(self.language_choice)
        except OSError:
            self.status.showMessage("Language changed for this session. LaserLab could not save the choice.")
        else:
            self.status.showMessage(LANGUAGE_CHOICES[self.language_choice])

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow_start_actions()

    def _reflow_start_actions(self) -> None:
        if not hasattr(self, "_start_action_grid"):
            return
        grid = self._start_action_grid
        buttons = self._start_action_buttons
        # A font that fits on one platform may wrap or clip at the same
        # window width on another. Measure the styled controls themselves.
        hints = []
        for button in buttons:
            button.ensurePolished()
            hints.append(max(button.minimumWidth(), button.minimumSizeHint().width()))
        usable = self.width() - 84  # Reserve borders, scrollbars, and page margins.
        spacing = max(0, grid.horizontalSpacing())
        columns = 1
        for count in (3, 2):
            required = sum(max(hints[index::count]) for index in range(count)) + spacing * (count - 1)
            if required <= usable:
                columns = count
                break
        if getattr(self, "_start_action_columns", None) == columns:
            return
        self._start_action_columns = columns
        for column in range(4):
            grid.setColumnStretch(column, int(column == columns))
        for index, button in enumerate(buttons):
            grid.removeWidget(button)
            grid.addWidget(button, index // columns, index % columns)

    def _setup_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.start_panel = QWidget()
        intro = QVBoxLayout(self.start_panel)
        intro.setContentsMargins(0, 0, 0, 0)
        intro.setSpacing(12)
        self.wordmark = QLabel(BRAND_WORDMARK)
        self.wordmark.setObjectName("brandWordmark")
        self.wordmark.setAlignment(Qt.AlignCenter)
        self.tagline = QLabel("Explore recorded laser patterns")
        self.tagline.setObjectName("title")
        self.tagline.setWordWrap(True)
        self.tagline.setAlignment(Qt.AlignCenter)
        self.beginner_tip = QLabel("First time? Run the demo offline with the included clips. No account or recordings needed.")
        self.beginner_tip.setObjectName("subtitle")
        self.beginner_tip.setWordWrap(True)
        self.beginner_tip.setAlignment(Qt.AlignCenter)
        intro.addWidget(self.wordmark)
        intro.addWidget(self.tagline)
        intro.addWidget(self.beginner_tip)

        actions = QWidget()
        action_layout = QGridLayout(actions)
        action_layout.setSpacing(10)
        self.home_demo_button = QPushButton("Run bundled demo")
        self.home_demo_button.setObjectName("primaryButton")
        self.home_demo_button.clicked.connect(self.run_fixture_demo)
        self.home_demo_button.setMinimumWidth(220)
        intro.addWidget(self.home_demo_button, 0, Qt.AlignHCenter)
        self.try_ocr_controls_button = QPushButton("Practice reading text (OCR)")
        self.try_ocr_controls_button.clicked.connect(self.run_ocr_controls)
        self.home_analyze_button = QPushButton("Analyze my footage")
        self.home_analyze_button.clicked.connect(self.analyze_my_footage)
        self.home_open_button = QPushButton("Open existing experiment")
        self.home_open_button.clicked.connect(self.open_existing_experiment)
        self.home_veilbreak_button = QPushButton("Explore Veilbreak protocols")
        self.home_veilbreak_button.clicked.connect(
            lambda: self.browse_veilbreak("protocols")
        )
        self.home_walkthrough_button = QPushButton("How it works")
        self.home_walkthrough_button.clicked.connect(self.show_quick_start)
        self.setup_toggle = QPushButton("Show experiment setup")
        self.setup_toggle.setCheckable(True)
        self._start_action_grid = action_layout
        self._start_action_buttons = (self.try_ocr_controls_button, self.home_analyze_button, self.home_open_button,
                                     self.home_veilbreak_button, self.home_walkthrough_button, self.setup_toggle)
        self._reflow_start_actions()
        intro.addWidget(actions, 0, Qt.AlignHCenter)
        layout.addWidget(self.start_panel)

        self.reference_bar = QWidget()
        reference_layout = QGridLayout(self.reference_bar)
        self.reference_notice = QLabel()
        self.reference_notice.setTextFormat(Qt.PlainText)
        self.reference_notice.setWordWrap(True)
        self.review_reference = QPushButton("Review link")
        self.review_reference.clicked.connect(self._review_pending_reference)
        self.dismiss_reference = QPushButton("Dismiss")
        self.dismiss_reference.clicked.connect(self._dismiss_pending_reference)
        reference_layout.addWidget(self.reference_notice, 0, 0)
        reference_layout.addWidget(self.review_reference, 0, 1)
        reference_layout.addWidget(self.dismiss_reference, 0, 2)
        reference_layout.setColumnStretch(0, 1)
        layout.addWidget(self.reference_bar)

        self.setup_steps = QTabWidget()
        self.setup_steps.addTab(self._experiment_tab(), "1  Experiment")
        self.setup_steps.addTab(self._capture_tab(), "2  Add Capture")
        self.setup_steps.addTab(self._protocol_tab(), "3  Analysis Plan")
        self.setup_steps.addTab(self._fixtures_tab(), "Demo")
        layout.addWidget(self.setup_steps, 1)
        self.setup_toggle.toggled.connect(self._show_setup_steps)
        self.setup_steps.currentChanged.connect(lambda _: self.setup_toggle.setChecked(True))
        self._show_setup_steps(False)
        return page

    def _show_setup_steps(self, expanded: bool) -> None:
        self.setup_steps.setVisible(expanded)
        self.wordmark.setVisible(not expanded)
        self.tagline.setVisible(not expanded)
        self.beginner_tip.setVisible(not expanded)
        self.start_panel.layout().setAlignment(Qt.AlignTop if expanded else Qt.AlignVCenter)
        caption = "Hide experiment setup" if expanded else "Show experiment setup"
        self.setup_toggle.setText(localized_label(self.language, caption))
        self._reflow_start_actions()

    def _experiment_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        experiment_group = QGroupBox("Experiment")
        experiment_layout = QGridLayout(experiment_group)
        recent = self.preferences.get("recent_experiments", [])
        default_experiment = Path(recent[0]) if recent else default_experiments_dir() / "my-first-experiment"
        self.experiment_path = QLineEdit(str(default_experiment))
        browse_exp = QPushButton("Browse")
        browse_exp.clicked.connect(self.browse_experiment)
        open_exp = QPushButton("Create / Open")
        open_exp.clicked.connect(self.open_experiment)
        experiment_path_label = QLabel("Directory")
        experiment_path_label.setBuddy(self.experiment_path)
        experiment_layout.addWidget(experiment_path_label, 0, 0)
        experiment_layout.addWidget(self.experiment_path, 0, 1)
        experiment_layout.addWidget(browse_exp, 0, 2)
        experiment_layout.addWidget(open_exp, 0, 3)
        layout.addWidget(experiment_group)

        guidance = QLabel(
            "Your experiment is saved locally in this folder. Choose Create / Open, "
            "then add a laser recording and a matched comparison recording. "
            "You can use the demo without making your own experiment."
        )
        guidance.setObjectName("subtitle")
        guidance.setWordWrap(True)
        layout.addWidget(guidance)

        self.capture_table = QTableWidget(0, 6)
        self.capture_table.setHorizontalHeaderLabels(["Capture", "Role", "Footage class", "Pattern", "Frames", "Warnings"])
        self.capture_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.capture_table.verticalHeader().setVisible(False)
        layout.addWidget(self.capture_table, 1)

        continue_button = QPushButton("Continue to Add Capture")
        continue_button.clicked.connect(lambda: self.setup_steps.setCurrentIndex(1))
        layout.addWidget(continue_button)
        return page

    def _capture_tab(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)

        how_to_record = QLabel(
            "First add the laser video (or images). Next add a matched comparison "
            "recording, with camera, focus, exposure, target and geometry kept as "
            "similar as possible. A control helps rule out ordinary visual artifacts."
        )
        how_to_record.setObjectName("subtitle")
        how_to_record.setWordWrap(True)
        layout.addWidget(how_to_record)
        self.capture_guidance = QLabel()
        self.capture_guidance.setWordWrap(True)
        self.capture_guidance.hide()
        self._capture_guidance_text = ""
        layout.addWidget(self.capture_guidance)

        source_group = QGroupBox("Choose your recording")
        source_layout = QFormLayout(source_group)
        source_layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        source_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.source_path = QLineEdit()
        browse_source = QPushButton("Browse")
        browse_source.clicked.connect(self.browse_source)
        self.kind_combo = QComboBox()
        for kind in ("video", "image-set"):
            self.kind_combo.addItem(kind, kind)
        self.label_combo = QComboBox()
        for display, code in (
            ("Laser recording", "laser"),
            ("Matched comparison (same setup)", "matched_control"),
            ("Other comparison", "control"),
            ("Camera / sensor noise", "sensor_noise"),
            ("Synthetic positive test", "synthetic_positive"),
            ("Synthetic negative test", "synthetic_negative"),
        ):
            self.label_combo.addItem(display, code)
        self.label_combo.setToolTip(
            "Choose what the file actually contains. LaserLab hides these roles during blind review."
        )
        self.footage_class_combo = QComboBox()
        for label, value in (
            ("Wall-projection experiment", "primary_wall_projection"),
            ("Calibration fixture", "calibration_fixture"),
            ("Regression fixture", "regression_fixture"),
            ("Demo fixture", "demo_fixture"),
            ("Other footage", "other"),
        ):
            self.footage_class_combo.addItem(label, value)
        self.laser_pattern_combo = QComboBox()
        self.laser_pattern_combo.addItems(["cross", "dot", "line", "grid", "fan", "unknown"])
        self.laser_pattern_combo.setCurrentText("unknown")
        self.wavelength_nm = QDoubleSpinBox()
        self.wavelength_nm.setRange(0.0, 2000.0)
        self.wavelength_nm.setDecimals(1)
        self.wavelength_nm.setSpecialValueText("Unknown")
        self.wavelength_nm.setValue(0.0)
        self.wavelength_nm.setSuffix(" nm")
        self.surface_combo = QComboBox()
        self.surface_combo.addItems(["matte_wall", "painted_drywall", "textured_paper", "fabric", "other", "unknown"])
        self.surface_combo.setCurrentText("unknown")
        self.camera_fixed_check = QCheckBox("Camera fixed")
        self.beam_fixed_check = QCheckBox("Beam path fixed")
        self.non_reflective_check = QCheckBox("Non-reflective target")
        self.not_saturated_check = QCheckBox("Projected region not saturated")
        for check in (self.camera_fixed_check, self.beam_fixed_check, self.non_reflective_check, self.not_saturated_check):
            check.setTristate(True)
            check.setCheckState(Qt.PartiallyChecked)
            check.setToolTip("Partially checked: unknown. Checked: yes. Empty: no. Leave unknown facts unset.")
        self.safety_ack_check = QCheckBox("Laser safety reviewed")
        self.sampling_profile = QComboBox()
        self.sampling_profile.addItems(["quick", "baseline", "wide", "exhaustive"])
        self.sampling_profile.setCurrentText("baseline")
        self.all_frames = QCheckBox("All frames")
        self.deduplicate_frames = QCheckBox("Suppress duplicates")
        self.deduplicate_frames.setChecked(True)
        self.frame_interval = QSpinBox()
        self.frame_interval.setRange(1, 10000)
        self.frame_interval.setValue(5)
        self.max_frames = QSpinBox()
        self.max_frames.setRange(0, 1000000)
        self.max_frames.setSpecialValueText("No cap")
        self.max_frames.setValue(250)
        self.sampling_profile.currentTextChanged.connect(self._sampling_profile_changed)
        self.add_capture_button = QPushButton("Add Capture")
        self.add_capture_button.clicked.connect(self.add_capture)

        file_row = QWidget()
        file_layout = QHBoxLayout(file_row)
        file_layout.setContentsMargins(0, 0, 0, 0)
        file_layout.addWidget(self.source_path, 1)
        file_layout.addWidget(browse_source)
        source_label = QLabel("&Video or image folder")
        source_layout.addRow(source_label, file_row)
        source_label.setBuddy(self.source_path)
        source_layout.addRow("Recording &type", self.kind_combo)
        source_layout.addRow("What is this &recording?", self.label_combo)
        source_layout.addRow("Footage type", self.footage_class_combo)
        layout.addWidget(source_group)

        essentials = QGroupBox("Capture essentials")
        essential_layout = QFormLayout(essentials)
        essential_layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        essential_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        essential_layout.addRow("Laser pattern", self.laser_pattern_combo)
        essential_layout.addRow("Wavelength", self.wavelength_nm)
        essential_layout.addRow("Projection surface", self.surface_combo)
        for field in (self.camera_fixed_check, self.beam_fixed_check, self.non_reflective_check,
                      self.not_saturated_check, self.safety_ack_check):
            essential_layout.addRow(field)
        unknown_help = QLabel("For capture facts: partly checked = unknown, checked = yes, empty = no. Leave unknown settings unset.")
        unknown_help.setWordWrap(True)
        essential_layout.addRow(unknown_help)
        layout.addWidget(essentials)
        safety_notice = QLabel(
            "Use a fixed mount, beam stop, non-reflective target, and trained handling. Never view or align a beam at eye level."
        )
        safety_notice.setWordWrap(True)
        safety_notice.setObjectName("warning")
        layout.addWidget(safety_notice)

        self.capture_advanced_button = QPushButton("Show advanced capture details")
        self.capture_advanced_button.setCheckable(True)
        layout.addWidget(self.capture_advanced_button)
        self.capture_advanced = QWidget()
        advanced_layout = QFormLayout(self.capture_advanced)
        advanced_layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        advanced_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.projection_distance = QDoubleSpinBox()
        self.projection_distance.setRange(0.0, 10000.0)
        self.projection_distance.setDecimals(2)
        self.projection_distance.setSuffix(" m")
        self.rated_power = QDoubleSpinBox()
        self.rated_power.setRange(0.0, 100000.0)
        self.rated_power.setDecimals(2)
        self.rated_power.setSuffix(" mW")
        self.laser_class = QLineEdit()
        self.manufacturer_model = QLineEdit()
        self.diffraction_optic = QLineEdit()
        self.mount_type = QComboBox()
        self.mount_type.addItems(["tripod", "clamp", "lab_stand", "handheld", "unknown"])
        self.mount_type.setCurrentText("unknown")
        self.cross_center_visible = QCheckBox("Cross center visible")
        self.entire_cross_visible = QCheckBox("Entire cross visible")
        self.surface_texture_visible = QCheckBox("Surface texture visible")
        self.geometry_notes = QLineEdit()
        self.intermediate_notes = QLineEdit()
        self.room_lighting_notes = QLineEdit()
        self.camera_description = QLineEdit()
        self.exposure_description = QLineEdit()
        self.focus_description = QLineEdit()
        self.compression_description = QLineEdit()
        for field in (self.camera_description, self.exposure_description, self.focus_description, self.compression_description):
            field.setPlaceholderText("Optional; leave blank when unknown")
        self.external_dataset_reference = QLineEdit()
        self.external_dataset_reference.setPlaceholderText("Optional corpus/archive reference")
        self.symbol_corpus_compared = QCheckBox("Compared with a symbol corpus")
        for label, field in (
            ("Projection distance", self.projection_distance),
            ("Rated power", self.rated_power),
            ("Laser class", self.laser_class),
            ("Diffraction optic", self.diffraction_optic),
            ("Manufacturer / model", self.manufacturer_model),
            ("Mount", self.mount_type),
        ):
            advanced_layout.addRow(label, field)
        for field in (self.cross_center_visible, self.entire_cross_visible, self.surface_texture_visible):
            advanced_layout.addRow(field)
        for label, field in (
            ("Geometry notes", self.geometry_notes),
            ("Intermediate layer", self.intermediate_notes),
            ("Room lighting", self.room_lighting_notes),
            ("External corpus/reference", self.external_dataset_reference),
            ("Sampling profile", self.sampling_profile),
            ("Frame interval", self.frame_interval),
            ("Max frames", self.max_frames),
        ):
            advanced_layout.addRow(label, field)
        for field in (self.symbol_corpus_compared, self.all_frames, self.deduplicate_frames):
            advanced_layout.addRow(field)
        self.independent_pair_id = QLineEdit()
        self.independent_pair_id.setPlaceholderText("Optional non-identifying ID shared by one independent laser/control pair")
        self.pair_exchangeability = QCheckBox("Independent pair; within-pair exchangeability justified")
        self.pair_exchangeability.setToolTip(
            "Only declare this for independently acquired pairs with a justified exchangeable design under the null. "
            "Copies, extra frames, and different filenames are not independent repeats. Leave unset if unknown."
        )
        advanced_layout.addRow("Independent matched pair ID", self.independent_pair_id)
        advanced_layout.addRow(self.pair_exchangeability)
        for label, field in (
            ("Camera / device", self.camera_description),
            ("Exposure settings", self.exposure_description),
            ("Focus settings", self.focus_description),
            ("Compression history", self.compression_description),
        ):
            advanced_layout.addRow(label, field)
        self.acquisition_source_hash = QLineEdit()
        self.acquisition_source_hash.setPlaceholderText("Optional known original acquisition SHA-256; leave unknown lineage unset")
        self.acquisition_source_hash.setToolTip("For session replication: record the original acquisition hash, including when importing a derived clip. Shared originals are not independent sessions.")
        advanced_layout.addRow("Original acquisition SHA-256", self.acquisition_source_hash)
        self.capture_advanced.setVisible(False)
        self.capture_advanced_button.toggled.connect(self.capture_advanced.setVisible)
        self.capture_advanced_button.toggled.connect(
            lambda checked: self.capture_advanced_button.setText(
                "Hide advanced capture details" if checked else "Show advanced capture details"
            )
        )
        layout.addWidget(self.capture_advanced)
        layout.addWidget(self.add_capture_button)
        layout.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        return page

    def _protocol_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        protocol_group = QGroupBox("Analysis preset")
        form = QFormLayout(protocol_group)
        self.protocol_combo = QComboBox()
        for preset in self.protocol_presets:
            self.protocol_combo.addItem(preset["name"], preset["id"])
        self.protocol_combo.setCurrentIndex(3)
        self.protocol_combo.currentIndexChanged.connect(self._protocol_changed)
        self.protocol_description = QTextEdit()
        self.protocol_description.setReadOnly(True)
        self.protocol_description.setMaximumHeight(120)
        form.addRow("Preset", self.protocol_combo)
        form.addRow("Purpose", self.protocol_description)
        layout.addWidget(protocol_group)

        self.protocol_advanced_button = QPushButton("Show advanced analysis controls")
        self.protocol_advanced_button.setCheckable(True)
        layout.addWidget(self.protocol_advanced_button)
        self.protocol_advanced = QWidget()
        advanced_layout = QVBoxLayout(self.protocol_advanced)
        detector_group = QGroupBox("Detector and sampling controls")
        detector_form = QFormLayout(detector_group)
        self.primary_metric_combo = QComboBox()
        self.primary_metric_combo.addItems(["structure_score", "fft_peak_prominence", "speckle_contrast", "ocr_symbol_score"])
        self.preprocessing_intensity = QComboBox()
        self.preprocessing_intensity.addItems(["standard", "wide"])
        self.control_generation = QComboBox()
        self.control_generation.addItems(["standard", "strict", "none"])
        self.frame_sampling_mode = QComboBox()
        self.frame_sampling_mode.addItems(["interval", "scene_change", "all_frames", "capped_all_frames"])
        detector_form.addRow("Primary metric", self.primary_metric_combo)
        detector_form.addRow("Preprocessing intensity", self.preprocessing_intensity)
        detector_form.addRow("Control generation", self.control_generation)
        detector_form.addRow("Frame sampling mode", self.frame_sampling_mode)
        advanced_layout.addWidget(detector_group)

        advanced = QGroupBox("Advanced ROI")
        grid = QGridLayout(advanced)
        self.roi_enabled = QCheckBox("Crop analysis to ROI")
        self.roi_x = QSpinBox()
        self.roi_y = QSpinBox()
        self.roi_w = QSpinBox()
        self.roi_h = QSpinBox()
        for spin in (self.roi_x, self.roi_y, self.roi_w, self.roi_h):
            spin.setRange(0, 100000)
        self.roi_w.setValue(0)
        self.roi_h.setValue(0)
        grid.addWidget(self.roi_enabled, 0, 0, 1, 2)
        grid.addWidget(QLabel("x"), 1, 0)
        grid.addWidget(self.roi_x, 1, 1)
        grid.addWidget(QLabel("y"), 1, 2)
        grid.addWidget(self.roi_y, 1, 3)
        grid.addWidget(QLabel("width"), 2, 0)
        grid.addWidget(self.roi_w, 2, 1)
        grid.addWidget(QLabel("height"), 2, 2)
        grid.addWidget(self.roi_h, 2, 3)
        advanced_layout.addWidget(advanced)

        experimental = QGroupBox("Experimental psychophysics modules")
        experimental_layout = QHBoxLayout(experimental)
        self.import_trials_button = QPushButton("Import yes/no trials")
        self.import_trials_button.clicked.connect(self.import_trial_file)
        self.psychophysics_status = QLabel("Not attached")
        experimental_layout.addWidget(self.import_trials_button)
        experimental_layout.addWidget(self.psychophysics_status, 1)
        advanced_layout.addWidget(experimental)
        replication = QGroupBox("Optional independent-session plan — record before the first run")
        replication_form = QFormLayout(replication)
        self.replication_hypothesis = QLineEdit()
        self.replication_hypothesis.setPlaceholderText("Shared non-identifying hypothesis token; no personal details")
        self.replication_independent = QCheckBox("These sessions use independently acquired original recordings, not copied or derived repeats")
        self.record_replication_button = QPushButton("Record pre-run replication plan")
        self.record_replication_button.clicked.connect(self.record_session_plan)
        replication_form.addRow("Hypothesis token", self.replication_hypothesis)
        replication_form.addRow(self.replication_independent)
        replication_form.addRow(self.record_replication_button)
        replication_note = QLabel("Fixes the current protocol/primary metric and criterion: each session must exceed its own matched controls. Local declarations cannot prove independence or external preregistration.")
        replication_note.setWordWrap(True)
        replication_form.addRow(replication_note)
        advanced_layout.addWidget(replication)
        self.protocol_advanced.setVisible(False)
        self.protocol_advanced_button.toggled.connect(self.protocol_advanced.setVisible)
        self.protocol_advanced_button.toggled.connect(
            lambda checked: self.protocol_advanced_button.setText(
                "Hide advanced analysis controls" if checked else "Show advanced analysis controls"
            )
        )
        layout.addWidget(self.protocol_advanced)

        study = QGroupBox("Study context")
        study_form = QFormLayout(study)
        self.study_mode = QComboBox()
        self.study_mode.addItem("Footage only", "footage_only")
        self.study_mode.addItem("Retrospective report attached", "retrospective_report")
        self.study_mode.addItem("Externally approved study metadata", "externally_approved_study")
        study_form.addRow("Context", self.study_mode)
        self.subjective_fields = QWidget()
        subjective_form = QFormLayout(self.subjective_fields)
        self.session_id = QLineEdit()
        self.session_id.setPlaceholderText("Pseudonymous ID only")
        self.perception_notes = QTextEdit()
        self.perception_notes.setMaximumHeight(80)
        self.subjective_confidence = QDoubleSpinBox()
        self.subjective_confidence.setRange(0.0, 1.0)
        self.subjective_confidence.setSingleStep(0.05)
        self.ethics_reference = QLineEdit()
        self.privacy_ack = QCheckBox("No direct identifiers; sharing risk reviewed")
        subjective_form.addRow("Session ID", self.session_id)
        subjective_form.addRow("Context notes", self.perception_notes)
        subjective_form.addRow("Self-rating", self.subjective_confidence)
        subjective_form.addRow("Ethics reference", self.ethics_reference)
        subjective_form.addRow(self.privacy_ack)
        privacy_notice = QLabel("Subjective context is stored separately and never contributes to detector scores.")
        privacy_notice.setWordWrap(True)
        privacy_notice.setObjectName("warning")
        subjective_form.addRow(privacy_notice)
        self.subjective_fields.setVisible(False)
        self.study_mode.currentIndexChanged.connect(self._study_mode_changed)
        study_form.addRow(self.subjective_fields)
        layout.addWidget(study)

        self.apply_protocol_button = QPushButton("Save Analysis Plan")
        self.apply_protocol_button.clicked.connect(self.apply_protocol_plan)
        layout.addWidget(self.apply_protocol_button)
        layout.addStretch(1)
        return page

    def _run_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        controls = QGroupBox("Run")
        form = QFormLayout(controls)
        self.profile_combo = QComboBox()
        self.profile_combo.addItems(["baseline", "wide", "auto"])
        self.profile_combo.setCurrentText("wide")
        self.blind_seed = QSpinBox()
        self.blind_seed.setRange(1, 2147483647)
        self.blind_seed.setValue(20260710)
        self.estimate_label = QLabel("Estimate: n/a")
        estimate = QPushButton("Estimate Run")
        estimate.clicked.connect(self.update_estimate)
        self.run_button = QPushButton("Run Analysis")
        self.run_button.setObjectName("primaryButton")
        self.run_button.clicked.connect(self.run_analysis)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        form.addRow("Profile", self.profile_combo)
        form.addRow("Blind seed", self.blind_seed)
        form.addRow(estimate, self.estimate_label)
        form.addRow(self.run_button, self.progress)
        layout.addWidget(controls)

        pair_group = QGroupBox("Pair Quality — is this comparison fair?")
        pair_layout = QVBoxLayout(pair_group)
        self.pair_quality_button = QPushButton("Check pair quality")
        self.pair_quality_button.clicked.connect(self.inspect_pair_quality)
        pair_layout.addWidget(self.pair_quality_button)
        self.pair_quality_details = QTextEdit()
        self.pair_quality_details.setReadOnly(True)
        self.pair_quality_details.setMinimumHeight(170)
        self.pair_quality_details.setPlainText("Before Run, check the recorded laser/control pairs for mismatches and missing details. No original video is decoded again.")
        pair_layout.addWidget(self.pair_quality_details)
        layout.addWidget(pair_group, 2)

        self.quality_checklist = QTextEdit()
        self.quality_checklist.setReadOnly(True)
        self.quality_checklist.setObjectName("checklist")
        self.quality_checklist.setMaximumHeight(120)
        layout.addWidget(self.quality_checklist)

        self.run_log = QTextEdit()
        self.run_log.setReadOnly(True)
        layout.addWidget(self.run_log, 1)
        return page

    def _review_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        state_row = QHBoxLayout()
        self.review_state_label = QLabel("BLINDED / source roles sealed")
        self.review_state_label.setObjectName("reviewState")
        self.unblind_button = QPushButton("Unblind and compare")
        self.unblind_button.setObjectName("dangerButton")
        self.unblind_button.clicked.connect(self.unblind_review)
        self._review_captions = ("Unblind and compare", "Mark review complete")
        self.complete_review_button = QPushButton("Mark review complete")
        self.complete_review_button.clicked.connect(self.mark_review_complete)
        self.font_summary_button = QPushButton("Font comparison summary")
        self.font_summary_button.setToolTip("Compare exploratory font attempts by source class")
        self.font_summary_button.hide()
        self.font_summary_button.setEnabled(False)
        self.font_summary_button.clicked.connect(self.show_font_comparison_summary)
        self.compare_ocr_controls_button = QPushButton("Compare OCR controls")
        self.compare_ocr_controls_button.clicked.connect(self.show_ocr_control_pair)
        self.compare_ocr_controls_button.hide()
        state_row.addWidget(self.review_state_label)
        state_row.addStretch(1)
        state_row.addWidget(self.font_summary_button)
        state_row.addWidget(self.complete_review_button)
        state_row.addWidget(self.unblind_button)
        layout.addLayout(state_row)
        metrics = QGroupBox("Evidence")
        metrics.setObjectName("evidencePanel")
        grid = QGridLayout(metrics)
        self.metric_labels: dict[str, QLabel] = {}
        labels = [
            ("evidence_ladder", "Evidence"),
            ("primary_metric", "Primary"),
            ("laser_mean_score", "Laser mean"),
            ("control_mean_score", "Control mean"),
            ("mean_difference", "Difference"),
            ("permutation_p_value", "Permutation p"),
            ("minimum_q_value", "Min q"),
            ("sample_count", "Frames / probes"),
        ]
        for index, (key, label) in enumerate(labels):
            name = QLabel(label)
            value = QLabel("n/a")
            value.setObjectName("metricValue")
            self.metric_labels[key] = value
            grid.addWidget(name, index // 4 * 2, index % 4)
            grid.addWidget(value, index // 4 * 2 + 1, index % 4)
        layout.addWidget(metrics)
        self.badges_label = QLabel("Badges: n/a")
        self.badges_label.setObjectName("badgeStrip")
        self.badges_label.setTextFormat(Qt.RichText)
        self.badges_label.setWordWrap(True)
        layout.addWidget(self.badges_label)
        self.interpretation_text = QTextEdit()
        self.interpretation_text.setReadOnly(True)
        self.interpretation_text.setMaximumHeight(90)
        layout.addWidget(self.interpretation_text)
        glossary = QLabel(
            "Candidate region: an area selected for inspection. Blinded: source roles are hidden. "
            "Matched control: a comparison from the same recording setup. "
            "OCR attempt: software's guess at text, not validated language. "
            "Null result: these measurements did not exceed controls; it does not settle the broader claim."
        )
        glossary.setWordWrap(True)
        glossary.setObjectName("subtitle")
        layout.addWidget(glossary)

        filters = QGroupBox("Candidate filters")
        filter_layout = QHBoxLayout(filters)
        self.review_family_filter = QComboBox()
        self.review_family_filter.addItems(["all", "symbol", "diffraction", "speckle", "texture"])
        self.review_variant_filter = QComboBox()
        self.review_variant_filter.addItem("all")
        self.review_ocr_filter = QComboBox()
        self.review_ocr_filter.addItems(["all", "has OCR output", "no OCR output"])
        self.review_min_score = QDoubleSpinBox()
        self.review_min_score.setRange(0.0, 1.0)
        self.review_min_score.setSingleStep(0.05)
        self.review_min_persistence = QDoubleSpinBox()
        self.review_min_persistence.setRange(0.0, 1.0)
        self.review_min_persistence.setSingleStep(0.05)
        for label, widget in (
            ("Family", self.review_family_filter),
            ("Variant", self.review_variant_filter),
            ("OCR", self.review_ocr_filter),
            ("Min score", self.review_min_score),
            ("Min persistence", self.review_min_persistence),
        ):
            filter_layout.addWidget(QLabel(label))
            filter_layout.addWidget(widget)
        filter_layout.addStretch(1)
        self.review_family_filter.currentIndexChanged.connect(self._apply_review_filters)
        self.review_variant_filter.currentIndexChanged.connect(self._apply_review_filters)
        self.review_ocr_filter.currentIndexChanged.connect(self._apply_review_filters)
        self.review_min_score.valueChanged.connect(self._apply_review_filters)
        self.review_min_persistence.valueChanged.connect(self._apply_review_filters)
        layout.addWidget(filters)

        splitter = QSplitter(Qt.Horizontal)
        self.candidate_table = QTableWidget(0, 7)
        self.candidate_table.setHorizontalHeaderLabels(["Blind ID", "Score", "Persist", "Variant", "OCR", "Review", "Processed"])
        self.candidate_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.candidate_table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.candidate_table.verticalHeader().setVisible(False)
        self.candidate_table.setSortingEnabled(True)
        self.candidate_table.itemSelectionChanged.connect(self.show_selected_candidate)
        splitter.addWidget(self.candidate_table)

        preview_panel = QWidget()
        preview_layout = QVBoxLayout(preview_panel)
        preview_row = QHBoxLayout()
        self.original_preview = self._preview_label("Original")
        self.processed_preview = self._preview_label("Processed")
        self.crop_preview = self._preview_label("Candidate crop")
        preview_row.addWidget(self.original_preview)
        preview_row.addWidget(self.processed_preview)
        preview_row.addWidget(self.crop_preview)
        preview_layout.addLayout(preview_row, 2)
        overlay_row = QHBoxLayout()
        self.show_processed_overlay = QCheckBox("ROI boxes")
        self.show_processed_overlay.setChecked(True)
        self.show_crop_overlay = QCheckBox("Candidate crop")
        self.show_crop_overlay.setChecked(True)
        self.show_processed_overlay.toggled.connect(self._refresh_candidate_previews)
        self.show_crop_overlay.toggled.connect(self._refresh_candidate_previews)
        overlay_row.addWidget(QLabel("Overlays"))
        overlay_row.addWidget(self.show_processed_overlay)
        overlay_row.addWidget(self.show_crop_overlay)
        overlay_row.addStretch(1)
        self.copy_evidence_button = QPushButton("Copy evidence note")
        self.copy_evidence_button.setToolTip("After unblinding, copy frame and crop settings without images, paths, or OCR text.")
        self.copy_evidence_button.setEnabled(False)
        self.copy_evidence_button.clicked.connect(self.copy_selected_evidence)
        overlay_row.addWidget(self.copy_evidence_button)
        preview_layout.addLayout(overlay_row)
        attempt_row = QHBoxLayout()
        attempt_label = QLabel("OCR crop")
        self.ocr_crop_attempt = QComboBox()
        self.ocr_crop_attempt.setAccessibleName("OCR attempt crop")
        attempt_label.setBuddy(self.ocr_crop_attempt)
        self.ocr_crop_attempt.addItem("First candidate", None)
        self.ocr_crop_attempt.setEnabled(False)
        self.ocr_crop_attempt.currentIndexChanged.connect(self._refresh_candidate_previews)
        self.show_original_crop = QCheckBox("Original crop")
        self.show_original_crop.setToolTip("Show the unprocessed crop rather than the OCR input crop.")
        self.show_original_crop.toggled.connect(self._refresh_candidate_previews)
        attempt_row.addWidget(attempt_label)
        attempt_row.addWidget(self.ocr_crop_attempt, 1)
        attempt_row.addWidget(self.show_original_crop)
        preview_layout.addLayout(attempt_row)
        self.candidate_details = QTextEdit()
        self.candidate_details.setReadOnly(True)
        preview_layout.addWidget(self.candidate_details, 1)
        annotation_group = QGroupBox("Blinded reviewer annotation")
        annotation_layout = QVBoxLayout(annotation_group)
        flag_row = QHBoxLayout()
        self.review_flag_checks: dict[str, QCheckBox] = {}
        for flag in ("interesting", "artifact", "ocr_hit", "persistent", "exclude"):
            checkbox = QCheckBox(flag.replace("_", " "))
            self.review_flag_checks[flag] = checkbox
            flag_row.addWidget(checkbox)
        self.review_note = QTextEdit()
        self.review_note.setMaximumHeight(70)
        self.save_review_button = QPushButton("Save annotation")
        self.save_review_button.clicked.connect(self.save_selected_annotation)
        annotation_layout.addLayout(flag_row)
        annotation_layout.addWidget(self.review_note)
        annotation_layout.addWidget(self.save_review_button)
        preview_layout.addWidget(annotation_group)
        splitter.addWidget(preview_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, 1)

        self.filmstrip_table = QTableWidget(0, 2)
        self.filmstrip_table.setHorizontalHeaderLabels(["Blind ID", "Score"])
        self.filmstrip_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.filmstrip_table.verticalHeader().setVisible(False)
        self.filmstrip_table.setMaximumHeight(130)
        layout.addWidget(self.filmstrip_table)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    def _compare_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.family_table = QTableWidget(0, 4)
        self.family_table.setHorizontalHeaderLabels(["Detector family", "Mean", "Low", "High"])
        self.family_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.family_table.verticalHeader().setVisible(False)
        self.family_table.setMaximumHeight(180)
        layout.addWidget(QLabel("Detector-family comparison across laser samples"))
        layout.addWidget(self.family_table, 1)
        self.compare_notes = QTextEdit()
        self.compare_notes.setReadOnly(True)
        self.compare_notes.setMaximumHeight(120)
        layout.addWidget(self.compare_notes)
        sessions = QGroupBox("Optional comparison across local sessions")
        session_layout = QVBoxLayout(sessions)
        self.session_compare_button = QPushButton("Compare unblinded sessions")
        self.session_compare_button.clicked.connect(self.compare_local_sessions)
        session_layout.addWidget(self.session_compare_button)
        self.session_comparison_details = QTextEdit()
        self.session_comparison_details.setReadOnly(True)
        self.session_comparison_details.setMinimumHeight(170)
        self.session_comparison_details.setPlainText("Choose two to eight explicitly unblinded experiments. Outcomes remain separate; no pooled significance or upload.")
        session_layout.addWidget(self.session_comparison_details)
        self.session_privacy = QCheckBox("I reviewed this pseudonymized summary and its privacy implications before local export")
        self.session_privacy.toggled.connect(lambda: self.session_export_button.setEnabled(bool(self.session_comparison) and self.session_privacy.isChecked() and not self._busy))
        session_layout.addWidget(self.session_privacy)
        self.session_export_button = QPushButton("Export local session summary")
        self.session_export_button.setEnabled(False)
        self.session_export_button.clicked.connect(self.export_session_summary)
        session_layout.addWidget(self.session_export_button)
        layout.addWidget(sessions, 2)
        return page

    def _fixtures_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.fixture_table = QTableWidget(0, 7)
        self.fixture_table.setHorizontalHeaderLabels(
            ["ID", "Title", "Label", "Phenomena", "License", "Expected behavior", "Source"]
        )
        self.fixture_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.fixture_table.verticalHeader().setVisible(False)
        self.fixture_table.setMaximumHeight(145)
        layout.addWidget(self.fixture_table, 1)

        demo_tip = QLabel(
            "Practice with bundled public optical videos. These are not a matched "
            "experimental pair, so demo findings are not scientific evidence about your setup."
        )
        demo_tip.setObjectName("subtitle")
        demo_tip.setWordWrap(True)
        layout.addWidget(demo_tip)

        demo = QGroupBox("Demo")
        demo_layout = QGridLayout(demo)
        self.demo_experiment_path = QLineEdit(str(default_experiments_dir() / "bundled-demo"))
        self.demo_max_frames = QSpinBox()
        self.demo_max_frames.setRange(1, 1000)
        self.demo_max_frames.setValue(8)
        self.demo_protocol = QComboBox()
        for preset in self.protocol_presets:
            self.demo_protocol.addItem(preset["name"], preset["id"])
        self.demo_protocol.setCurrentIndex(3)
        self.run_demo_button = QPushButton("Run Fixture Demo")
        self.run_demo_button.clicked.connect(self.run_fixture_demo)
        demo_layout.addWidget(QLabel("Experiment"), 0, 0)
        demo_layout.addWidget(self.demo_experiment_path, 0, 1, 1, 4)
        demo_layout.addWidget(QLabel("Max frames"), 1, 0)
        demo_layout.addWidget(self.demo_max_frames, 1, 1)
        demo_layout.addWidget(QLabel("Protocol"), 1, 2)
        demo_layout.addWidget(self.demo_protocol, 1, 3)
        demo_layout.addWidget(self.run_demo_button, 1, 4)
        layout.addWidget(demo)
        return page

    def _export_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        actions = QGroupBox("Local-first Sharing")
        grid = QGridLayout(actions)
        open_report = QPushButton("Open HTML Report")
        open_report.clicked.connect(self.open_report_html)
        self.export_csv_button = QPushButton("Export Candidates CSV")
        self.export_csv_button.clicked.connect(self.export_candidates)
        self.export_bundle_button = QPushButton("Export Review Bundle")
        self.export_bundle_button.clicked.connect(self.export_bundle)
        self.include_media = QCheckBox("Include source media")
        self.include_media.setToolTip(
            "Adds original recordings to the local ZIP after unblinding. "
            "Check consent, personal details and source licenses before sharing. No automatic upload."
        )
        grid.addWidget(open_report, 0, 0)
        grid.addWidget(self.export_csv_button, 0, 1)
        grid.addWidget(self.export_bundle_button, 0, 2)
        grid.addWidget(self.include_media, 1, 0, 1, 3)
        layout.addWidget(actions)

        sharing = QLabel(
            "Before sharing: review the ZIP, remove private details, check consent and source licenses. "
            "Include source media adds your original recordings. Export saves locally; it never uploads."
        )
        sharing.setWordWrap(True)
        layout.addWidget(sharing)

        support = QGroupBox("Installation Support")
        support_grid = QGridLayout(support)
        self.system_check_button = QPushButton("System Check")
        self.system_check_button.clicked.connect(self.show_system_check)
        self.support_bundle_button = QPushButton("Export Support Bundle")
        self.support_bundle_button.clicked.connect(self.export_support_bundle)
        support_note = QLabel("Redacted local diagnostics and logs only. No media, experiment labels, or uploads.")
        support_note.setObjectName("subtitle")
        support_note.setWordWrap(True)
        support_grid.addWidget(self.system_check_button, 0, 0)
        support_grid.addWidget(self.support_bundle_button, 0, 1)
        support_grid.addWidget(support_note, 1, 0, 1, 2)
        layout.addWidget(support)

        self.community_tools_button = QPushButton("Show community data tools")
        self.community_tools_button.setCheckable(True)
        layout.addWidget(self.community_tools_button)
        self.community_tools = QGroupBox("Community data / local files")
        community_grid = QGridLayout(self.community_tools)
        self.import_reference_button = QPushButton("Import reference metadata")
        self.import_reference_button.clicked.connect(self.import_reference_file)
        self.import_symbols_button = QPushButton("Import symbol transcriptions")
        self.import_symbols_button.clicked.connect(self.import_symbol_file)
        self.export_symbols_button = QPushButton("Export symbol transcriptions")
        self.export_symbols_button.clicked.connect(self.export_symbol_file)
        self.exchange_button = QPushButton("Review local results exchange")
        self.exchange_button.setToolTip("After explicit unblinding, preview a media-free summary before saving. Nothing is submitted to a provider.")
        self.exchange_button.clicked.connect(self.prepare_research_exchange)
        self.community_data_status = QLabel("No local community data attached")
        self.community_data_status.setWordWrap(True)
        self.veilbreak_protocols_button = QPushButton("Browse / refresh public protocols")
        self.veilbreak_protocols_button.clicked.connect(
            lambda: self.browse_veilbreak("protocols")
        )
        self.veilbreak_experiments_button = QPushButton("Browse / refresh public experiments")
        self.veilbreak_experiments_button.clicked.connect(
            lambda: self.browse_veilbreak("experiments")
        )
        self.veilbreak_note = QLabel(
            "The public Veilbreak catalog is free and needs no API key. "
            "You can optionally obtain a separate, read-only REST API key. "
            "Selected records are context only; no private footage is uploaded."
        )
        self.veilbreak_key_button = QPushButton("Get optional Veilbreak API key")
        self.veilbreak_key_button.setToolTip(
            "Opens Veilbreak's official website to generate a key with your email. "
            "LaserLab does not request, receive, or store your key."
        )
        self.veilbreak_key_button.clicked.connect(self.open_veilbreak_api_key_page)
        self.check_link_button = QPushButton("Check linked reference")
        self.check_link_button.clicked.connect(self.check_linked_reference)
        self.veilbreak_note.setObjectName("subtitle")
        self.veilbreak_note.setWordWrap(True)
        community_grid.addWidget(self.import_reference_button, 0, 0)
        community_grid.addWidget(self.import_symbols_button, 0, 1)
        community_grid.addWidget(self.export_symbols_button, 0, 2)
        community_grid.addWidget(self.community_data_status, 1, 0, 1, 3)
        community_grid.addWidget(self.veilbreak_protocols_button, 2, 0)
        community_grid.addWidget(self.veilbreak_experiments_button, 2, 1)
        community_grid.addWidget(self.check_link_button, 2, 2)
        community_grid.addWidget(self.veilbreak_key_button, 3, 0, 1, 2)
        community_grid.addWidget(self.veilbreak_note, 4, 0, 1, 3)
        community_grid.addWidget(self.exchange_button, 5, 0, 1, 3)
        self.veilbreak_cache_optin = QCheckBox("Save public catalogs on this device for offline use (24 hours)")
        self.veilbreak_cache_optin.setChecked(self.preferences.get("veilbreak_cache_enabled") is True)
        self.veilbreak_cache_optin.toggled.connect(self._cache_choice_changed)
        self.saved_protocols_button = QPushButton("Open saved protocols")
        self.saved_protocols_button.clicked.connect(lambda: self.browse_saved_veilbreak("protocols"))
        self.saved_experiments_button = QPushButton("Open saved experiments")
        self.saved_experiments_button.clicked.connect(lambda: self.browse_saved_veilbreak("experiments"))
        self.clear_catalog_cache_button = QPushButton("Clear saved catalogs")
        self.clear_catalog_cache_button.clicked.connect(self.clear_public_catalog_cache)
        cache_note = QLabel("Saved copies contain public titles and limited optical metadata with retrieval/expiry times and a license-policy reference. Copies remain on disk until cleared; they become unavailable after 24 hours. Refresh explicitly reads the public service.")
        cache_note.setWordWrap(True)
        community_grid.addWidget(self.veilbreak_cache_optin, 6, 0, 1, 3)
        community_grid.addWidget(self.saved_protocols_button, 7, 0)
        community_grid.addWidget(self.saved_experiments_button, 7, 1)
        community_grid.addWidget(self.clear_catalog_cache_button, 7, 2)
        community_grid.addWidget(cache_note, 8, 0, 1, 3)
        self._update_cache_controls()
        self.community_tools.setVisible(False)
        self.community_tools_button.toggled.connect(self.community_tools.setVisible)
        self.community_tools_button.toggled.connect(
            lambda checked: self.community_tools_button.setText(
                "Hide community data tools" if checked else "Show community data tools"
            )
        )
        layout.addWidget(self.community_tools)
        self.export_log = QTextEdit()
        self.export_log.setReadOnly(True)
        self.export_log.setPlainText("Bundles include manifest, reports, top crops, hashes, environment info, and optional source media.")
        layout.addWidget(self.export_log, 1)
        return page

    def _settings_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        info = QTextEdit()
        info.setReadOnly(True)
        info.setPlainText(
            "Python: " + os.sys.executable + "\n"
            "Bundled fixtures: sample_media\n"
            "Generated experiments: experiments\n"
            "Release bundles: dist/LaserLab-v<version>-<platform>.zip\n"
            "Sharing: local-first review bundles; no telemetry or uploads\n"
        )
        layout.addWidget(info)
        return page

    def _change_accessibility(self, *, appearance: str | None = None, text_scale: int | None = None) -> None:
        if appearance is not None:
            self.appearance = normalize_appearance(appearance)
        if text_scale is not None:
            self.text_scale = normalize_text_scale(text_scale)
        self._apply_style()
        if self.latest_report:
            self.badges_label.setText(badge_strip_html(self.latest_report.get("badges", []), appearance=self.appearance))
        if self._last_quality_lines is not None:
            self._render_quality_checklist()
        try:
            self.preferences = set_accessibility_preferences(self.appearance, self.text_scale)
        except OSError:
            self.status.showMessage("Display changed for this session. LaserLab could not save the choice.")
        else:
            self.status.showMessage(f"{APPEARANCE_LABELS[self.appearance]} theme; text {self.text_scale}%")

    def _jump_to_tab(self, index: int) -> None:
        if not self.tabs.isTabVisible(index) or not self.tabs.isTabEnabled(index):
            self.status.showMessage(localized_label(self.language, "This tab is not available at this step."))
            return
        self.tabs.setCurrentIndex(index)
        self._focus_tab_control(index)

    def _focus_tab_control(self, index: int) -> None:
        if index == 0:
            self.setup_toggle.setChecked(True)
        setup_fields = {
            0: self.experiment_path, 1: self.source_path, 2: self.protocol_combo, 3: self.run_demo_button,
        }
        controls = (
            setup_fields.get(self.setup_steps.currentIndex()), self.run_button, self.candidate_table,
            self.session_compare_button, self.export_bundle_button,
        )
        target = controls[index]
        if target is not None and target.isVisible() and target.isEnabled():
            target.setFocus(Qt.TabFocusReason)
            self.dashboard_scroll.ensureWidgetVisible(target)
        else:
            self.tabs.tabBar().setFocus(Qt.TabFocusReason)

    def _show_control_help(self) -> None:
        widget = QApplication.focusWidget()
        description = ""
        while widget is not None and widget is not self:
            description = widget.accessibleDescription() or widget.toolTip()
            if description:
                break
            widget = widget.parentWidget()
        dialog = HelpDialog(
            self.language, localized_label(self.language, "Control help"),
            description or localized_label(self.language, "Use Tab to move to a control. Press F1 for its description."),
            self,
        )
        dialog.resize(500, 200)
        dialog.exec_()
        dialog.deleteLater()

    def _apply_style(self) -> None:
        family = None if self.appearance == "high_contrast" else self.brand_font_family
        self.setStyleSheet(dashboard_stylesheet(family, appearance=self.appearance, text_scale=self.text_scale))
        # Qt combines Symbols Regular, 3D and Outline under one OpenType
        # typographic family. Font stylesheet family alone would display the
        # Regular face for all three choices; apply the correct styleName to
        # the decorative wordmark labels only.
        styled = BRAND_STYLED_VARIANTS.get(self.brand_font_variant)
        for label in self.findChildren(QLabel, "brandWordmark"):
            if styled is not None and family == styled[0]:
                font = QFontDatabase().font(styled[0], styled[1], round(36 * self.text_scale / 100))
                font.setStyleName(styled[1])
                label.setFont(font)
            else:
                label.setFont(QFont())
        self._reflow_start_actions()

    def change_brand_font(self, variant: str) -> None:
        """Switch decorative wordmark font without affecting scientific content."""
        if variant != "system" and variant not in BRAND_FONT_VARIANTS:
            return
        self.brand_font_variant = variant
        self.brand_font_family = load_brand_font(variant)
        self._apply_style()
        try:
            self.preferences = save_brand_font_variant(variant)
        except OSError:
            self.status.showMessage("Wordmark changed, but the choice could not be saved.")
            return
        if variant != "system" and self.brand_font_family is None:
            self.status.showMessage(f"Wordmark font not installed: {brand_font_path(variant)} (using system fallback)")
        else:
            self.status.showMessage(f"Wordmark font: {variant}")

    def install_codeofreality_fonts(self) -> None:
        """Install the seven reviewed fonts from a local folder without publishing them."""
        folder = QFileDialog.getExistingDirectory(
            self, "Select the folder containing all seven CodeOfReality font files", str(Path.home())
        )
        if not folder:
            return
        try:
            result = install_local_fonts(folder)
            verification = inspect_font_resources()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self, "CodeOfReality fonts not installed",
                f"All seven original font files are required. Installation was not completed.\n\n{exc}"
            )
            return
        # Refresh the wordmark once Qt has access to the newly installed font.
        self.brand_font_family = load_brand_font(self.brand_font_variant)
        self._apply_style()
        count = verification["verified_variants"]
        self.status.showMessage(f"CodeOfReality local glyph references verified: {count}/7")
        message = (
            f"Installed {result['installed']} and found {result['already_present']} existing reviewed fonts.\n"
            f"Glyph references verified: {count}/7.\n\n"
            "OCR template comparisons are experimental and must be enabled separately in Appearance. "
            "No font files were uploaded to GitHub or a remote service."
        )
        if count != len(BRAND_FONT_VARIANTS):
            QMessageBox.warning(
                self, "CodeOfReality verification incomplete",
                message + "\n\nSome glyph references are unavailable or unreadable. "
                "Use 'python -m laserlab.cli font-verify --require-all' for details."
            )
        else:
            QMessageBox.information(self, "CodeOfReality fonts installed", message)

    def choose_font_ocr_variants(self) -> None:
        """Select reviewed OCR references without changing the decorative wordmark."""
        if self._busy:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("CodeOfReality OCR reference fonts")
        layout = QVBoxLayout(dialog)
        instructions = QLabel(
            "Choose the experimental templates to compare on the next run. "
            "Leave every box unchecked to turn template comparisons off. "
            "This does not change the wordmark or Tesseract."
        )
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        readiness = {
            "verified": "Verified",
            "missing": "Not installed",
            "invalid_size": "Invalid file size",
            "unexpected_fingerprint": "Fingerprint mismatch",
            "incomplete_reference_alphabet": "Incomplete glyph set",
            "unreadable": "Unreadable",
        }
        try:
            audit = inspect_font_resources()
            statuses = {item["variant"]: item["status"] for item in audit["fonts"]}
        except Exception:
            statuses = {}
        selected = {adapter.variant for adapter in configured_font_ocr_adapters()}
        reference_rows = QGridLayout()
        boxes = {}
        for row, (variant, (label, _, _)) in enumerate(BRAND_FONT_VARIANTS.items()):
            status_text = readiness.get(statuses.get(variant), "Not checked")
            box = QCheckBox(label, dialog)
            box.setChecked(variant in selected)
            box.setAccessibleDescription(f"Local reference status: {status_text}.")
            reference_rows.addWidget(box, row, 0)
            status = QLabel(status_text, dialog)
            status.setObjectName(f"fontReadiness-{variant}")
            reference_rows.addWidget(status, row, 1)
            boxes[variant] = box
        layout.addLayout(reference_rows)
        help_text = QLabel(
            "Unverified fonts can stay selected. A missing or invalid font is recorded rather than "
            "replaced with another OCR engine. See Help > System Check for details."
        )
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        def set_all(checked: bool) -> None:
            for box in boxes.values():
                box.setChecked(checked)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.addButton("Select all", QDialogButtonBox.ActionRole).clicked.connect(lambda: set_all(True))
        buttons.addButton("Clear selection", QDialogButtonBox.ActionRole).clicked.connect(lambda: set_all(False))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec_() == QDialog.Accepted:
            self._apply_font_ocr_variants([variant for variant, box in boxes.items() if box.isChecked()])

    def toggle_experimental_font_ocr(self, enabled: bool) -> None:
        """Opt in to unvalidated reference-glyph OCR for subsequent runs only."""
        if self._busy:
            self.experimental_font_ocr.setChecked(bool(configured_font_ocr_adapters()))
            return
        selection = self._font_ocr_selection or list(BRAND_FONT_VARIANTS)
        self._apply_font_ocr_variants(selection if enabled else [])

    def _apply_font_ocr_variants(self, variants: list[str]) -> None:
        self.experimental_font_ocr.setChecked(bool(variants))
        if not variants:
            os.environ.pop(FONT_OCR_ENV, None)
            self.status.showMessage("Experimental CodeOfReality template comparisons disabled.")
            return

        self._font_ocr_selection = variants.copy()
        total = len(variants)
        all_selected = total == len(BRAND_FONT_VARIANTS)
        os.environ[FONT_OCR_ENV] = "all" if all_selected else ",".join(variants)
        try:
            report = inspect_font_resources()
            statuses = {item["variant"]: item["status"] for item in report.get("fonts", [])}
            verified = int(report["verified_variants"]) if all_selected else sum(
                statuses.get(variant) == "verified" for variant in variants
            )
        except Exception:
            verified = 0
            QMessageBox.warning(
                self, "CodeOfReality reference check failed",
                "Template OCR is selected for the next run, but font readiness could not be checked. "
                "Use Help > System Check before treating any result as a completed comparison."
            )
        else:
            if verified != total:
                QMessageBox.warning(
                    self, "CodeOfReality references incomplete",
                    f"Template OCR is selected for the next run, but only {verified}/{total} "
                    "selected font references are verified. Missing or invalid variants will report unavailable, "
                    "not silently fall back to English OCR. See Help > System Check."
                )
        self.status.showMessage(
            f"Experimental CodeOfReality templates selected for the next run ({verified}/{total} verified); "
            "this does not train Tesseract or validate a language."
        )

    def show_quick_start(self) -> None:
        """Short, supportive guide for users without a technical background."""
        dialog = WalkthroughDialog(self.language, self)
        dialog.exec_()
        dialog.deleteLater()

    def _preview_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setAlignment(Qt.AlignCenter)
        label.setMinimumSize(250, 220)
        label.setObjectName("preview")
        return label

    def analyze_my_footage(self) -> None:
        if self.worker and self.worker.isRunning():
            return
        if not self.experiment_dir or self.is_demo_experiment:
            previous_path = self.experiment_path.text()
            if self.is_demo_experiment or Path(previous_path).exists():
                path = QFileDialog.getExistingDirectory(
                    self, "Choose a folder for your personal experiment", str(default_experiments_dir())
                )
                if not path:
                    return
                self.experiment_path.setText(path)
            if not self.open_experiment(allow_demo=False):
                self.experiment_path.setText(previous_path)
                return
        if not self.tabs.isTabVisible(0):
            self.status.showMessage("This experiment has a sealed review. Open a different folder to add recordings.")
            return
        self.tabs.setCurrentIndex(0)
        self.setup_toggle.setChecked(True)
        self.setup_steps.setCurrentIndex(1)
        self.status.showMessage(
            "Select your laser recording. Next, add a matched comparison recording."
        )
        self.browse_source()

    def open_existing_experiment(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self, "Open existing experiment", self.experiment_path.text()
        )
        if not path:
            return
        self._open_existing_path(Path(path))

    def _open_existing_path(self, path: Path) -> bool:
        """Open an existing selection without changing navigation on failure."""
        previous_path = self.experiment_path.text()
        self.experiment_path.setText(str(path))
        if not self.open_experiment(require_existing=True):
            self.experiment_path.setText(previous_path)
            return False
        self.setup_steps.setCurrentIndex(0)
        if self.tabs.isTabVisible(0):
            self.tabs.setCurrentIndex(0)
        return True

    def browse_experiment(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Experiment Directory", self.experiment_path.text())
        if path:
            self.experiment_path.setText(path)

    def browse_source(self) -> None:
        start_dir = str(self.preferences.get("last_source_directory") or "")
        if self.kind_combo.currentData() == "image-set":
            path = QFileDialog.getExistingDirectory(self, localized_label(self.language, "Choose image folder"), start_dir)
        else:
            video_filter = localized_label(self.language, "Videos")
            all_filter = localized_label(self.language, "All files")
            path, _ = QFileDialog.getOpenFileName(
                self, localized_label(self.language, "Choose video"), start_dir,
                f"{video_filter} (*.mp4 *.avi *.mov *.mkv *.webm *.ogv);;{all_filter} (*.*)",
            )
        if path:
            self.source_path.setText(path)
            source_dir = Path(path) if Path(path).is_dir() else Path(path).parent
            try:
                self.preferences = set_last_source_directory(source_dir)
            except OSError:
                LOGGER.warning("Could not persist the last source directory", exc_info=True)

    def open_experiment(
        self,
        _checked: bool = False,
        *,
        allow_demo: bool = True,
        preserve_pending_capture: bool = False,
        require_existing: bool = False,
    ) -> bool:
        if self._busy or (self.worker and self.worker.isRunning()):
            self._error("Wait for the current task before switching experiments.")
            return False
        try:
            if not self.experiment_path.text().strip():
                raise ValueError("Choose a local folder for this experiment first.")
            experiment_dir = Path(self.experiment_path.text()).expanduser().resolve()
            if require_existing and not (experiment_dir / "manifest.json").is_file():
                raise ValueError(
                    "This folder does not contain a saved LaserLab experiment (manifest.json). "
                    "Choose your experiment folder, or use Create / Open to start a new one."
                )
            if not allow_demo and (experiment_dir / "manifest.json").exists():
                existing = load_manifest(experiment_dir)
                if existing.get("experiment_purpose") == "demo":
                    raise ValueError("This folder contains a practice demo. Choose a different folder for your footage.")
            manifest = app_api.create_experiment(experiment_dir)
            _validate_open_manifest(manifest)
            sealed_report = None
            if manifest.get("outputs", {}).get("review_state") == "blinded":
                try:
                    sealed_report = app_api.load_latest_report(experiment_dir)
                except Exception as exc:
                    raise ValueError(
                        "This experiment has a sealed review, but its saved report could not be read. "
                        "Restore the run files from a backup or choose another experiment."
                    ) from exc
                _validate_open_report(sealed_report)
                if (sealed_report.get("review_state") or {}).get("unblinded") is not False:
                    raise ValueError(
                        "This experiment's saved review state is inconsistent. "
                        "Restore the saved run files before opening it."
                    )
            self.experiment_dir = experiment_dir
            self.is_demo_experiment = manifest.get("experiment_purpose") == "demo"
            self.setup_toggle.setChecked(True)
            self.demo_banner.setVisible(self.is_demo_experiment)
            self.compare_ocr_controls_button.hide()
            self.latest_report = sealed_report
            for preview in (self.original_preview, self.processed_preview, self.crop_preview):
                preview.clear()
            self.candidate_details.clear()
            self.copy_evidence_button.setEnabled(False)
            self._set_crop_attempts(None)
            self.review_note.clear()
            for flag in self.review_flag_checks.values():
                flag.setChecked(False)
            if not preserve_pending_capture:
                # Explicit experiment switches discard stale capture selections. When
                # Add Capture creates the first experiment, keep the file and role
                # the user already chose on the capture form.
                self.source_path.clear()
                self.label_combo.setCurrentIndex(self.label_combo.findData("laser"))
            self.include_media.setChecked(False)
            self._populate_report({"review_state": {"unblinded": sealed_report is None}})
            self.complete_review_button.setEnabled(False)
            self.unblind_button.setEnabled(False)
            self.pair_quality_details.setPlainText("Check Pair Quality for this experiment before Run.")
            self._clear_session_comparison("Choose unblinded experiments to compare their separate session outcomes.")
            self._populate_captures(manifest)
            plan = manifest.get("analysis_plan", {})
            self._set_combo_data(self.protocol_combo, plan.get("protocol", manifest.get("protocol", "anomaly")))
            self._set_combo_text(self.primary_metric_combo, plan.get("primary_metric", "structure_score"))
            self._set_combo_text(self.control_generation, plan.get("control_generation", "standard"))
            self._set_combo_text(self.preprocessing_intensity, plan.get("preprocessing_intensity", "standard"))
            self._set_combo_text(self.frame_sampling_mode, plan.get("frame_sampling_mode", "interval"))
            context = manifest.get("study_context", {})
            self._set_combo_data(self.study_mode, context.get("mode", "footage_only"))
            self.session_id.setText(str(context.get("pseudonymous_session_id") or ""))
            self.perception_notes.setPlainText(str(context.get("perception_notes") or ""))
            self.subjective_confidence.setValue(float(context.get("confidence") or 0.0))
            self.ethics_reference.setText(str(context.get("ethics_review_reference") or ""))
            self.privacy_ack.setChecked(bool(context.get("privacy_acknowledged")))
            psychophysics = manifest.get("psychophysics_analysis") or {}
            trial_count = (manifest.get("psychophysics_trials") or {}).get("source", {}).get("record_count", 0)
            self.psychophysics_status.setText(
                f"{trial_count} trials attached / d-prime {psychophysics.get('metrics', {}).get('d_prime', 'n/a')}"
                if trial_count
                else "Not attached"
            )
            reference_count = len(manifest.get("external_dataset_references", []))
            symbol_count = len((manifest.get("symbol_transcriptions") or {}).get("records", []))
            self.community_data_status.setText(
                f"References: {reference_count} / symbol transcriptions: {symbol_count}"
                if reference_count or symbol_count
                else "No local community data attached"
            )
            self._study_mode_changed()
            self._remember_experiment(experiment_dir)
            self.status.showMessage(f"Experiment open: {self.experiment_dir}")
            if sealed_report is not None:
                self._populate_report(sealed_report)
            else:
                self.refresh_review(silent=True)
            self.update_estimate()
            return True
        except Exception as exc:
            LOGGER.exception("Could not open experiment")
            self._error(str(exc))
            return False

    def open_support_page(self, url: str) -> None:
        if url not in {SUPPORT_PAGE, ISSUE_FORMS_PAGE}:
            return
        if not QDesktopServices.openUrl(QUrl(url)):
            self._error("Could not open the browser. Use Help > System Check and Export Support Bundle for local help.")

    def _refresh_recent_menu(self) -> None:
        self.recent_menu.clear()
        recent = self.preferences.get("recent_experiments", [])
        if not recent:
            empty = QAction("No recent experiments", self)
            empty.setEnabled(False)
            self.recent_menu.addAction(empty)
            return
        for raw_path in recent:
            path = Path(raw_path)
            action = QAction(path.name or str(path), self)
            action.setStatusTip(str(path))
            action.triggered.connect(lambda _checked=False, selected=path: self._open_recent_experiment(selected))
            self.recent_menu.addAction(action)

    def _remember_experiment(self, experiment_dir: Path) -> None:
        try:
            self.preferences = remember_experiment(experiment_dir)
            self._refresh_recent_menu()
        except OSError:
            LOGGER.warning("Could not persist recent experiment", exc_info=True)

    def _open_recent_experiment(self, experiment_dir: Path) -> None:
        self._open_existing_path(experiment_dir)

    def show_system_check(self) -> None:
        from laserlab.diagnostics import build_info_lines
        from .system_check import SystemCheckDialog

        try:
            record = collect_diagnostics(self.experiment_dir)
            runtime = record.get("runtime", {})
            dependencies = record.get("dependencies", {})
            ocr = record.get("ocr", {})
            fixtures = record.get("fixtures", {})
            lines = [
                f"LaserLab {record.get('laserlab_version', 'unknown')}",
                f"Python {runtime.get('python_version', 'unknown')}",
                f"Packaged app: {'yes' if runtime.get('frozen') else 'no'}",
            ]
            identity = runtime.get("build_identity")
            build_details = build_info_lines(record.get("laserlab_version", "unknown"), identity)
            if identity:
                lines.extend(build_details[1:])
            elif runtime.get("frozen"):
                lines.append("Build identity: not embedded or unavailable")
            lines.extend(["", "Core dependencies:"])
            for name in ("numpy", "opencv", "PyQt5", "pytesseract"):
                item = dependencies.get(name, {})
                version = f" {item.get('version')}" if item.get("version") else ""
                lines.append(f"  {name}: {item.get('status', 'unknown')}{version}")
            native = record.get("native_runtime", {}).get("opencv_import", {})
            if native.get("status") in {"available", "failed", "timeout", "probe_failed"}:
                lines.append(f"  OpenCV native import (Linux source): {native['status']}")
                if native["status"] != "available":
                    lines.append("  OpenCV could not be verified. See Help > Troubleshooting guide (Linux / WSL).")
            lines.extend(
                [
                    "",
                    f"Bundled fixtures: {'ready' if fixtures.get('catalog_valid') else 'check failed'} "
                    f"({fixtures.get('bundled_file_count', 0)}/{fixtures.get('redistributable_count', 0)})",
                    "",
                    "OCR engines (independent):",
                    *_ocr_readiness_lines(ocr),
                    "",
                    "No telemetry or uploads were performed.",
                ]
            )
            SystemCheckDialog("\n".join(lines), "\n".join(build_details), self).exec_()
        except Exception as exc:
            LOGGER.exception("System check failed")
            self._error(f"System check failed: {exc}")

    def export_support_bundle(self) -> None:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        default_name = f"LaserLab-support-v{__version__}-{timestamp}.zip"
        path, _ = QFileDialog.getSaveFileName(self, "Export Support Bundle", default_name, "ZIP (*.zip)")
        if not path:
            return
        try:
            exported = write_support_bundle(Path(path), self.experiment_dir)
            self.export_log.append(f"Support bundle exported: {exported}\nReview diagnostics and the log before sharing.")
            self.status.showMessage(f"Support bundle exported: {exported}. Review its contents before sharing.")
        except Exception as exc:
            LOGGER.exception("Support bundle export failed")
            self._error(f"Support bundle export failed: {exc}")

    def open_log_folder(self) -> None:
        try:
            path = get_state_dir() / "logs"
            path.mkdir(parents=True, exist_ok=True)
            folder_url = QUrl.fromLocalFile(str(path.resolve()))
        except (OSError, RuntimeError):
            self._error("LaserLab could not open its log folder. The folder may be missing or not writable.")
            return
        if not QDesktopServices.openUrl(folder_url):
            self._error("LaserLab could not open the log folder in your file manager.")

    def show_about(self) -> None:
        QMessageBox.information(
            self,
            "About LaserLab",
            f"LaserLab v{__version__}\n\n"
            "Local-first blinded analysis of laser footage and matched controls.\n"
            "LaserLab reports bounded detector evidence; it does not establish origin, intent, or metaphysical meaning.",
        )

    def add_capture(self) -> None:
        if not self.source_path.text().strip():
            self._error("Choose a source path before adding a capture.")
            return
        experiment = self._require_experiment(preserve_pending_capture=True)
        if not experiment:
            return
        if self.is_demo_experiment:
            self._error("This is a practice demo. Choose Try your own footage before adding recordings.")
            return
        # Capture the user's choices on the Qt UI thread. The worker must
        # only see plain values, not widgets that can change after submission.
        capture_options = dict(
            experiment_dir=experiment,
            source=Path(self.source_path.text()),
            kind=self.kind_combo.currentData(),
            label=self.label_combo.currentData(),
            all_frames=self.all_frames.isChecked(),
            frame_interval=self.frame_interval.value(),
            max_frames=self.max_frames.value() or None,
            sampling_profile=self.sampling_profile.currentText(),
            sampling_mode=self.frame_sampling_mode.currentText(),
            deduplicate=self.deduplicate_frames.isChecked(),
            capture_metadata=self._capture_metadata(),
        )

        def task() -> dict[str, Any]:
            # Check on the worker: a disconnected drive must not block the UI.
            # A single supported image is still valid in image-set mode.
            source = capture_options["source"]
            kind = capture_options["kind"]
            try:
                resolved = source.resolve()
                mode = resolved.stat().st_mode
            except (OSError, RuntimeError, ValueError):
                mode = None  # Let the existing import path report other failures.
            if mode is not None and kind == "video" and stat.S_ISDIR(mode):
                raise ValueError("You chose a folder. Switch the recording type to image-set or choose a video file.")
            if (mode is not None and kind == "image-set" and stat.S_ISREG(mode)
                    and resolved.suffix.lower() not in IMAGE_EXTENSIONS):
                raise ValueError("Choose an image folder or a supported image. For a video file, switch the recording type to Video.")
            # On source Linux installs an incomplete native runtime can
            # terminate the whole process, even from a background thread.
            # Probe it out of process before reading or staging any media.
            media_runtime = _opencv_import_record()
            if media_runtime.get("status") == "failed":
                raise RuntimeError(
                    "LaserLab could not load its image and video tools. No capture was added. "
                    "Open Help > System Check and review the Troubleshooting guide for your installation."
                )
            if media_runtime.get("status") == "timeout":
                raise RuntimeError(
                    "The image and video tools did not respond. No capture was added. "
                    "Try again, or open Help > System Check if it keeps happening."
                )
            if media_runtime.get("status") == "probe_failed":
                raise RuntimeError(
                    "LaserLab could not check its image and video tools. No capture was added. "
                    "Try again, or open Help > System Check if it keeps happening."
                )
            return app_api.add_capture(**capture_options)

        self._run_worker("Adding capture", task, self._capture_added)

    def apply_protocol_plan(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        try:
            app_api.update_study_context(experiment, self._study_context())
            manifest = app_api.update_analysis_plan(
                experiment,
                protocol=self._current_protocol(),
                primary_metric=self.primary_metric_combo.currentText(),
                preprocessing_intensity=self.preprocessing_intensity.currentText(),
                control_generation=self.control_generation.currentText(),
                frame_sampling_mode=self.frame_sampling_mode.currentText(),
                roi=self._roi(),
            )
            self._populate_captures(manifest)
            self.update_estimate()
            self.status.showMessage("Protocol plan saved")
        except Exception as exc:
            self._error(str(exc))

    def import_trial_file(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Pre-declared Yes/No Trials",
            "",
            "Trial data (*.json *.csv)",
        )
        if not path:
            return
        try:
            payload = app_api.import_psychophysics_trials(experiment, Path(path))
            analysis = payload["analysis"]
            d_prime = analysis["metrics"].get("d_prime")
            d_prime_text = "n/a" if d_prime is None else f"{d_prime:.3f}"
            self.psychophysics_status.setText(
                f"{payload['source']['record_count']} trials / d-prime {d_prime_text}"
            )
            self.status.showMessage("Psychophysics trials attached; detector scoring remains separate")
        except Exception as exc:
            self._error(str(exc))

    def update_estimate(self) -> None:
        if not self.experiment_dir:
            self.estimate_label.setText("Estimate: open an experiment first")
            self._update_quality_checklist({})
            return
        profile = self.profile_combo.currentText()
        if profile == "auto":
            profile = self._preset()["profile"]
        estimate = app_api.estimate_run(
            self.experiment_dir,
            profile=profile,
            protocol=self._current_protocol(),
            control_generation=self.control_generation.currentText(),
        )
        self.estimate_label.setText(
            f"{estimate['detector_records']} detector records, {estimate['runtime_label']} run"
        )
        self._update_quality_checklist(estimate)

    def run_analysis(self) -> None:
        if self._busy:
            self._error("A task is already running.")
            return
        experiment = self._require_experiment()
        if not experiment:
            return
        # Read widgets on the GUI thread and keep the same context through preflight.
        options = {
            "profile": self.profile_combo.currentText(),
            "blind_seed": self.blind_seed.value(),
            "protocol": self._current_protocol(),
            "roi": self._roi(),
            "primary_metric": self.primary_metric_combo.currentText(),
            "preprocessing_intensity": self.preprocessing_intensity.currentText(),
            "control_generation": self.control_generation.currentText(),
        }
        self._run_worker("Checking comparison quality", lambda: app_api.assess_pair_quality(experiment),
                         lambda result: self._pair_quality_ready(result, experiment, options))

    def inspect_pair_quality(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        self._run_worker("Checking comparison quality", lambda: app_api.assess_pair_quality(experiment),
                         lambda result: self._show_pair_quality(result, experiment))

    def record_session_plan(self) -> None:
        if self._busy:
            return
        experiment = self._require_experiment()
        if not experiment:
            return
        try:
            app_api.record_replication_plan(experiment, self.replication_hypothesis.text().strip(),
                                            self.replication_independent.isChecked(), self._current_protocol(),
                                            self.primary_metric_combo.currentText())
            self.replication_hypothesis.clear()
            self.status.showMessage("Local pre-run plan recorded; acquisition and preregistration remain unverified declarations")
        except Exception as exc:
            self._error(str(exc))

    def compare_local_sessions(self) -> None:
        if self._busy:
            return
        if self.latest_report and not self._review_is_unblinded():
            self._error("Finish and explicitly unblind the active review before comparing sessions.")
            return
        count, accepted = QInputDialog.getInt(self, "Compare local sessions", "Number of unblinded experiments", 2, 2, 8)
        if not accepted:
            return
        directories = []
        for number in range(count):
            selected = QFileDialog.getExistingDirectory(self, f"Choose unblinded experiment {number + 1} of {count}",
                                                        str(self.experiment_dir or default_experiments_dir()))
            if not selected:
                return
            directories.append(Path(selected))
        self._run_worker("Comparing local sessions", lambda: app_api.compare_sessions(directories),
                         lambda result: self._session_comparison_ready(result, directories))

    def _session_comparison_ready(self, summary: dict[str, Any], directories: list[Path]) -> None:
        if self.latest_report and not self._review_is_unblinded():
            self._error("The active review is blinded; compare sessions after explicit unblinding.")
            return
        self.session_comparison = summary
        self.comparison_directories = list(directories)
        self.session_comparison_details.setHtml(comparison_html(summary))
        self.session_privacy.setChecked(False)
        self.session_export_button.setEnabled(False)

    def _clear_session_comparison(self, message: str) -> None:
        self.session_comparison = None
        self.comparison_directories = []
        self.session_comparison_details.setPlainText(message)
        self.session_privacy.setChecked(False)
        self.session_export_button.setEnabled(False)

    def export_session_summary(self) -> None:
        if not self.session_comparison or not self.session_privacy.isChecked():
            self._error("Review the session summary and acknowledge privacy before export.")
            return
        output, _ = QFileDialog.getSaveFileName(self, "Export local session summary", "session-comparison.json", "JSON (*.json)")
        if not output:
            return
        directories = list(self.comparison_directories)
        snapshot = self.session_comparison["_snapshot_sha256"]
        self._run_worker("Exporting local session summary", lambda: app_api.export_session_comparison(
            directories, Path(output), privacy_acknowledged=True, expected_snapshot=snapshot),
            lambda result: self.status.showMessage("Local session summary exported; no upload"))

    def _show_pair_quality(self, assessment: dict[str, Any], experiment: Path) -> bool:
        if self.experiment_dir != experiment:
            self._error("The experiment changed. Check Pair Quality again before Run.")
            return False
        self.pair_quality_details.setHtml(pair_quality_html(assessment))
        return True

    def _pair_quality_ready(self, assessment: dict[str, Any], experiment: Path, run_options: dict[str, Any]) -> None:
        if not self._show_pair_quality(assessment, experiment):
            return
        if assessment.get("requires_exploratory"):
            choice = QMessageBox(self)
            choice.setWindowTitle("Review comparison quality")
            choice.setIcon(QMessageBox.Warning)
            choice.setText(assessment.get("summary", "Comparison details are incomplete."))
            choice.setInformativeText(
                "Read the Pair Quality checks on Run. You can inspect patterns as an exploratory run; "
                "significance and effect-size claims will be withheld. Cancel to review the recordings or missing details."
            )
            proceed = choice.addButton("Proceed as exploratory", QMessageBox.AcceptRole)
            cancel = choice.addButton(QMessageBox.Cancel)
            choice.setDefaultButton(cancel)
            choice.exec_()
            if choice.clickedButton() is not proceed:
                return
        self._launch_analysis(experiment, run_options)

    def _launch_analysis(self, experiment: Path, run_options: dict[str, Any]) -> None:
        if self.experiment_dir != experiment:
            self._error("The experiment changed. Check Pair Quality again before Run.")
            return
        # Role-specific setup details must not survive into sealed review widgets.
        self.pair_quality_details.setPlainText("Pair Quality source details are sealed during review.")
        self._last_quality_lines = None
        self.quality_checklist.setPlainText("Source details remain sealed until explicit unblinding.")
        self._clear_session_comparison("Session comparison is unavailable during the active sealed review.")
        self._run_worker("Running analysis", lambda: app_api.run_analysis(experiment_dir=experiment, **run_options),
                         self._analysis_finished)

    def run_fixture_demo(self) -> None:
        if self._busy or (self.worker and self.worker.isRunning()):
            self._error("Wait for the current task before switching experiments.")
            return
        if not self.demo_experiment_path.text().strip():
            self._error("Choose a base folder for the practice demo first.")
            return
        experiment_base = Path(self.demo_experiment_path.text())
        # Keep the active session comparison available if the demo fails.
        # A successful demo switch clears it in _demo_finished.
        protocol = self.demo_protocol.currentData() or "anomaly"
        max_frames = self.demo_max_frames.value()

        def task() -> dict[str, Any]:
            return app_api.run_bundled_demo(experiment_base, max_frames=max_frames, protocol=protocol)

        self._run_worker(localized_label(self.language, "Running the demo. This may take a few minutes."),
                         task, self._demo_finished)

    def run_ocr_controls(self) -> None:
        if self._busy or (self.worker and self.worker.isRunning()):
            self._error("Wait for the current task before switching experiments.")
            return
        base = default_experiments_dir() / "ocr-controls"

        def finished(payload: dict[str, Any]) -> None:
            self._demo_finished(payload)
            self.status.showMessage(
                "OCR practice is ready. Review the frames, complete the review, then unblind."
            )

        self._run_worker(
            "Generating local OCR controls", lambda: app_api.run_review_controls(base), finished
        )

    def refresh_review(self, silent: bool = False) -> None:
        if not self.experiment_dir:
            if not silent:
                self._error("Open an experiment first.")
            return
        try:
            self.latest_report = app_api.load_latest_report(self.experiment_dir)
            self._populate_report(self.latest_report)
            if not silent:
                self.status.showMessage("Review refreshed")
        except Exception as exc:
            if not silent:
                self._error(str(exc))

    def show_ocr_control_pair(self) -> None:
        from .ocr_practice import ControlPairDialog

        report = self.latest_report or {}
        if not self.experiment_dir or not explicitly_unblinded(report) or not report.get("run_id"):
            return
        try:
            pair = app_api.load_review_control_pair(self.experiment_dir, expected_run_id=report["run_id"])
            run_dir = latest_run_dir(self.experiment_dir, load_manifest(self.experiment_dir))
            if len(pair) != 2 or run_dir.name != report["run_id"]:
                self.status.showMessage("OCR practice changed. Refresh the review before comparing.")
                return
        except (OSError, KeyError, TypeError, ValueError, RuntimeError):
            self._error("Could not read the saved OCR practice comparison.")
            return
        dialog = ControlPairDialog(self, self.experiment_dir, run_dir, pair)
        dialog.exec_()
        dialog.deleteLater()

    def show_font_comparison_summary(self) -> None:
        content = _unblinded_font_summary_html(self.latest_report)
        if not content:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Font comparison summary")
        dialog.resize(880, 450)
        layout = QVBoxLayout(dialog)
        details = QTextEdit(dialog)
        details.setObjectName("fontComparisonSummary")
        details.setReadOnly(True)
        details.document().setDefaultStyleSheet("th, td { padding: 5px; }")
        details.setHtml(content)
        layout.addWidget(details, 1)
        controls = QDialogButtonBox(QDialogButtonBox.Close, parent=dialog)
        controls.rejected.connect(dialog.reject)
        layout.addWidget(controls)
        dialog.exec_()
        dialog.deleteLater()

    def unblind_review(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        confirm = ConfirmationDialog(
            self,
            localized_label(self.language, "Reveal sources?"),
            localized_label(
                self.language,
                "This shows which recordings the results came from and runs the comparison. "
                "You cannot hide the sources again for this run.",
            ),
            localized_label(self.language, "Reveal sources"),
        )
        answer = confirm.exec_()
        confirm.deleteLater()
        if answer != QDialog.Accepted:
            return
        self._run_worker("Unblinding review", lambda: app_api.unblind_latest_run(experiment), self._unblind_finished)

    def mark_review_complete(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        try:
            app_api.complete_review(experiment)
            self.refresh_review(silent=True)
            if self.unblind_button.isVisible() and self.unblind_button.isEnabled():
                self.unblind_button.setFocus(Qt.TabFocusReason)
                self.dashboard_scroll.ensureWidgetVisible(self.unblind_button)
            self.status.showMessage(localized_label(self.language, "Blind review marked complete"))
        except Exception as exc:
            self._error(str(exc))

    def save_selected_annotation(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        row = self.candidate_table.currentRow()
        blind_item = self.candidate_table.item(row, 0) if row >= 0 else None
        if blind_item is None:
            self._error("Select a candidate before saving an annotation.")
            return
        flags = [flag for flag, checkbox in self.review_flag_checks.items() if checkbox.isChecked()]
        try:
            app_api.save_review_annotation(
                experiment,
                blind_id=blind_item.text(),
                note=self.review_note.toPlainText(),
                flags=flags,
            )
            selected_blind_id = blind_item.text()
            self.refresh_review(silent=True)
            self._select_candidate(selected_blind_id)
            self.status.showMessage(f"Annotation saved for {selected_blind_id}")
        except Exception as exc:
            self._error(str(exc))

    def open_report_html(self) -> None:
        if not self.latest_report:
            self.refresh_review(silent=True)
        if not self.latest_report:
            self._error("No report available.")
            return
        path = self.latest_report.get("local_paths", {}).get("report_html")
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).resolve())))

    def export_candidates(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Candidates", "candidate_export.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            exported = app_api.export_candidates_csv(experiment, Path(path))
            self.export_log.append(f"Exported CSV: {exported}")
            self.status.showMessage(f"Exported {exported}")
        except Exception as exc:
            self._error(str(exc))

    def export_bundle(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        privacy_acknowledged = False
        try:
            report = self.latest_report or app_api.load_latest_report(experiment)
            manifest = load_manifest(experiment)
        except Exception as exc:
            self._error(str(exc))
            return
        if report.get("review_state", {}).get("unblinded") and (
            report.get("subjective_reports")
            or (report.get("psychophysics_analysis") or {}).get("analysis_status") == "tested"
            or report.get("external_dataset_references")
            or report.get("symbol_transcription_summary", {}).get("record_count", 0)
            or manifest.get("replication_plan")
        ):
            answer = QMessageBox.question(
                self,
                "Privacy review",
                "Confirm that research plans, participant IDs, subjective context, community metadata, and sharing risk were reviewed.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
            privacy_acknowledged = True
        path, _ = QFileDialog.getSaveFileName(
            self, localized_label(self.language, "Export Review Bundle"), "laserlab-review-bundle.zip", "ZIP (*.zip)"
        )
        if not path:
            return
        try:
            exported = app_api.export_review_bundle(
                experiment,
                Path(path),
                include_media=self.include_media.isChecked(),
                privacy_acknowledged=privacy_acknowledged,
            )
            self.export_log.append(f"Exported bundle: {exported}")
            self.status.showMessage(f"Exported {exported}")
        except Exception as exc:
            self._error(str(exc))

    def open_veilbreak_api_key_page(self) -> None:
        """Open the official external signup page; never handle API secrets.

        Veilbreak's public MCP catalog is keyless. Its separate read-only REST
        API key is optional and generated by Veilbreak, not LaserLab.
        """
        if not QDesktopServices.openUrl(QUrl(VEILBREAK_API_KEY_PAGE)):
            QMessageBox.information(
                self,
                "Veilbreak API key",
                "Could not open your browser. Visit Veilbreak's official API access "
                "page:\n" + VEILBREAK_API_KEY_PAGE,
            )
        else:
            self.status.showMessage(
                "Opened Veilbreak's API key page. No key is required for public catalog browsing."
            )

    def prepare_research_exchange(self) -> None:
        if not self.experiment_dir:
            self._error("Open an analyzed experiment and explicitly unblind its review first.")
            return
        experiment = self.experiment_dir
        self._run_worker("Preparing local results exchange", lambda: app_api.prepare_research_exchange(experiment),
                         lambda preview: self._review_research_exchange(experiment, preview))

    def _review_research_exchange(self, experiment: Path, preview: dict[str, Any]) -> None:
        if self.experiment_dir != experiment:
            self._error("The experiment changed. Prepare a new exchange preview.")
            return
        dialog = ResearchExchangeDialog(preview, lambda **options: app_api.prepare_research_exchange(experiment, **options), self)
        if not dialog.exec_() or dialog.preview is None or not dialog.privacy.isChecked():
            return
        output, _ = QFileDialog.getSaveFileName(self, "Save reviewed local results exchange", "research-exchange.json", "JSON (*.json)")
        if not output:
            return
        snapshot = dialog.preview["_snapshot_sha256"]
        options = dialog.options()
        self._run_worker("Saving reviewed local results exchange", lambda: app_api.export_research_exchange(
            experiment, Path(output), expected_snapshot=snapshot, privacy_acknowledged=True, **options),
            lambda result: self.status.showMessage("Reviewed results exchange saved locally; no upload."))

    def _update_cache_controls(self) -> None:
        available = self.veilbreak_cache_optin.isChecked() and not self._busy
        self.saved_protocols_button.setEnabled(available)
        self.saved_experiments_button.setEnabled(available)
        self.veilbreak_cache_optin.setEnabled(not self._busy)
        self.clear_catalog_cache_button.setEnabled(not self._busy)

    def _cache_choice_changed(self, enabled: bool) -> None:
        previous = self.preferences.get("veilbreak_cache_enabled") is True
        try:
            self.preferences = set_veilbreak_cache_enabled(enabled)
        except (OSError, ValueError):
            self.veilbreak_cache_optin.blockSignals(True)
            self.veilbreak_cache_optin.setChecked(previous)
            self.veilbreak_cache_optin.blockSignals(False)
            self._error("The public cache choice could not be saved. No new choice was applied.")
        self._update_cache_controls()

    def clear_public_catalog_cache(self) -> None:
        self._run_worker("Clearing saved public catalogs", lambda: CatalogCache().clear(),
                         lambda count: self.community_data_status.setText(f"Cleared {count} saved public catalog(s)."))

    def browse_saved_veilbreak(self, kind: str) -> None:
        enabled = self.veilbreak_cache_optin.isChecked()
        self._run_worker("Opening saved public catalog", lambda: open_saved_catalog(kind, cache_enabled=enabled),
                         lambda view: self._catalog_ready(kind, view))

    def _catalog_ready(self, kind: str, view: dict[str, Any]) -> None:
        source = view["provenance"]
        origin = "Saved copy" if source["origin"] == "saved" else "Public service"
        note = f"{origin}. Retrieved {source['retrieved_at']}; expires {source['expires_at']}. Per-record license/attribution remains unverified."
        if view["cache_status"] == "save_failed":
            note += " Saving the offline copy failed; these records are available in this live view only."
        self.community_data_status.setText(note)
        self.status.showMessage(localized_label(self.language, "Veilbreak catalog loaded."))
        self._choose_veilbreak_record(kind, view["records"], source_note=note)

    def _can_check_link(self, directory: Path) -> bool:
        return (not self._busy and not self.is_demo_experiment and self.tabs.isTabVisible(0)
                and self.experiment_dir is not None and self.experiment_dir.resolve() == directory)

    def check_linked_reference(self) -> None:
        if self.experiment_dir is None or not self._can_check_link(self.experiment_dir.resolve()):
            self._error("Open an editable personal experiment before checking references.")
            return
        try:
            links = saved_links(self.experiment_dir)
        except (OSError, ValueError) as exc:
            self._error(str(exc))
            return
        if not links:
            self.community_data_status.setText("Browse a Veilbreak catalog and link a reference first.")
            return
        link = links[0]
        if len(links) > 1:
            choices = {item.label: item for item in links}
            label, accepted = QInputDialog.getItem(
                self, "Check linked reference", "Saved Veilbreak reference", list(choices), 0, False
            )
            if not accepted:
                return
            link = choices[label]
        dialog = ConfirmationDialog(
            self, "Check linked reference",
            f"Look up {link.label} on veilbreak.ai?\n\nOnly the public record type and number "
            "are requested. Your project, notes and measurements stay on this device. "
            "You can review any changes before saving. The offline catalog stays unchanged.",
            localized_label(self.language, "Check online"),
        )
        answer = dialog.exec_()
        dialog.deleteLater()
        if answer == QDialog.Accepted and self._can_check_link(link.directory):
            self._run_worker("Checking public Veilbreak reference", lambda: compare_link(link),
                             self._review_link_comparison)

    def _review_link_comparison(self, comparison: LinkComparison) -> None:
        link = comparison.link
        if not self._can_check_link(link.directory):
            return
        if not comparison.changes:
            message = f"{link.label} matches the public title and optical fields. No changes saved."
        else:
            details = "\n\n".join(comparison.changes)
            dialog = ConfirmationDialog(
                self, "Review Veilbreak changes",
                f"{link.label} · {link.directory}\n\nOnly this local reference will change. "
                "Measurements and saved results stay unchanged. Verify attribution before republishing.\n\n"
                + details, localized_label(self.language, "Update locally"),
            )
            answer = dialog.exec_()
            dialog.deleteLater()
            if answer != QDialog.Accepted or not self._can_check_link(link.directory):
                return
            try:
                apply_comparison(comparison, confirmed=True)
            except (OSError, ValueError, RuntimeError) as exc:
                self._error(str(exc))
                return
            message = f"Updated {link.label} locally. Measurements and results are unchanged."
        self.community_data_status.setText(message)
        self.status.showMessage(message)

    def browse_veilbreak(self, kind: str) -> None:
        """Fetch published community metadata on demand, never in the background."""
        if kind not in ("protocols", "experiments"):
            self._error("Unknown Veilbreak catalog.")
            return
        enabled = self.veilbreak_cache_optin.isChecked()
        self._run_worker(
            f"Reading Veilbreak public {kind}",
            lambda: refresh_catalog(kind, cache_enabled=enabled),
            lambda view: self._catalog_ready(kind, view),
        )

    def _choose_veilbreak_record(
        self, kind: str, records: list[dict[str, Any]], *, source_note: str = ""
    ) -> None:
        if not records:
            QMessageBox.information(
                self, "Veilbreak catalog", "No published records were returned."
            )
            return
        dialog = VeilbreakCatalogDialog(kind, records, self, source_note=source_note)
        try:
            record = dialog.selected_record() if dialog.exec_() else None
        finally:
            dialog.deleteLater()
        if record is None:
            return
        if self.experiment_dir is None or self.is_demo_experiment or not self.tabs.isTabVisible(0):
            self._pending_reference = record
            self._render_pending_reference()
            message = localized_label(self.language, "Selected for this session only.")
            if not self.tabs.isTabVisible(0):
                message += " " + localized_label(self.language, "Create or open a personal experiment to link it.")
            self.status.showMessage(message)
            if self.tabs.isTabVisible(0):
                self.tabs.setCurrentIndex(0)
                self.setup_toggle.setChecked(True)
                self.setup_steps.setCurrentIndex(0)
                self._focus_tab_control(0)
            return
        self._confirm_reference(record)

    def _render_pending_reference(self) -> None:
        record = self._pending_reference
        self.reference_bar.setVisible(record is not None)
        if record is None:
            self.reference_notice.clear()
            return
        ready = self.experiment_dir is not None and not self.is_demo_experiment and self.tabs.isTabVisible(0)
        self.review_reference.setVisible(ready)
        instruction = ("Review the link before saving." if ready else
                       "Create or open a personal experiment to link it.")
        session = localized_label(self.language, "Selected for this session only.")
        self.reference_notice.setText(
            f"Veilbreak {record['record_type']} #{record['record_id']} · {record['title']}\n"
            f"{session} {localized_label(self.language, instruction)}"
        )

    def _dismiss_pending_reference(self) -> None:
        self._pending_reference = None
        self._render_pending_reference()
        self.status.showMessage(localized_label(self.language, "Selection dismissed."))

    def _review_pending_reference(self) -> None:
        if self._pending_reference is not None:
            self._confirm_reference(self._pending_reference)

    def _confirm_reference(self, record: dict[str, Any]) -> None:
        experiment = self.experiment_dir
        if self._busy or experiment is None or self.is_demo_experiment or not self.tabs.isTabVisible(0):
            return
        confirmation = ConfirmationDialog(
            self, "Link public research metadata",
            f"Link Veilbreak {record['record_type']} #{record['record_id']} "
            f"to the open local experiment as context-only metadata?\n\n"
            f"{record['title']}\n{optical_summary(record)}\n"
            f"Destination: {experiment}\n\n"
            "This does not change detector scores, import participant reports, "
            "upload footage, or publish results. Reported equipment values are "
            "not measurements of your own setup.",
            "Link locally",
        )
        answer = confirmation.exec_()
        confirmation.deleteLater()
        if (answer != QDialog.Accepted or self.experiment_dir != experiment or self._busy
                or self.is_demo_experiment or not self.tabs.isTabVisible(0)):
            return
        try:
            linked = app_api.link_veilbreak_reference(experiment, record)
            if self._pending_reference is record:
                self._dismiss_pending_reference()
            self.community_data_status.setText(
                f"Linked Veilbreak {linked['record_type']} #{linked['record_id']} "
                "(context only; source license not verified)"
            )
            self.status.showMessage("Veilbreak reference linked locally; nothing uploaded.")
        except Exception as exc:
            self._error(str(exc))

    def import_reference_file(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Local Community Reference",
            "",
            "Community data (*.json *.csv)",
        )
        if not path:
            return
        try:
            payload = app_api.import_external_dataset_reference(experiment, Path(path))
            self.community_data_status.setText(
                f"Imported {len(payload['records'])} context-only reference record(s); privacy not reviewed"
            )
            self.export_log.append(f"Imported local reference hash: {payload['source_sha256']}")
        except Exception as exc:
            self._error(str(exc))

    def import_symbol_file(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Symbol Transcriptions",
            "",
            "Symbol data (*.json *.csv)",
        )
        if not path:
            return
        try:
            payload = app_api.import_symbol_transcriptions(experiment, Path(path))
            self.community_data_status.setText(
                f"Imported {len(payload['records'])} context-only symbol transcription(s); privacy not reviewed"
            )
        except Exception as exc:
            self._error(str(exc))

    def export_symbol_file(self) -> None:
        experiment = self._require_experiment()
        if not experiment:
            return
        answer = QMessageBox.question(
            self,
            "Privacy review",
            "Confirm that pseudonymous IDs, transcriptions, and sharing risk were reviewed.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Symbol Transcriptions",
            "symbol-transcriptions.csv",
            "CSV (*.csv)",
        )
        if not path:
            return
        try:
            exported = app_api.export_symbol_transcriptions_csv(
                experiment,
                Path(path),
                privacy_acknowledged=True,
            )
            self.export_log.append(f"Exported symbol transcriptions: {exported}")
        except Exception as exc:
            self._error(str(exc))

    def _selected_candidate(self) -> dict[str, Any] | None:
        if not self.latest_report:
            return None
        selected = self.candidate_table.currentRow()
        blind_item = self.candidate_table.item(selected, 0) if selected >= 0 else None
        if blind_item is None or not any(index.row() == selected for index in self.candidate_table.selectedIndexes()):
            return None
        return next(
            (item for item in self.latest_report.get("top_candidates", []) if item.get("blind_id") == blind_item.text()),
            None,
        )

    def _can_copy_candidate_evidence(self, report: dict[str, Any]) -> bool:
        if not self.experiment_dir or not explicitly_unblinded(report):
            return False
        try:
            manifest = load_json(self.experiment_dir / "manifest.json")
            return (
                manifest["experiment_id"] == report.get("experiment_id")
                and manifest["outputs"].get("review_state") == "unblinded"
                and latest_run_dir(self.experiment_dir, manifest).name == report.get("run_id")
            )
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError):
            return False

    def copy_selected_evidence(self) -> None:
        candidate = self._selected_candidate()
        report = self.latest_report
        if candidate is None or not report or not self._can_copy_candidate_evidence(report):
            self.copy_evidence_button.setEnabled(False)
            self.status.showMessage("Evidence note unavailable. Reopen the current unblinded run.")
            return
        QApplication.clipboard().setText(candidate_evidence_note(report, candidate))
        self.status.showMessage("Evidence note copied locally. No image, path, or OCR text included.")

    def _set_crop_attempts(self, candidate: dict[str, Any] | None) -> None:
        combo = self.ocr_crop_attempt
        attempts = candidate.get("ocr_attempts", []) if candidate else []
        key = (
            id(self.latest_report), id(candidate),
        ) if candidate is not None else None
        if getattr(self, "_crop_attempt_key", None) == key and candidate is not None:
            return
        self._crop_attempt_key = key
        combo.blockSignals(True)
        try:
            combo.clear()
            combo.addItem("First candidate", None)
            for index, attempt in enumerate(attempts if isinstance(attempts, list) else []):
                if isinstance(attempt, dict) and isinstance(attempt.get("roi_reference"), dict):
                    combo.addItem(f"Attempt {index + 1}", index)
            combo.setCurrentIndex(0)
            combo.setEnabled(combo.count() > 1)
        finally:
            combo.blockSignals(False)

    def _refresh_candidate_previews(self, *_args: Any) -> None:
        candidate = self._selected_candidate()
        if candidate is not None:
            self._load_candidate_images(candidate)

    def show_selected_candidate(self) -> None:
        candidate = self._selected_candidate()
        report = self.latest_report
        can_copy = candidate is not None and report is not None and self._can_copy_candidate_evidence(report)
        self.copy_evidence_button.setEnabled(can_copy)
        self._set_crop_attempts(candidate)
        if candidate is None or not report:
            return
        details = [
            f"Blind ID: {candidate.get('blind_id', '')}",
            f"Primary metric: {candidate.get('primary_metric', 'structure_score')}",
            f"Primary score: {candidate.get('primary_metric_score', candidate.get('structure_score'))}",
            f"Families: {candidate.get('detector_family_scores', {})}",
            f"Cross registration: {candidate.get('cross_pattern', {})}",
            f"ROI candidates: {len(candidate.get('candidate_rois', []))}",
            f"OCR attempts: {len(candidate.get('ocr_attempts', []))}",
            f"OCR engines: {candidate.get('ocr_ensemble', {}).get('engine_ids', [])}",
        ]
        if self._review_is_unblinded():
            details.extend(
                [
                    f"Source class: {source_class_label(candidate)}",
                    f"Source: {candidate.get('source_path', '')}",
                    f"Frame: {candidate.get('frame_index', 'n/a')}",
                    f"Control: {candidate.get('control_type') or 'n/a'}",
                    "Candidate q-value: not estimated for related frames/variants",
                ]
            )
        else:
            details.append("Source role, path, frame attribution, and q-value are sealed.")
        if can_copy:
            details.append(f"Source time (estimated): {frame_time_label(candidate)}")
        details.extend(["", candidate.get("ocr_text", "")])
        attempts = candidate.get("ocr_attempts", [])
        details.extend(_saved_ocr_mode_lines(attempts))
        details.extend(_saved_font_comparison_lines(attempts, self.latest_report.get("font_ocr_provenance")))
        annotation = candidate.get("review_annotation") or {}
        if annotation:
            details.extend(["", f"Review flags: {', '.join(annotation.get('flags', []))}", annotation.get("note", "")])
        self.candidate_details.setPlainText("\n".join(str(item) for item in details))
        self.review_note.setPlainText(annotation.get("note", ""))
        selected_flags = set(annotation.get("flags", []))
        for flag, checkbox in self.review_flag_checks.items():
            checkbox.setChecked(flag in selected_flags)
        self._load_candidate_images(candidate)

    def _load_candidate_images(self, candidate: dict[str, Any]) -> None:
        for label, text in ((self.original_preview, "Original"), (self.processed_preview, "Processed"), (self.crop_preview, "Candidate crop")):
            label.clear()
            label.setText(text)
        if not self.experiment_dir or not self.latest_report:
            return
        try:
            manifest = load_json(self.experiment_dir / "manifest.json")
            if not isinstance(manifest, dict) or not isinstance(manifest.get("outputs"), dict):
                raise ValueError("Invalid saved run selection.")
            run_dir = latest_run_dir(self.experiment_dir, manifest)
            if not run_dir.is_dir() or self.latest_report.get("run_id") != run_dir.name:
                raise ValueError("Saved run selection changed.")
        except (OSError, ValueError, RuntimeError):
            for label in (self.original_preview, self.processed_preview, self.crop_preview):
                label.setText("Preview unavailable")
            return
        source = candidate.get("review_image_path")
        source_dir = run_dir
        if not source and self._review_is_unblinded() and manifest["outputs"].get("review_state") != "blinded":
            source = candidate.get("source_path")
            source_dir = self.experiment_dir / "frames"
        processed = (
            candidate.get("roi_overlay_path")
            if self.show_processed_overlay.isChecked()
            else candidate.get("processed_path")
        )
        previews = [(self.original_preview, source, source_dir), (self.processed_preview, processed, run_dir)]
        if self.show_crop_overlay.isChecked():
            attempt_index = self.ocr_crop_attempt.currentData()
            rois = candidate.get("candidate_rois", [])
            if type(attempt_index) is int:
                attempts = candidate.get("ocr_attempts", [])
                attempt = attempts[attempt_index] if isinstance(attempts, list) and 0 <= attempt_index < len(attempts) else None
                roi = attempt.get("roi_reference") if isinstance(attempt, dict) else None
            else:
                roi = rois[0] if isinstance(rois, list) and rois else None
            if not isinstance(roi, dict):
                roi = {}
            if self.show_original_crop.isChecked():
                crop = roi.get("crop_path")
            elif type(attempt_index) is int:
                crop = roi.get("processed_crop_path")
            else:
                crop = roi.get("processed_crop_path") or roi.get("crop_path")
            if crop:
                previews.append((self.crop_preview, crop, run_dir))
            elif type(attempt_index) is int:
                self.crop_preview.setText("Attempt crop unavailable")
        for label, stored, artifact_dir in previews:
            try:
                path = checked_image_artifact(self.experiment_dir, artifact_dir, stored)
                if path is not None:
                    self._set_pixmap(label, path)
            except (OSError, ValueError, RuntimeError):
                label.setText("Preview unavailable")

    def _set_pixmap(self, label: QLabel, path: Path) -> None:
        if path.exists():
            pixmap = QPixmap(str(path))
            label.setPixmap(pixmap.scaled(label.size(), Qt.KeepAspectRatio))

    def closeEvent(self, event: QCloseEvent) -> None:
        # A stopped thread may still have a completion callback queued for the
        # GUI. Keep the event loop alive until that result has been handled too.
        if self._busy or self.worker is not None:
            event.ignore()
            self.status.showMessage("Wait for the current task to finish, then close LaserLab.")
            return
        super().closeEvent(event)

    def _run_worker(self, label: str, task: Callable[[], Any], on_success: Callable[[Any], None]) -> None:
        if self.worker and self.worker.isRunning():
            self._error("A task is already running.")
            return
        self.progress.setRange(0, 0)
        self._set_busy(True)
        self.status.showMessage(label)
        self.run_log.append(label + "...")
        self.worker = ApiWorker(task)
        worker = self.worker
        # Complete only after QThread has stopped, so preflight can safely start a run.
        worker.finished.connect(lambda: self._worker_completed(worker, on_success))
        self.worker.start()

    def _worker_completed(self, worker: ApiWorker, on_success: Callable[[Any], None]) -> None:
        if self.worker is not worker:
            return
        self.worker = None
        if worker.error is not None:
            self._worker_failed(worker.error)
        else:
            self._worker_success(worker.result, on_success)
        worker.deleteLater()

    def _worker_success(self, result: Any, on_success: Callable[[Any], None]) -> None:
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self._set_busy(False)
        # A callback may open a dialog, set a final message or start another task.
        self.status.clearMessage()
        on_success(result)

    def _worker_failed(self, message: str) -> None:
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self._set_busy(False)
        self.run_log.append("Error: " + message)
        self._error(message)

    def _capture_added(self, manifest: dict[str, Any]) -> None:
        self._populate_captures(manifest)
        self.run_log.append("Capture added.")
        self.update_estimate()
        self.source_path.clear()
        roles = {capture.get("label") for capture in manifest.get("captures", [])}
        if "laser" in roles and "matched_control" not in roles:
            comparison = self.label_combo.findData("matched_control")
            if comparison >= 0:
                self.label_combo.setCurrentIndex(comparison)
        if self._capture_guidance_text:
            self.status.showMessage(self.capture_guidance.text())

    def _analysis_finished(self, run_record: dict[str, Any]) -> None:
        stats = run_record.get("aggregate_statistics", {})
        self.run_log.append(f"Run complete: {run_record.get('run_id')}")
        self.run_log.append("Review sealed. Inspect candidates before unblinding.")
        self.refresh_review(silent=True)
        self._jump_to_tab(2)
        self.status.showMessage("Analysis complete / blinded review locked")

    def _unblind_finished(self, report: dict[str, Any]) -> None:
        self.latest_report = report
        self._populate_report(report)
        if self.experiment_dir:
            self._populate_captures(app_api.create_experiment(self.experiment_dir))
        self._jump_to_tab(2)
        self.run_log.append("Review unblinded. Matched-control statistics computed.")
        if not self.compare_ocr_controls_button.isHidden():
            self.status.showMessage("Review unblinded. Choose Compare OCR controls to see both readings.")
        else:
            self.status.showMessage("Review unblinded")

    def _demo_finished(self, payload: dict[str, Any]) -> None:
        # Switch only after the demo worker succeeds. Do not carry an old
        # experiment's comparisons or pending private capture into the demo.
        demo_dir = Path(payload["experiment_dir"])
        self._clear_session_comparison("Session comparison is unavailable during the active sealed review.")
        self.source_path.clear()
        self.label_combo.setCurrentIndex(self.label_combo.findData("laser"))
        self.experiment_dir = demo_dir
        self.setup_toggle.setChecked(True)
        self.experiment_path.setText(str(self.experiment_dir))
        self.is_demo_experiment = True
        self.demo_banner.setVisible(True)
        self._analysis_finished(payload["run"])
        if self.experiment_dir:
            self._remember_experiment(self.experiment_dir)
        try:
            self._populate_captures(app_api.create_experiment(self.experiment_dir))
        except Exception:
            LOGGER.warning("Could not refresh demo captures", exc_info=True)
        self.status.showMessage("Practice demo complete. Inspect the sample, or choose Try your own footage.")

    def _render_capture_guidance(self) -> None:
        self.capture_guidance.setText(localized_label(self.language, self._capture_guidance_text))
        self.capture_guidance.setVisible(bool(self._capture_guidance_text))

    def _populate_captures(self, manifest: dict[str, Any]) -> None:
        captures = manifest.get("captures", [])
        roles = {capture.get("label") for capture in captures}
        if not captures or self.is_demo_experiment:
            self._capture_guidance_text = ""
        elif "laser" not in roles:
            self._capture_guidance_text = "Recording ready. Add the laser recording to compare."
        elif "matched_control" not in roles:
            self._capture_guidance_text = "Laser recording ready. Next, add a matched comparison recording."
        else:
            self._capture_guidance_text = "Both recordings are ready. Next, check Pair Quality and choose an Analysis Plan. One pair remains descriptive."
        self._render_capture_guidance()
        self.capture_table.setRowCount(len(captures))
        for row, capture in enumerate(captures):
            values = [
                capture.get("capture_id", ""),
                capture.get("label", ""),
                capture.get("metadata", {}).get("footage_class", ""),
                capture.get("metadata", {}).get("laser_pattern_type", ""),
                str(len(capture.get("frames", [])) or capture.get("frame_count", 0)),
                str(len(capture.get("provenance_warnings", []))),
            ]
            for column, value in enumerate(values):
                self.capture_table.setItem(row, column, QTableWidgetItem(str(value)))

    def _apply_review_captions(self) -> None:
        first, second = self._review_captions
        self.unblind_button.setText(localized_label(self.language, first))
        self.complete_review_button.setText(localized_label(self.language, second))

    def _populate_report(self, report: dict[str, Any]) -> None:
        if "experiment_purpose" in report:
            self.is_demo_experiment = report["experiment_purpose"] == "demo"
            self.demo_banner.setVisible(self.is_demo_experiment)
        stats = report.get("aggregate_statistics", {})
        summary = report.get("summary", {})
        unblinded = bool(report.get("review_state", {}).get("unblinded", True))
        has_practice_pair = False
        if explicitly_unblinded(report) and self.is_demo_experiment and self.experiment_dir and report.get("run_id"):
            try:
                has_practice_pair = bool(app_api.load_review_control_pair(
                    self.experiment_dir, expected_run_id=report["run_id"]
                ))
            except (OSError, KeyError, TypeError, ValueError):
                LOGGER.warning("Could not load saved OCR practice pair", exc_info=True)
        self.compare_ocr_controls_button.setVisible(has_practice_pair)
        self.compare_ocr_controls_button.setEnabled(has_practice_pair and not self._busy)
        has_font_summary = bool(_unblinded_font_summary_html(report))
        self.font_summary_button.setVisible(has_font_summary)
        self.font_summary_button.setEnabled(has_font_summary)
        self.review_state_label.setText(
            "UNBLINDED / source roles visible" if unblinded else "BLINDED / source roles sealed"
        )
        self._set_dynamic_property(self.review_state_label, "unblinded", "true" if unblinded else "false")
        review_complete = bool(report.get("review_session", {}).get("complete"))
        self.unblind_button.setEnabled(not unblinded and review_complete)
        self.complete_review_button.setEnabled(not unblinded and not review_complete)
        self._review_captions = (
            "Review unblinded" if unblinded else "Unblind and compare",
            "Review complete" if review_complete else "Mark review complete",
        )
        self._apply_review_captions()
        self.tabs.setTabVisible(0, unblinded)
        self.tabs.setTabVisible(1, unblinded)
        self._render_pending_reference()
        self.include_media.setEnabled(unblinded)
        if not unblinded:
            self._clear_session_comparison("Session comparison is unavailable during the active sealed review.")
            self.pair_quality_details.setPlainText("Pair Quality source details are sealed during review.")
            self._last_quality_lines = None
            self.quality_checklist.setPlainText("Source details remain sealed until explicit unblinding.")
            self.include_media.setChecked(False)
            self.tabs.setCurrentIndex(2)
        else:
            self.pair_quality_details.setHtml(pair_quality_html(report.get("pre_run_quality")))
        self.session_compare_button.setEnabled(unblinded and not self._busy)
        for key, label in self.metric_labels.items():
            value = summary.get(key, stats.get(key))
            label.setText("n/a" if value is None else str(value))
            if key == "evidence_ladder":
                self._set_dynamic_property(label, "tone", evidence_tone(value))
        self.badges_label.setText(badge_strip_html(report.get("badges", []), appearance=self.appearance))
        interpretation = report.get("interpretation", {})
        self.interpretation_text.setPlainText(
            ("Practice demo only: do not use these results as evidence about real footage.\n" if self.is_demo_experiment else "")
            + "What this means: " + interpretation.get("what_this_means", "") + "\n"
            "What this does not mean: " + interpretation.get("what_this_does_not_mean", "")
        )

        all_candidates = report.get("top_candidates", [])
        current_variant = self.review_variant_filter.currentText()
        variants = sorted({str(item.get("preprocessing_variant", "")) for item in all_candidates if item.get("preprocessing_variant")})
        self.review_variant_filter.blockSignals(True)
        self.review_variant_filter.clear()
        self.review_variant_filter.addItems(["all", *variants])
        self._set_combo_text(self.review_variant_filter, current_variant)
        self.review_variant_filter.blockSignals(False)
        self._populate_candidate_table(report, unblinded=unblinded)
        self._populate_filmstrip(report, unblinded=unblinded)
        self._populate_family_table(stats, unblinded=unblinded)

    def _populate_candidate_table(self, report: dict[str, Any], unblinded: bool) -> None:
        self.candidate_table.setSortingEnabled(False)
        candidates = self._filtered_candidates(report.get("top_candidates", []))
        if unblinded:
            headers = ["Blind ID", "Role", "Score", "Persist", "q", "Variant", "Source", "OCR", "Review", "Processed"]
        else:
            headers = ["Blind ID", "Score", "Persist", "Variant", "OCR", "Review", "Processed"]
        self.candidate_table.setColumnCount(len(headers))
        self.candidate_table.setHorizontalHeaderLabels(headers)
        # Keep the blind ID, role and measurement readable in the narrow
        # review pane. Scroll long paths and notes instead of squeezing scores.
        metrics = self.candidate_table.fontMetrics()
        samples = {"Blind ID": "B000000", "Score": "Unscored OCR", "Role": "Synthetic negative calibration",
                   "Persist": "0.000000", "Variant": "grayscale", "q": "n/a"}
        for column, name in enumerate(headers):
            width = max(metrics.horizontalAdvance(name) + 36,
                        metrics.horizontalAdvance(samples.get(name, "M" * 12)) + 16)
            self.candidate_table.setColumnWidth(column, width)
        self.candidate_table.setRowCount(len(candidates))
        for row, candidate in enumerate(candidates):
            common = [
                candidate.get("blind_id", ""),
                ("Unscored OCR" if candidate.get("primary_metric_measurement", {}).get("status") == "unscored"
                 else str(candidate.get("primary_metric_score", candidate.get("structure_score", "")))),
                str(candidate.get("persistence_score", "")),
                candidate.get("preprocessing_variant", ""),
                candidate.get("ocr_text", "")[:80],
                self._annotation_summary(candidate),
                candidate.get("processed_path", ""),
            ]
            values = (
                [common[0], source_class_label(candidate), common[1], common[2], "n/a", common[3], candidate.get("source_path", "")[:80], common[4], common[5], common[6]]
                if unblinded
                else common
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(value))
                self.candidate_table.setItem(row, column, cell)
        self.candidate_table.setSortingEnabled(True)
        if candidates:
            self.candidate_table.sortItems(2 if unblinded else 1, Qt.DescendingOrder)
            self.candidate_table.selectRow(0)

    def _filtered_candidates(self, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        family = self.review_family_filter.currentText()
        variant = self.review_variant_filter.currentText()
        ocr_filter = self.review_ocr_filter.currentText()
        filtered = []
        for candidate in candidates:
            score = float(candidate.get("primary_metric_score", candidate.get("structure_score", 0.0)) or 0.0)
            persistence = float(candidate.get("persistence_score", 0.0) or 0.0)
            if score < self.review_min_score.value() or persistence < self.review_min_persistence.value():
                continue
            if variant != "all" and candidate.get("preprocessing_variant") != variant:
                continue
            has_ocr = bool(str(candidate.get("ocr_text", "")).strip())
            if ocr_filter == "has OCR output" and not has_ocr:
                continue
            if ocr_filter == "no OCR output" and has_ocr:
                continue
            families = candidate.get("detector_family_scores", {})
            if family != "all" and families:
                strongest = max(families, key=lambda key: float(families.get(key, 0.0) or 0.0))
                if strongest != family:
                    continue
            filtered.append(candidate)
        return filtered

    def _apply_review_filters(self, *_args: Any) -> None:
        if not self.latest_report:
            return
        self._populate_candidate_table(self.latest_report, unblinded=self._review_is_unblinded())

    @staticmethod
    def _annotation_summary(candidate: dict[str, Any]) -> str:
        annotation = candidate.get("review_annotation") or {}
        flags = ", ".join(annotation.get("flags", []))
        note = str(annotation.get("note", "")).strip()
        return (flags + (" | " if flags and note else "") + note)[:120]

    def _select_candidate(self, blind_id: str) -> None:
        for row in range(self.candidate_table.rowCount()):
            item = self.candidate_table.item(row, 0)
            if item and item.text() == blind_id:
                self.candidate_table.selectRow(row)
                return

    def _populate_filmstrip(self, report: dict[str, Any], unblinded: bool) -> None:
        candidates = report.get("top_candidates", [])[:8]
        headers = ["Blind ID", "Score", "Role", "Source"] if unblinded else ["Blind ID", "Score"]
        self.filmstrip_table.setColumnCount(len(headers))
        self.filmstrip_table.setHorizontalHeaderLabels(headers)
        self.filmstrip_table.setRowCount(len(candidates))
        for row, candidate in enumerate(candidates):
            score = ("Unscored OCR" if candidate.get("primary_metric_measurement", {}).get("status") == "unscored"
                     else str(candidate.get("primary_metric_score", "")))
            values = [candidate.get("blind_id", ""), score]
            if unblinded:
                values.extend([source_class_label(candidate), candidate.get("source_path", "")])
            for column, value in enumerate(values):
                self.filmstrip_table.setItem(row, column, QTableWidgetItem(str(value)))

    def _populate_family_table(self, stats: dict[str, Any], unblinded: bool) -> None:
        if not unblinded:
            self.family_table.setRowCount(0)
            self.compare_notes.setPlainText(
                "Comparisons are sealed during review. Unblind only after candidate inspection is complete."
            )
            return
        families = stats.get("detector_family_statistics", {})
        self.family_table.setRowCount(len(families))
        for row, (family, record) in enumerate(families.items()):
            values = [family, record.get("mean"), record.get("low"), record.get("high")]
            for column, value in enumerate(values):
                self.family_table.setItem(row, column, QTableWidgetItem("n/a" if value is None else str(value)))
        self.compare_notes.setPlainText(
            "Detector families are descriptive; confidence intervals and candidate FDR are not estimated.\n"
            + stats.get("inference", {}).get("message", "") + "\n"
            + "Independent matched pairs: " + str(stats.get("inference", {}).get("pair_count", 0))
            + "; empirical capture records: " + str(stats.get("inference", {}).get("empirical_capture_counts", {}))
            + "; generated null frames: " + str(stats.get("control_diagnostics", {}).get("generated_null", {}).get("frame_count", 0))
            + "; calibration images: " + str(stats.get("synthetic_positive_count", 0))
            + ". Frame persistence is not independent replication or evidence of language, origin, or intent."
        )

    def _review_is_unblinded(self) -> bool:
        if not self.latest_report:
            return False
        return bool(self.latest_report.get("review_state", {}).get("unblinded", True))

    def _load_fixtures(self) -> None:
        fixtures = list_fixtures(include_restricted=True)
        self.fixture_table.setRowCount(len(fixtures))
        for row, item in enumerate(fixtures):
            values = [
                item.get("id", ""),
                item.get("title", ""),
                item.get("label", ""),
                ", ".join(item.get("phenomena", [])),
                item.get("license", ""),
                item.get("expected_behavior", ""),
                item.get("source_page", ""),
            ]
            for column, value in enumerate(values):
                self.fixture_table.setItem(row, column, QTableWidgetItem(str(value)))

    def _update_quality_checklist(self, estimate: dict[str, Any]) -> None:
        captures = []
        if self.experiment_dir:
            try:
                manifest = app_api.create_experiment(self.experiment_dir)
                if manifest.get("outputs", {}).get("review_state") == "blinded":
                    self._last_quality_lines = None
                    self.quality_checklist.setPlainText("Source details remain sealed until explicit unblinding.")
                    return
                captures = manifest.get("captures", [])
            except Exception:
                captures = []
        def capture_class(capture: dict[str, Any]) -> str:
            return sample_class({"capture_id": capture.get("capture_id"), "unblinded_label": capture.get("label"),
                                 "capture_metadata": capture.get("metadata", {}), "synthetic": capture.get("synthetic"),
                                 "control_type": capture.get("control_type"), "parent_capture_id": capture.get("parent_capture_id")})

        classes = {capture_class(capture) for capture in captures}
        warning_count = sum(len(capture.get("provenance_warnings", [])) for capture in captures)
        laser_captures = [capture for capture in captures if capture_class(capture) == "empirical_laser"]
        wall_projection = any(
            capture.get("metadata", {}).get("footage_class") == "primary_wall_projection"
            for capture in laser_captures
        )
        camera_fixed = bool(laser_captures) and all(
            capture.get("metadata", {}).get("camera_fixed") is True for capture in laser_captures
        )
        safe_target = bool(laser_captures) and all(
            capture.get("metadata", {}).get("non_reflective_surface") is True
            and capture.get("metadata", {}).get("projected_region_not_saturated") is True
            for capture in laser_captures
        )
        lines = [
            ("empirical laser capture (declared)", "empirical_laser" in classes),
            ("empirical matched control (declared)", "declared_matched_control" in classes),
            ("wall or flat projection target", wall_projection),
            ("fixed camera and geometry", camera_fixed),
            ("non-reflective, non-saturated target", safe_target),
            ("frame count >= 2", estimate.get("sample_count", 0) >= 2),
            ("synthetic null probes enabled (not recorded controls)", self.control_generation.currentText() != "none"),
            ("capture provenance complete", warning_count == 0),
            ("candidate FDR withheld for related frames/variants", True),
        ]
        self._last_quality_lines = lines
        self._render_quality_checklist()

    def _render_quality_checklist(self) -> None:
        self.quality_checklist.setHtml(quality_checklist_html(self._last_quality_lines or [], appearance=self.appearance) +
            "<p>Analysis may proceed as exploratory. Inferential comparisons require declared empirical matched captures "
            "and at least five independent exchangeable pairs. Repeated frames are not independent experiments.</p>")

    def _protocol_changed(self) -> None:
        preset = self._preset()
        self.protocol_description.setPlainText(
            preset["description"] + "\n\nScience options: " + ", ".join(preset.get("science", []))
        )
        self._set_combo_text(self.primary_metric_combo, preset["primary_metric"])
        self._set_combo_text(self.preprocessing_intensity, "wide" if preset["profile"] == "wide" else "standard")

    def _study_mode_changed(self, *_args: Any) -> None:
        self.subjective_fields.setVisible((self.study_mode.currentData() or "footage_only") != "footage_only")

    def _study_context(self) -> dict[str, Any]:
        return {
            "mode": self.study_mode.currentData() or "footage_only",
            "pseudonymous_session_id": self.session_id.text().strip() or None,
            "perception_notes": self.perception_notes.toPlainText().strip(),
            "confidence": self.subjective_confidence.value(),
            "privacy_acknowledged": self.privacy_ack.isChecked(),
            "ethics_review_reference": self.ethics_reference.text().strip() or None,
        }

    def _capture_metadata(self) -> dict[str, Any]:
        return {
            "independent_pair_id": self.independent_pair_id.text().strip() or None,
            "acquisition_source_sha256": self.acquisition_source_hash.text().strip() or None,
            "pair_exchangeability_acknowledged": self.pair_exchangeability.isChecked(),
            "footage_class": self.footage_class_combo.currentData() or "other",
            "laser_pattern_type": self.laser_pattern_combo.currentText(),
            "wavelength_nm": self.wavelength_nm.value() or None,
            "projection_surface_type": self.surface_combo.currentText(),
            "camera_fixed": self._optional_check(self.camera_fixed_check),
            "beam_path_fixed": self._optional_check(self.beam_fixed_check),
            "non_reflective_surface": self._optional_check(self.non_reflective_check),
            "projected_region_not_saturated": self._optional_check(self.not_saturated_check),
            "camera": self.camera_description.text().strip() or None,
            "exposure": self.exposure_description.text().strip() or None,
            "focus_mode": self.focus_description.text().strip() or None,
            "compression_history": self.compression_description.text().strip() or None,
            "safety_acknowledged": self.safety_ack_check.isChecked(),
            "projection_distance_meters": self.projection_distance.value() or None,
            "rated_power_mw": self.rated_power.value() or None,
            "laser_class_label": self.laser_class.text().strip() or None,
            "manufacturer_model": self.manufacturer_model.text().strip() or None,
            "diffraction_optic_type": self.diffraction_optic.text().strip() or None,
            "mount_type": self.mount_type.currentText(),
            "cross_center_visible": self.cross_center_visible.isChecked(),
            "entire_cross_visible": self.entire_cross_visible.isChecked(),
            "surface_texture_visible": self.surface_texture_visible.isChecked(),
            "laser_to_target_geometry_notes": self.geometry_notes.text().strip(),
            "intermediate_material_notes": self.intermediate_notes.text().strip(),
            "room_lighting_notes": self.room_lighting_notes.text().strip(),
            "external_dataset_reference": self.external_dataset_reference.text().strip() or None,
            "symbol_corpus_compared": self.symbol_corpus_compared.isChecked(),
        }

    @staticmethod
    def _optional_check(check: QCheckBox) -> bool | None:
        state = check.checkState()
        return None if state == Qt.PartiallyChecked else state == Qt.Checked

    def _sampling_profile_changed(self, profile: str) -> None:
        defaults = {
            "quick": (15, 25, False),
            "baseline": (5, 250, False),
            "wide": (2, 1000, False),
            "exhaustive": (1, 0, True),
        }
        interval, maximum, all_frames = defaults.get(profile, defaults["baseline"])
        self.frame_interval.setValue(interval)
        self.max_frames.setValue(maximum)
        self.all_frames.setChecked(all_frames)

    def _preset(self) -> dict[str, Any]:
        protocol = self._current_protocol()
        return next((item for item in self.protocol_presets if item["id"] == protocol), self.protocol_presets[-1])

    def _current_protocol(self) -> str:
        return self.protocol_combo.currentData() or "anomaly"

    def _roi(self) -> dict[str, int] | None:
        if not self.roi_enabled.isChecked():
            return None
        width = self.roi_w.value()
        height = self.roi_h.value()
        if width <= 0 or height <= 0:
            return None
        return {"x": self.roi_x.value(), "y": self.roi_y.value(), "width": width, "height": height}

    def _set_combo_text(self, combo: QComboBox, text: str) -> None:
        index = combo.findText(text)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _set_combo_data(self, combo: QComboBox, value: str) -> None:
        for index in range(combo.count()):
            if combo.itemData(index) == value:
                combo.setCurrentIndex(index)
                return

    @staticmethod
    def _set_dynamic_property(widget: QWidget, name: str, value: str) -> None:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _require_experiment(self, *, preserve_pending_capture: bool = False) -> Path | None:
        if not self.experiment_dir:
            if not self.open_experiment(
                allow_demo=not preserve_pending_capture,
                preserve_pending_capture=preserve_pending_capture,
            ):
                return None
        return self.experiment_dir

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        enabled = not busy
        self.setup_steps.setEnabled(enabled)
        self.setup_toggle.setEnabled(enabled)
        self.reference_bar.setEnabled(enabled)
        self.recent_menu.setEnabled(enabled)
        self.experimental_font_ocr.setEnabled(enabled)
        self.font_ocr_options.setEnabled(enabled)
        self.profile_combo.setEnabled(enabled)
        self.blind_seed.setEnabled(enabled)
        for button in (
            self.exchange_button,
            self.try_own_button,
            self.run_button,
            self.pair_quality_button,
            self.session_compare_button,
            self.session_export_button,
            self.record_replication_button,
            self.home_analyze_button,
            self.home_open_button,
            self.add_capture_button,
            self.run_demo_button,
            self.home_demo_button,
            self.try_ocr_controls_button,
            self.compare_ocr_controls_button,
            self.home_veilbreak_button,
            self.veilbreak_protocols_button,
            self.veilbreak_experiments_button,
            self.veilbreak_key_button,
            self.check_link_button,
            self.export_csv_button,
            self.export_bundle_button,
            self.unblind_button,
            self.complete_review_button,
        ):
            button.setEnabled(enabled)
        self._update_cache_controls()
        if enabled:
            report = self.latest_report or {}
            unblinded = bool(report.get("review_state", {}).get("unblinded", True))
            complete = bool(report.get("review_session", {}).get("complete"))
            self.unblind_button.setEnabled(not unblinded and complete)
            self.complete_review_button.setEnabled(not unblinded and not complete)
            self.session_compare_button.setEnabled(not report or unblinded)
            self.session_export_button.setEnabled(bool(self.session_comparison) and self.session_privacy.isChecked() and (not report or unblinded))

    def _error(self, message: str) -> None:
        LOGGER.warning("User-visible error: %s", message)
        visible = localized_label(self.language, message)
        guidance = localized_label(
            self.language, "Try Help > System Check or Export Support Bundle. "
            "Review diagnostics before sharing; Help > Troubleshooting guide has recovery steps.",
        )
        self.status.showMessage(visible)
        QMessageBox.warning(self, "LaserLab", f"{visible}\n\n{guidance}")


def main(*, smoke: bool = False) -> int:
    if smoke:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    configure_logging()
    # Give the X11 window manager a stable application name.
    app = QApplication(["LaserLab"])
    window = LabDashboardWindow(preferences={} if smoke else None)
    window.show()
    if smoke:
        try:
            app.processEvents()
            if not window.isVisible() or window.grab().isNull():
                raise RuntimeError("LaserLab dashboard did not render during the GUI smoke check")
            print("LaserLab GUI smoke OK")
            return 0
        finally:
            window.close()
    return app.exec_()
