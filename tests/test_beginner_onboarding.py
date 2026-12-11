"""GUI smoke tests for beginner-friendly LaserLab onboarding (offline)."""
from __future__ import annotations

import os
from copy import deepcopy
import tempfile
import unittest
from time import monotonic
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QFileDialog, QLabel, QMessageBox, QScrollArea

from gui.lab_dashboard import LabDashboardWindow
from laserlab import app_api
from laserlab.artifacts import write_json
from laserlab.manifest import load_manifest, write_manifest


class BeginnerOnboardingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        defaults = patch("gui.lab_dashboard.default_experiments_dir", return_value=self.root)
        defaults.start()
        self.addCleanup(defaults.stop)
        preferences = patch("laserlab.preferences.preferences_path", return_value=self.root / "preferences.json")
        preferences.start()
        self.addCleanup(preferences.stop)
        self.window = LabDashboardWindow(
            preferences={
                "schema_version": 1,
                "recent_experiments": [],
                "last_source_directory": None,
            }
        )

    def tearDown(self) -> None:
        self.window.close()

    def test_first_run_explains_controls_and_demo_limits(self) -> None:
        texts = " ".join(label.text() for label in self.window.findChildren(QLabel))
        self.assertIn("First time?", texts)
        self.assertIn("matched comparison", texts.lower())
        self.assertIn("not a matched", texts.lower())
        self.assertEqual(self.window.home_demo_button.text(), "Run bundled demo")
        self.assertEqual(self.window.home_walkthrough_button.text(), "How it works")

    def test_starting_with_own_footage_opens_experiment_then_picker(self) -> None:
        with patch.object(self.window, "browse_source") as browse:
            self.window.analyze_my_footage()
            browse.assert_called_once()
            self.assertEqual(self.window.setup_steps.currentIndex(), 1)
            self.assertTrue((self.window.experiment_dir / "manifest.json").exists())
            self.assertFalse(self.window.is_demo_experiment)

    def test_failed_experiment_does_not_launch_file_picker(self) -> None:
        with patch.object(self.window, "open_experiment", return_value=False) as open_project, patch.object(
            self.window, "browse_source"
        ) as browse:
            self.window.analyze_my_footage()
            open_project.assert_called_once()
            browse.assert_not_called()
            self.assertEqual(self.window.setup_steps.currentIndex(), 0)

    def test_cancel_open_existing_does_not_create_experiment(self) -> None:
        self.window.tabs.setCurrentIndex(4)
        with patch.object(QFileDialog, "getExistingDirectory", return_value=""), patch.object(
            self.window, "open_experiment"
        ) as open_project:
            self.window.open_existing_experiment()
            open_project.assert_not_called()
        self.assertEqual(self.window.tabs.currentIndex(), 4)

    def test_recording_roles_are_friendly_but_api_codes_stay_unchanged(self) -> None:
        roles = {
            self.window.label_combo.itemText(i): self.window.label_combo.itemData(i)
            for i in range(self.window.label_combo.count())
        }
        self.assertEqual(roles["Laser recording"], "laser")
        self.assertEqual(roles["Matched comparison (same setup)"], "matched_control")

    def test_laser_capture_prompts_for_matched_control(self) -> None:
        self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("laser"))
        with patch.object(self.window, "update_estimate"):
            self.window._capture_added({"captures": [{"label": "laser"}]})
        self.assertEqual(self.window.label_combo.currentData(), "matched_control")
        self.assertIn("matched comparison", self.window.status.currentMessage().lower())

    def test_capture_next_step_is_localized_and_does_not_follow_another_workspace(self) -> None:
        self.window._change_language("es")
        with patch.object(self.window, "update_estimate"):
            self.window._capture_added({"captures": [{"label": "laser"}]})
        self.assertIn("grabación de comparación", self.window.capture_guidance.text())
        self.assertEqual(self.window.status.currentMessage(), self.window.capture_guidance.text())
        self.assertTrue(self.window.capture_guidance.wordWrap())
        self.assertEqual(self.window.label_combo.currentData(), "matched_control")
        self.window._change_language("ar")
        self.assertIn("تسجيلًا للمقارنة", self.window.capture_guidance.text())
        self.window.experiment_path.setText(str(self.root / "empty-experiment"))
        self.assertTrue(self.window.open_experiment())
        self.assertTrue(self.window.capture_guidance.isHidden())
        self.assertFalse(self.window.capture_guidance.text())

    def test_demo_and_own_experiment_use_distinct_folders(self) -> None:
        own = Path(self.window.experiment_path.text())
        demo = Path(self.window.demo_experiment_path.text())
        self.assertEqual(own.name, "my-first-experiment")
        self.assertEqual(demo.name, "bundled-demo")
        self.assertNotEqual(own, demo)

    def test_implicit_open_during_add_capture_keeps_selected_file_and_role(self) -> None:
        """Selecting a recording before opening an experiment must not erase it."""
        video = self.root / "my-video.mp4"
        self.window.source_path.setText(str(video))
        self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("matched_control"))
        with patch("gui.lab_dashboard.app_api.add_capture", return_value={"captures": []}) as add, patch.object(
            self.window, "_run_worker", side_effect=lambda _title, task, _done: task()
        ) as worker, patch.object(self.window, "_error") as error:
            self.window.add_capture()
        error.assert_not_called()
        worker.assert_called_once()
        self.assertTrue((self.window.experiment_dir / "manifest.json").exists())
        self.assertEqual(add.call_args.kwargs["source"], video)
        self.assertEqual(add.call_args.kwargs["label"], "matched_control")
        self.assertEqual(self.window.source_path.text(), str(video))
        self.assertEqual(self.window.label_combo.currentData(), "matched_control")

    def test_add_capture_worker_uses_submission_settings_not_live_widgets(self) -> None:
        source = self.root / "synthetic-recording.mp4"
        self.window.source_path.setText(str(source))
        self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("matched_control"))
        self.window.frame_interval.setValue(17)
        with patch("gui.lab_dashboard.app_api.add_capture") as add, patch.object(
            self.window, "_run_worker"
        ) as worker:
            self.window.add_capture()
            self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("laser"))
            self.window.frame_interval.setValue(31)
            worker.call_args.args[1]()
        self.assertEqual(add.call_args.kwargs["source"], source)
        self.assertEqual(add.call_args.kwargs["label"], "matched_control")
        self.assertEqual(add.call_args.kwargs["frame_interval"], 17)

    def test_add_capture_fields_have_labels_and_can_be_focused_by_keyboard(self) -> None:
        self.window.show()
        self.window.setup_steps.setCurrentIndex(1)
        QTest.qWait(20)
        for caption, field, shortcut in (
            ("Video or image folder", self.window.source_path, Qt.Key_V),
            ("Recording type", self.window.kind_combo, Qt.Key_T),
            ("What is this recording?", self.window.label_combo, Qt.Key_R),
        ):
            with self.subTest(caption=caption):
                self.assertTrue(any(label.buddy() is field for label in self.window.findChildren(QLabel)))
                self.window.add_capture_button.setFocus()
                QTest.keyClick(self.window, shortcut, Qt.AltModifier)
                self.assertTrue(field.hasFocus())

    def test_project_and_capture_fact_fields_have_associated_labels(self) -> None:
        for caption, field in (
            ("Directory", self.window.experiment_path),
            ("Footage type", self.window.footage_class_combo),
            ("Laser pattern", self.window.laser_pattern_combo),
            ("Wavelength", self.window.wavelength_nm),
            ("Projection surface", self.window.surface_combo),
        ):
            with self.subTest(caption=caption):
                labels = self.window.findChildren(QLabel)
                self.assertTrue(any(label.text() == caption and label.buddy() is field for label in labels))

    def test_capture_form_uses_vertical_scrolling_at_large_text(self) -> None:
        self.window.show()
        self.window.resize(760, 520)
        self.window.setup_steps.setCurrentIndex(1)
        capture_scroll = self.window.setup_steps.currentWidget().findChild(QScrollArea)
        for language in ("en", "es", "ar"):
            with self.subTest(language=language):
                self.window._change_language(language)
                self.window._change_accessibility(appearance="high_contrast", text_scale=150)
                for advanced in (False, True):
                    self.window.capture_advanced_button.setChecked(advanced)
                    QTest.qWait(30)
                    self.assertEqual(capture_scroll.horizontalScrollBar().maximum(), 0)
                    self.assertGreater(capture_scroll.verticalScrollBar().maximum(), 0)

    def test_real_add_capture_recovers_after_a_missing_image_folder(self) -> None:
        self.window.kind_combo.setCurrentText("image-set")
        self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("laser"))
        missing = self.root / "missing"
        images = self.root / "synthetic"
        images.mkdir()
        fixture = Path(__file__).resolve().parents[1] / "docs" / "field-test" / "geometric.png"
        (images / "probe.png").write_bytes(fixture.read_bytes())

        def add(source: Path) -> None:
            self.window.source_path.setText(str(source))
            self.window.add_capture()
            deadline = monotonic() + 15
            while self.window.worker is not None and monotonic() < deadline:
                QTest.qWait(10)
            self.assertIsNone(self.window.worker)

        with patch.object(self.window, "_error") as error:
            add(missing)
            self.assertFalse(load_manifest(self.window.experiment_dir)["captures"])
            self.assertEqual(self.window.source_path.text(), str(missing))
            error.assert_called_once()
            add(images)
        captures = load_manifest(self.window.experiment_dir)["captures"]
        self.assertEqual([capture["label"] for capture in captures], ["laser"])
        error.assert_called_once()
        self.assertIn("matched comparison", self.window.status.currentMessage().lower())

    def test_add_capture_wrong_source_kind_stops_before_decoding_and_accepts_a_single_image(self):
        window = self.window
        self.assertTrue(window.open_experiment())
        experiment = window.experiment_dir
        manifest_before = (experiment / "manifest.json").read_bytes()
        folder = self.root / "FIXTURE_PRIVATE_IMAGES"
        folder.mkdir()
        image = folder / "single.PNG"
        fixture = Path(__file__).resolve().parents[1] / "docs" / "field-test" / "geometric.png"
        image.write_bytes(fixture.read_bytes())
        video = self.root / "FIXTURE_PRIVATE_VIDEO.mp4"
        video.write_bytes(b"synthetic fixture; deliberately not a real clip")

        def add(kind, source):
            window.kind_combo.setCurrentIndex(window.kind_combo.findData(kind))
            window.source_path.setText(str(source))
            window.add_capture()
            deadline = monotonic() + 15
            while window.worker is not None and monotonic() < deadline:
                QTest.qWait(10)
            self.assertIsNone(window.worker)

        with patch.object(window, "_error") as error, patch(
            "gui.lab_dashboard._opencv_import_record", side_effect=AssertionError("Do not load decoder")
        ) as probe:
            for kind, source, expected in (
                ("video", folder, "You chose a folder."),
                ("image-set", video, "For a video file"),
            ):
                with self.subTest(kind=kind):
                    add(kind, source)
                    message = error.call_args.args[0]
                    self.assertIn(expected, message)
                    self.assertNotIn("FIXTURE_PRIVATE", message)
                    self.assertEqual(window.source_path.text(), str(source))
                    self.assertEqual((experiment / "manifest.json").read_bytes(), manifest_before)
            probe.assert_not_called()
        add("image-set", image)
        self.assertEqual(len(load_manifest(experiment)["captures"]), 1)

    def test_add_capture_stops_before_import_when_native_runtime_probe_fails(self) -> None:
        images = self.root / "synthetic"
        images.mkdir()
        fixture = Path(__file__).resolve().parents[1] / "docs" / "field-test" / "geometric.png"
        (images / "probe.png").write_bytes(fixture.read_bytes())
        self.window.kind_combo.setCurrentIndex(self.window.kind_combo.findData("image-set"))
        self.window.source_path.setText(str(images))

        def submit():
            self.window.add_capture()
            deadline = monotonic() + 15
            while self.window.worker is not None and monotonic() < deadline:
                QTest.qWait(10)
            self.assertIsNone(self.window.worker)

        with patch("gui.lab_dashboard._opencv_import_record",
                   side_effect=[{"status": "failed", "failure": "shared_library_load_failed"},
                                {"status": "available"}]), patch.object(self.window, "_error") as errors:
            submit()
            self.assertFalse(load_manifest(self.window.experiment_dir)["captures"])
            self.assertEqual(self.window.source_path.text(), str(images))
            errors.assert_called_once()
            self.assertIn("could not load its image and video tools", errors.call_args.args[0])
            self.assertIn("No capture was added", errors.call_args.args[0])
            submit()

        self.assertEqual(len(load_manifest(self.window.experiment_dir)["captures"]), 1)
        errors.assert_called_once()

    def test_add_capture_stops_if_native_check_cannot_start(self) -> None:
        self.window.source_path.setText(str(self.root / "synthetic-video.mp4"))
        with patch("gui.lab_dashboard._opencv_import_record", return_value={"status": "probe_failed"}), patch(
            "gui.lab_dashboard.app_api.add_capture"
        ) as add, patch.object(self.window, "_error") as error:
            self.window.add_capture()
            deadline = monotonic() + 15
            while self.window.worker is not None and monotonic() < deadline:
                QTest.qWait(10)
            self.assertIsNone(self.window.worker)
            add.assert_not_called()
            error.assert_called_once()
            self.assertIn("could not check its image and video tools", error.call_args.args[0])
            self.assertIn("No capture was added", error.call_args.args[0])
            self.assertFalse(load_manifest(self.window.experiment_dir)["captures"])
            self.assertTrue(self.window.source_path.text().endswith("synthetic-video.mp4"))

    def test_empty_source_does_not_implicitly_create_experiment(self) -> None:
        self.assertFalse((self.root / "my-first-experiment").exists())
        with patch.object(self.window, "_error") as error, patch.object(
            self.window, "_run_worker"
        ) as worker:
            self.window.add_capture()
        error.assert_called_once()
        worker.assert_not_called()
        self.assertIsNone(self.window.experiment_dir)
        self.assertFalse((self.root / "my-first-experiment").exists())

    def test_explicit_switch_resets_pending_capture_selection(self) -> None:
        self.window.source_path.setText("old-capture.mp4")
        self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("control"))
        self.window.experiment_path.setText(str(self.root / "fresh-project"))
        self.assertTrue(self.window.open_experiment())
        self.assertEqual(self.window.source_path.text(), "")
        self.assertEqual(self.window.label_combo.currentData(), "laser")

    def test_implicit_capture_cannot_write_to_practice_demo(self) -> None:
        demo = self.root / "existing-demo"
        manifest = app_api.create_experiment(demo)
        manifest["experiment_purpose"] = "demo"
        write_manifest(demo, manifest)
        before = (demo / "manifest.json").read_bytes()
        self.window.experiment_path.setText(str(demo))
        self.window.source_path.setText("private-video.mp4")
        self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("matched_control"))
        with patch.object(self.window, "_error") as error, patch.object(
            self.window, "_run_worker"
        ) as worker:
            self.window.add_capture()
        error.assert_called_once()
        self.assertIn("practice demo", error.call_args.args[0].lower())
        worker.assert_not_called()
        self.assertIsNone(self.window.experiment_dir)
        self.assertEqual(self.window.source_path.text(), "private-video.mp4")
        self.assertEqual(self.window.label_combo.currentData(), "matched_control")
        self.assertEqual((demo / "manifest.json").read_bytes(), before)

    def test_active_practice_demo_rejects_new_personal_capture(self) -> None:
        self._open_demo()
        self.window.source_path.setText("private-video.mp4")
        with patch.object(self.window, "_error") as error, patch.object(
            self.window, "_run_worker"
        ) as worker:
            self.window.add_capture()
        error.assert_called_once()
        self.assertIn("practice demo", error.call_args.args[0].lower())
        worker.assert_not_called()

    def _open_demo(self) -> Path:
        demo = self.root / "saved-demo"
        manifest = app_api.create_experiment(demo)
        manifest["experiment_purpose"] = "demo"
        write_manifest(demo, manifest)
        self.window.experiment_path.setText(str(demo))
        self.assertTrue(self.window.open_experiment())
        return demo

    def test_demo_to_personal_experiment_preserves_demo_and_clears_review(self) -> None:
        demo = self._open_demo()
        before = (demo / "manifest.json").read_bytes()
        self.window.latest_report = {"run_id": "old-demo"}
        personal = self.root / "my-recording"
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(personal)), patch.object(
            self.window, "browse_source"
        ) as browse:
            self.window.analyze_my_footage()
        self.assertEqual(self.window.experiment_dir, personal)
        self.assertFalse(self.window.is_demo_experiment)
        self.assertIsNone(self.window.latest_report)
        self.assertTrue(self.window.demo_banner.isHidden())
        self.assertEqual((demo / "manifest.json").read_bytes(), before)
        self.assertEqual(load_manifest(personal)["captures"], [])
        browse.assert_called_once()

    def test_cancel_demo_to_personal_preserves_all_context(self) -> None:
        demo = self._open_demo()
        with patch.object(QFileDialog, "getExistingDirectory", return_value=""), patch.object(
            self.window, "browse_source"
        ) as browse:
            self.window.analyze_my_footage()
        self.assertEqual(self.window.experiment_dir, demo)
        self.assertEqual(self.window.experiment_path.text(), str(demo))
        self.assertTrue(self.window.is_demo_experiment)
        browse.assert_not_called()
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), ["preferences.json", "saved-demo"])

    def test_selecting_demo_for_personal_footage_is_rejected(self) -> None:
        demo = self._open_demo()
        before = (demo / "manifest.json").read_bytes()
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(demo)), patch.object(
            self.window, "browse_source"
        ) as browse, patch.object(QMessageBox, "warning") as warning:
            self.window.analyze_my_footage()
        warning.assert_called_once()
        browse.assert_not_called()
        self.assertEqual((demo / "manifest.json").read_bytes(), before)
        self.assertEqual(self.window.experiment_dir, demo)

    def test_failed_personal_open_keeps_demo_and_does_not_select_media(self) -> None:
        demo = self._open_demo()
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(self.root / "personal")), patch(
            "gui.lab_dashboard.app_api.create_experiment", side_effect=OSError("Folder is read-only")
        ), patch.object(self.window, "browse_source") as browse, patch.object(QMessageBox, "warning"):
            self.window.analyze_my_footage()
        self.assertEqual(self.window.experiment_dir, demo)
        self.assertEqual(self.window.experiment_path.text(), str(demo))
        self.assertTrue(self.window.is_demo_experiment)
        browse.assert_not_called()

    def test_returning_user_opens_persisted_demo_as_practice(self) -> None:
        demo = self._open_demo()
        self.window.is_demo_experiment = False
        self.window._open_recent_experiment(demo)
        self.assertTrue(self.window.is_demo_experiment)
        self.assertFalse(self.window.demo_banner.isHidden())

    def test_cancel_source_picker_does_not_change_existing_selection(self) -> None:
        self.window.source_path.setText("original.mp4")
        with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")):
            self.window.browse_source()
        self.assertEqual(self.window.source_path.text(), "original.mp4")

    def test_open_existing_wrong_folder_preserves_active_demo_and_folder(self) -> None:
        demo = self._open_demo()
        wrong = self.root / "unrelated-folder"
        wrong.mkdir()
        marker = wrong / "keep.txt"
        marker.write_text("unrelated work")
        self.window.tabs.setCurrentIndex(4)
        self.window.source_path.setText("pending.mp4")
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(wrong)), patch.object(
            self.window, "_error"
        ) as error:
            self.window.open_existing_experiment()
        error.assert_called_once()
        self.assertIn("manifest.json", error.call_args.args[0])
        self.assertEqual(self.window.experiment_dir, demo)
        self.assertEqual(self.window.experiment_path.text(), str(demo))
        self.assertEqual(self.window.tabs.currentIndex(), 4)
        self.assertEqual(self.window.source_path.text(), "pending.mp4")
        self.assertEqual(list(wrong.iterdir()), [marker])
        self.assertEqual(marker.read_text(), "unrelated work")

    def test_missing_recent_experiment_is_not_recreated(self) -> None:
        demo = self._open_demo()
        missing = self.root / "removed-experiment"
        self.window.tabs.setCurrentIndex(4)
        with patch.object(self.window, "_error") as error:
            self.window._open_recent_experiment(missing)
        error.assert_called_once()
        self.assertFalse(missing.exists())
        self.assertEqual(self.window.experiment_dir, demo)
        self.assertEqual(self.window.experiment_path.text(), str(demo))
        self.assertEqual(self.window.tabs.currentIndex(), 4)

    def test_invalid_recent_manifest_preserves_display_and_pending_capture(self) -> None:
        demo = self._open_demo()
        invalid = self.root / "invalid-experiment"
        invalid.mkdir()
        manifest = invalid / "manifest.json"
        manifest.write_text("incomplete JSON {")
        self.window.tabs.setCurrentIndex(4)
        self.window.source_path.setText("pending.mp4")
        report = {"run_id": "current-review"}
        self.window.latest_report = report
        with patch.object(self.window, "_error") as error:
            self.window._open_recent_experiment(invalid)
        error.assert_called_once()
        self.assertEqual(self.window.experiment_dir, demo)
        self.assertEqual(self.window.experiment_path.text(), str(demo))
        self.assertEqual(self.window.tabs.currentIndex(), 4)
        self.assertEqual(self.window.source_path.text(), "pending.mp4")
        self.assertIs(self.window.latest_report, report)
        self.assertEqual(manifest.read_text(), "incomplete JSON {")

    def test_reopening_current_manifest_does_not_require_write_permission(self) -> None:
        experiment = self.root / "read-only-experiment"
        original = app_api.create_experiment(experiment)
        before = (experiment / "manifest.json").read_bytes()
        with patch("laserlab.app_api.write_manifest", side_effect=PermissionError("Read only")), patch(
            "laserlab.manifest.write_manifest", side_effect=PermissionError("Read only")
        ):
            reopened = app_api.create_experiment(experiment)
        self.assertEqual(reopened, original)
        self.assertEqual((experiment / "manifest.json").read_bytes(), before)

    def test_reopening_legacy_manifest_still_persists_needed_defaults(self) -> None:
        for missing_top_level in (False, True):
            with self.subTest(missing_top_level=missing_top_level):
                experiment = self.root / f"legacy-{missing_top_level}"
                legacy = app_api.create_experiment(experiment)
                if missing_top_level:
                    legacy.pop("analysis_plan")
                legacy["study_context"].pop("privacy_acknowledged")
                write_manifest(experiment, legacy)
                with patch("laserlab.manifest.write_manifest", wraps=write_manifest) as persist:
                    reopened = app_api.create_experiment(experiment)
                persist.assert_called_once()
                saved = load_manifest(experiment)
                self.assertEqual(saved, reopened)
                self.assertEqual(saved["experiment_id"], legacy["experiment_id"])
                self.assertIn("analysis_plan", saved)
                self.assertIn("privacy_acknowledged", saved["study_context"])

    def test_malformed_metadata_cannot_partially_switch_the_active_experiment(self) -> None:
        demo = self._open_demo()
        mutations = (
            lambda m: m["study_context"].update(confidence="invalid"),
            lambda m: m["analysis_plan"].update(primary_metric=[]),
            lambda m: m.update(captures=[{"metadata": None, "frames": []}]),
            lambda m: m.update(psychophysics_trials={"source": None}),
            lambda m: m["preprocessing_profiles"]["baseline"].update(variants=None),
            lambda m: m.update(symbol_transcriptions={"records": None}),
            lambda m: m.update(external_dataset_references=None),
        )
        report = {"run_id": "current-review"}
        for index, mutate in enumerate(mutations):
            with self.subTest(case=index):
                self.window.experiment_path.setText(str(demo))
                self.assertTrue(self.window.open_experiment())
                self.window.profile_combo.setCurrentText("baseline")
                target = self.root / f"malformed-{index}"
                manifest = deepcopy(app_api.create_experiment(target))
                mutate(manifest)
                write_manifest(target, manifest)
                before = (target / "manifest.json").read_bytes()
                self.window.latest_report = report
                self.window.tabs.setCurrentIndex(4)
                self.window.source_path.setText("pending.mp4")
                with patch.object(QFileDialog, "getExistingDirectory", return_value=str(target)), patch.object(
                    self.window, "_error"
                ) as error:
                    self.window.open_existing_experiment()
                error.assert_called_once()
                self.assertEqual(self.window.experiment_dir, demo)
                self.assertEqual(self.window.experiment_path.text(), str(demo))
                self.assertTrue(self.window.is_demo_experiment)
                self.assertEqual(self.window.tabs.currentIndex(), 4)
                self.assertEqual(self.window.source_path.text(), "pending.mp4")
                self.assertIs(self.window.latest_report, report)
                self.assertEqual((target / "manifest.json").read_bytes(), before)

    def test_unreadable_sealed_review_keeps_the_previous_experiment_open(self) -> None:
        demo = self._open_demo()
        for corrupt_report in (False, True):
            with self.subTest(corrupt_report=corrupt_report):
                self.window.experiment_path.setText(str(demo))
                self.assertTrue(self.window.open_experiment())
                target = self.root / f"sealed-{corrupt_report}"
                manifest = app_api.create_experiment(target)
                manifest["outputs"] = {"review_state": "blinded", "latest_run": "runs/sealed"}
                manifest["captures"] = [{"capture_id": "hidden-capture", "label": "laser", "frames": [], "metadata": {}}]
                write_manifest(target, manifest)
                if corrupt_report:
                    run = target / "runs" / "sealed"
                    run.mkdir(parents=True)
                    (run / "report.json").write_text("incomplete JSON {")
                self.window.tabs.setCurrentIndex(4)
                self.window.source_path.setText("pending.mp4")
                self.window.latest_report = {"run_id": "current-review"}
                with patch.object(QFileDialog, "getExistingDirectory", return_value=str(target)), patch.object(
                    self.window, "_error"
                ) as error:
                    self.window.open_existing_experiment()
                error.assert_called_once()
                self.assertIn("sealed review", error.call_args.args[0])
                self.assertEqual(self.window.experiment_dir, demo)
                self.assertEqual(self.window.experiment_path.text(), str(demo))
                self.assertEqual(self.window.tabs.currentIndex(), 4)
                self.assertEqual(self.window.latest_report["run_id"], "current-review")
                self.assertEqual(self.window.source_path.text(), "pending.mp4")

    def test_inconsistent_sealed_review_is_rejected_before_switching(self) -> None:
        demo = self._open_demo()
        target = self.root / "inconsistent-review"
        manifest = app_api.create_experiment(target)
        manifest["outputs"] = {"review_state": "blinded", "latest_run": "runs/sealed"}
        write_manifest(target, manifest)
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(target)), patch.object(
            self.window, "_error"
        ) as error, patch("gui.lab_dashboard.app_api.load_latest_report", return_value={"review_state": {"unblinded": True}}):
            self.window.open_existing_experiment()
        error.assert_called_once()
        self.assertEqual(self.window.experiment_dir, demo)
        self.assertEqual(self.window.experiment_path.text(), str(demo))

    def test_opening_a_valid_sealed_demo_uses_its_verified_report_once(self) -> None:
        payload = app_api.run_bundled_demo(self.root / "sealed-demo", max_frames=1)
        target = Path(payload["experiment_dir"])
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(target)), patch.object(
            self.window, "_error"
        ) as error, patch("gui.lab_dashboard.app_api.load_latest_report", wraps=app_api.load_latest_report) as load:
            self.window.open_existing_experiment()
        error.assert_not_called()
        load.assert_called_once_with(target)
        self.assertEqual(self.window.experiment_dir, target)
        self.assertFalse(self.window._review_is_unblinded())
        self.assertFalse(self.window.tabs.isTabVisible(0))
        self.assertFalse(self.window.tabs.isTabVisible(1))

    def test_malformed_sealed_report_fields_cannot_partially_switch_workspace(self) -> None:
        demo = self._open_demo()
        payload = app_api.run_bundled_demo(self.root / "report-validation", max_frames=1)
        target = Path(payload["experiment_dir"])
        original = app_api.load_latest_report(target)
        report_path = Path(original["local_paths"]["report_json"])
        original["top_candidates"] = [{"blind_id": "B001", "primary_metric_score": 0.0}]
        mutations = (
            lambda r: r.update(review_session=None),
            lambda r: r.update(summary=None),
            lambda r: r.update(interpretation=None),
            lambda r: r["interpretation"].update(what_this_means=12),
            lambda r: r.update(badges=None),
            lambda r: r.update(top_candidates=None),
            lambda r: r.update(top_candidates=[None]),
            lambda r: r["top_candidates"][0].update(primary_metric_measurement=None),
            lambda r: r["top_candidates"][0].update(ocr_text=None),
            lambda r: r["top_candidates"][0].update(primary_metric_score="invalid"),
            lambda r: r["top_candidates"][0].update(review_annotation={"flags": [{}]}),
            lambda r: r["top_candidates"][0].update(candidate_rois=[None]),
            lambda r: r["top_candidates"][0].update(ocr_ensemble=None),
            lambda r: r["top_candidates"][0].update(processed_path=[]),
            lambda r: r["top_candidates"][0].update(detector_family_scores={"fft": "invalid"}),
        )
        for index, mutate in enumerate(mutations):
            with self.subTest(case=index):
                malformed = deepcopy(original)
                mutate(malformed)
                write_json(report_path, malformed)
                before = report_path.read_bytes()
                self.window.tabs.setCurrentIndex(4)
                self.window.source_path.setText("pending.mp4")
                current = {"run_id": "current-review"}
                self.window.latest_report = current
                self.window.review_note.setPlainText("unsaved review note")
                with patch.object(QFileDialog, "getExistingDirectory", return_value=str(target)), patch.object(
                    self.window, "_error"
                ) as error:
                    self.window.open_existing_experiment()
                error.assert_called_once()
                self.assertEqual(self.window.experiment_dir, demo)
                self.assertEqual(self.window.experiment_path.text(), str(demo))
                self.assertEqual(self.window.tabs.currentIndex(), 4)
                self.assertEqual(self.window.source_path.text(), "pending.mp4")
                self.assertEqual(self.window.review_note.toPlainText(), "unsaved review note")
                self.assertIs(self.window.latest_report, current)
                self.assertEqual(report_path.read_bytes(), before)

    def test_capture_passes_canonical_role_to_api(self) -> None:
        self.window.experiment_path.setText(str(self.root / "personal"))
        self.assertTrue(self.window.open_experiment())
        self.window.source_path.setText("recording.mp4")
        for role in ("laser", "matched_control", "control", "sensor_noise", "synthetic_positive", "synthetic_negative"):
            self.window.label_combo.setCurrentIndex(self.window.label_combo.findData(role))
            with patch("gui.lab_dashboard.app_api.add_capture", return_value={}) as add, patch.object(
                self.window, "_run_worker", side_effect=lambda _label, task, _done: task()
            ):
                self.window.add_capture()
            self.assertEqual(add.call_args.kwargs["label"], role)

    def test_failed_demo_keeps_session_comparison_and_pending_capture(self) -> None:
        active = self.root / "active-experiment"
        self.window.experiment_dir = active
        self.window.experiment_path.setText(str(active))
        comparison = {"_snapshot_sha256": "reviewed-comparison"}
        directories = [self.root / "first", self.root / "second"]
        self.window.session_comparison = comparison
        self.window.comparison_directories = directories
        self.window.session_comparison_details.setPlainText("Existing comparison")
        self.window.session_privacy.setChecked(True)
        self.window.source_path.setText("pending-private-video.mp4")
        self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("matched_control"))

        with patch.object(self.window, "_run_worker") as worker:
            self.window.run_fixture_demo()
        worker.assert_called_once()
        # Simulate a failed codec/fixture task without completing the worker.
        with patch("gui.lab_dashboard.app_api.run_bundled_demo", side_effect=RuntimeError("decoder unavailable")):
            with self.assertRaisesRegex(RuntimeError, "decoder unavailable"):
                worker.call_args.args[1]()

        self.assertEqual(self.window.experiment_dir, active)
        self.assertEqual(self.window.experiment_path.text(), str(active))
        self.assertIs(self.window.session_comparison, comparison)
        self.assertEqual(self.window.comparison_directories, directories)
        self.assertEqual(self.window.session_comparison_details.toPlainText(), "Existing comparison")
        self.assertTrue(self.window.session_privacy.isChecked())
        self.assertEqual(self.window.source_path.text(), "pending-private-video.mp4")
        self.assertEqual(self.window.label_combo.currentData(), "matched_control")

    def test_successful_demo_switch_resets_old_comparison_and_pending_capture(self) -> None:
        self.window.experiment_dir = self.root / "active-experiment"
        self.window.session_comparison = {"_snapshot_sha256": "reviewed-comparison"}
        self.window.comparison_directories = [self.root / "first"]
        self.window.session_comparison_details.setPlainText("Old comparison")
        self.window.session_privacy.setChecked(True)
        self.window.source_path.setText("pending-private-video.mp4")
        self.window.label_combo.setCurrentIndex(self.window.label_combo.findData("matched_control"))

        demo = self.root / "finished-demo"
        with patch.object(self.window, "_analysis_finished"), patch.object(
            self.window, "_remember_experiment"
        ), patch("gui.lab_dashboard.app_api.create_experiment", return_value={"captures": []}):
            self.window._demo_finished({"experiment_dir": str(demo), "run": {"run_id": "demo"}})

        self.assertEqual(self.window.experiment_dir, demo)
        self.assertTrue(self.window.is_demo_experiment)
        self.assertIsNone(self.window.session_comparison)
        self.assertEqual(self.window.comparison_directories, [])
        self.assertIn("unavailable", self.window.session_comparison_details.toPlainText())
        self.assertFalse(self.window.session_privacy.isChecked())
        self.assertFalse(self.window.session_export_button.isEnabled())
        self.assertEqual(self.window.source_path.text(), "")
        self.assertEqual(self.window.label_combo.currentData(), "laser")

    def test_running_demo_does_not_switch_active_experiment_early(self) -> None:
        personal = self.root / "personal"
        self.window.experiment_dir = personal
        self.window.experiment_path.setText(str(personal))
        with patch.object(self.window, "_run_worker") as worker:
            self.window.run_fixture_demo()
        worker.assert_called_once()
        self.assertEqual(self.window.experiment_dir, personal)
        self.assertEqual(self.window.experiment_path.text(), str(personal))

    def test_walkthrough_is_optional_and_revisitable(self) -> None:
        from gui.walkthrough import WalkthroughDialog

        guides = []
        with patch.object(WalkthroughDialog, "exec_", new=lambda dialog: guides.append(dialog.guide.toPlainText())):
            self.window.home_walkthrough_button.click()
            self.window.home_walkthrough_button.click()
        self.assertEqual(len(guides), 2)
        self.assertEqual(guides[0], guides[1])
        self.assertIn("not matched scientific controls", guides[0])

    def test_log_folder_failure_is_reported_without_exposing_the_local_path(self) -> None:
        state = self.root / "synthetic-private-folder-name"
        state.write_text("not a directory", encoding="utf-8")
        with patch("gui.lab_dashboard.get_state_dir", return_value=state), patch(
            "gui.lab_dashboard.QDesktopServices.openUrl"
        ) as open_url, patch.object(self.window, "_error") as error:
            self.window.open_log_folder()
        open_url.assert_not_called()
        error.assert_called_once()
        self.assertIn("could not open its log folder", error.call_args.args[0])
        self.assertNotIn(state.name, error.call_args.args[0])
        self.assertEqual(state.read_text(encoding="utf-8"), "not a directory")

    def test_log_folder_menu_reports_a_missing_file_manager_and_allows_retry(self) -> None:
        state = self.root / "state"
        action = next(
            action for menu in self.window.menuBar().actions() if menu.menu() is not None
            for action in menu.menu().actions() if action.text() == "Open Log Folder"
        )
        with patch("gui.lab_dashboard.get_state_dir", return_value=state), patch(
            "gui.lab_dashboard.QDesktopServices.openUrl", side_effect=[False, True]
        ) as open_url, patch.object(self.window, "_error") as error:
            action.trigger()
            action.trigger()
        self.assertEqual(open_url.call_count, 2)
        self.assertEqual(Path(open_url.call_args.args[0].toLocalFile()).resolve(), (state / "logs").resolve())
        error.assert_called_once()
        self.assertIn("file manager", error.call_args.args[0])

    def test_support_link_opens_only_fixed_url_without_experiment_data(self) -> None:
        from gui.lab_dashboard import ISSUE_FORMS_PAGE
        with patch("gui.lab_dashboard.QDesktopServices.openUrl", return_value=True) as open_url:
            self.window.open_support_page(ISSUE_FORMS_PAGE)
            self.window.open_support_page("https://example.com/private")
        open_url.assert_called_once()
        self.assertEqual(open_url.call_args.args[0].toString(), ISSUE_FORMS_PAGE)


if __name__ == "__main__":
    unittest.main()
