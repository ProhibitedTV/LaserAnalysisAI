"""Release identity/preservation checks with real Git history and fake compilers."""
from __future__ import annotations

import contextlib
import hashlib
import io
import tarfile
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import build_release as release


class ReleaseBuildTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.parent = Path(temporary.name).resolve()
        self.root = self.parent / "checkout"
        self.root.mkdir()
        self.output = self.parent / "output"
        self.target = release.default_target()
        (self.root / ".gitignore").write_text("build/\ndist/\nsample_media/private-*\n")
        (self.root / "README.md").write_text("Public usage notes")
        (self.root / "LICENSE").write_text("Public license")
        media = self.root / "sample_media"
        media.mkdir()
        for name in release.BUNDLED_METADATA:
            (media / name).write_text("{}" if name.endswith(".json") else "Public attribution")
        (media / "public.mp4").write_bytes(b"public fixture")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-qm", "Public test source")
        self.revision = self.git("rev-parse", "HEAD").strip()
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stack.enter_context(patch.object(release, "ROOT", self.root))
        self.stack.enter_context(patch.dict(os.environ, {"GITHUB_REF": ""}))
        self.stack.enter_context(patch.object(release, "FIXTURE_CATALOG", [{"filename": "public.mp4", "redistributable": True}]))
        self.validate = self.stack.enter_context(patch.object(release, "validate_fixture_catalog", return_value=[]))
        self.commands = []
        self.compiler = self.stack.enter_context(patch.object(release, "_run", side_effect=self.fake_compile))
        self.smoke = self.stack.enter_context(patch.object(release, "_smoke"))

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=Release Test", "-c", "user.email=release-test@example.invalid",
                               *args], cwd=self.root, check=True, capture_output=True, text=True).stdout

    def fake_compile(self, command):
        self.commands.append(command)
        destination = Path(command[command.index("--distpath") + 1])
        name = command[command.index("--name") + 1]
        (destination / release.executable_name(name)).write_bytes((name + " native fixture").encode())

    def build(self, **kwargs):
        return release.build_release(self.output, self.target, **kwargs)

    def test_candidate_identity_checksums_and_allow_listed_resources(self):
        # Ignored personal files must not enter embedded or external resources.
        (self.root / "sample_media/private-person.mp4").write_bytes(b"PRIVATE MEDIA")
        archive = self.build()
        self.assertIn(f"-candidate-{self.revision[:12]}-", archive.name)
        bundle = archive.with_suffix("")
        info = json.loads((bundle / "BUILD-INFO.json").read_text())
        self.assertEqual(info["source_revision"], self.revision)
        self.assertEqual(info["source_tree"], self.git("rev-parse", "HEAD^{tree}").strip())
        self.assertEqual(info["build_channel"], "candidate")
        self.assertFalse(info["source_dirty"])
        self.assertIsNone(info["release_tag"])
        self.assertNotIn(str(self.root), json.dumps(info))
        self.assertEqual(archive.with_name(archive.name + ".sha256").read_bytes(),
                         f"{hashlib.sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n".encode())
        checksums = dict(line.split("  ", 1)[::-1] for line in (bundle / "SHA256SUMS").read_text().splitlines())
        self.assertIn("BUILD-INFO.json", checksums)
        with zipfile.ZipFile(archive) as zipped:
            self.assertFalse(any("private-person" in name for name in zipped.namelist()))
            names = {str(Path(name).relative_to(bundle.name)).replace("\\", "/") for name in zipped.namelist()}
            self.assertEqual(names, set(checksums) | {"SHA256SUMS"})
            for name, digest in checksums.items():
                self.assertEqual(hashlib.sha256(zipped.read(bundle.name + "/" + name)).hexdigest(), digest)
        for command in self.commands:
            embedded = Path(command[command.index("--add-data") + 1].rsplit(os.pathsep, 1)[0])
            self.assertNotEqual(embedded, self.root / "sample_media")
            self.assertEqual({path.name for path in embedded.iterdir()}, set(release.BUNDLED_METADATA) | {"public.mp4"})
            identity_entry = next(entry for entry in command if release.BUILD_IDENTITY_RESOURCE in entry)
            identity_file, destination = identity_entry.rsplit(os.pathsep, 1)
            self.assertEqual(destination, ".")
            self.assertEqual(json.loads(Path(identity_file).read_text()), {
                key: info[key] for key in ("version", "source_revision", "target", "build_channel")
            })
        self.assertEqual(self.smoke.call_args.kwargs["build_identity"]["source_revision"], self.revision)

    def test_explicitly_authorized_fonts_are_embedded_in_both_products_and_archive(self):
        from laserlab.branding import BRAND_FONT_VARIANTS
        font_root = self.parent / "approved-fonts"
        font_root.mkdir()
        sample = b"sample-font-test-data" * 128
        expected = {}
        for _, filename, _ in BRAND_FONT_VARIANTS.values():
            (font_root / filename).write_bytes(sample)
            expected[filename] = hashlib.sha256(sample).hexdigest()
        permission = "CodeOfReality fonts: copyright holders authorize this specific LaserLab binary distribution.\\n"
        (font_root / release.FONT_RIGHTS_NOTICE).write_text(permission, encoding="utf-8")
        with patch.dict(os.environ, {
            "LASERLAB_RELEASE_FONTS_DIR": str(font_root),
            "LASERLAB_FONT_REDISTRIBUTION_CONFIRMED": "yes",
        }), patch.object(release, "_expected_font_hashes", return_value=expected):
            archive = self.build()
        bundle = archive.with_suffix("")
        info = json.loads((bundle / "BUILD-INFO.json").read_text())
        self.assertEqual(info["bundled_codeofreality_font_count"], 7)
        self.assertTrue(info["font_redistribution_attested_by_release_builder"])
        self.assertEqual({path.name for path in (bundle / "fonts").iterdir()}, set(expected) | {release.FONT_RIGHTS_NOTICE})
        self.assertEqual((bundle / "fonts" / release.FONT_RIGHTS_NOTICE).read_text(), permission)
        for name, digest in expected.items():
            self.assertEqual(hashlib.sha256((bundle / "fonts" / name).read_bytes()).hexdigest(), digest)
        for command in self.commands:
            entries = [command[index + 1] for index, arg in enumerate(command) if arg == "--add-data"]
            self.assertEqual(len(entries), 3)
            staged_fonts, target = entries[1].rsplit(os.pathsep, 1)
            self.assertEqual(target, "fonts")
            self.assertEqual(
                {p.name for p in Path(staged_fonts).iterdir()},
                set(expected) | {release.FONT_RIGHTS_NOTICE},
            )
        self.smoke.assert_called_once()
        self.assertTrue(self.smoke.call_args.kwargs["fonts_included"])
        with zipfile.ZipFile(archive) as zipped:
            for name in expected:
                self.assertEqual(
                    zipped.read(f"{bundle.name}/fonts/{name}"),
                    sample,
                )
            self.assertEqual(
                zipped.read(f"{bundle.name}/fonts/{release.FONT_RIGHTS_NOTICE}").decode("utf-8"),
                permission,
            )

    def test_matching_tag_at_exact_commit_builds_a_release(self):
        tag = "v0.9.0"
        self.git("tag", tag)
        with patch.object(release, "__version__", "0.9.0"):
            archive = self.build(release_tag=tag)
        self.assertNotIn("candidate", archive.name)
        info = json.loads((archive.with_suffix("") / "BUILD-INFO.json").read_text())
        self.assertEqual(info["build_channel"], "release")
        self.assertEqual(info["release_tag"], tag)

    def test_nonfinal_tag_is_classified_as_prerelease(self):
        self.git("tag", "v0.9.0rc1")
        with patch.object(release, "__version__", "0.9.0rc1"):
            context = release._release_context("v0.9.0rc1")
        self.assertEqual(context["build_channel"], "prerelease")

    def test_tag_version_and_workflow_mismatches_stop_before_build(self):
        with self.assertRaisesRegex(ValueError, "application version"):
            self.build(release_tag="v999.0.0")
        with patch.dict(os.environ, {"GITHUB_REF": "refs/tags/v999.0.0"}), \
             self.assertRaisesRegex(ValueError, "workflow tag"):
            self.build(release_tag="v" + release.__version__)
        self.compiler.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_matching_version_tag_at_another_commit_is_rejected(self):
        tag = "v" + release.__version__
        self.git("tag", tag)
        (self.root / "README.md").write_text("New source")
        self.git("add", "README.md")
        self.git("commit", "-qm", "Later source")
        with self.assertRaisesRegex(ValueError, "source revision"):
            self.build(release_tag=tag)
        self.compiler.assert_not_called()

    def test_workflow_tag_cannot_relabel_a_development_checkout(self):
        with patch.dict(os.environ, {"GITHUB_REF": "refs/tags/v999.0.0"}), \
             self.assertRaisesRegex(ValueError, "application version"):
            self.build()
        self.compiler.assert_not_called()

    def test_dirty_source_is_rejected_before_output_creation(self):
        (self.root / "README.md").write_text("Uncommitted work")
        with self.assertRaisesRegex(RuntimeError, "clean checkout"):
            self.build()
        self.compiler.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_foreign_git_environment_cannot_supply_release_provenance(self):
        other = self.parent / "other-checkout"
        other.mkdir()
        subprocess.run(["git", "init", "-q", str(other)], check=True, capture_output=True)
        with patch.dict(os.environ, {"GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)}), \
             self.assertRaisesRegex(RuntimeError, "checkout root"):
            self.build()
        self.compiler.assert_not_called()

    def test_existing_outputs_and_old_work_are_preserved(self):
        old = self.root / "build" / ("release-" + self.target)
        old.mkdir(parents=True)
        (old / "checkpoint.txt").write_text("Preserve this candidate")
        archive = self.build()
        before = archive.read_bytes()
        with self.assertRaisesRegex(FileExistsError, "fresh output"):
            self.build()
        self.assertEqual(archive.read_bytes(), before)
        self.assertEqual((old / "checkpoint.txt").read_text(), "Preserve this candidate")
        self.assertEqual(self.compiler.call_count, 2)

    def test_zip_or_checksum_collision_is_refused_without_a_compile(self):
        stem = f"LaserLab-v{release.__version__}-candidate-{self.revision[:12]}-{self.target}"
        self.output.mkdir()
        for suffix in (".zip", ".zip.sha256"):
            with self.subTest(suffix=suffix):
                path = self.output / (stem + suffix)
                path.write_bytes(b"Existing artifact")
                with self.assertRaises(FileExistsError):
                    self.build()
                self.assertEqual(path.read_bytes(), b"Existing artifact")
                path.unlink()
        self.compiler.assert_not_called()

    def test_archive_helper_never_truncates_existing_files(self):
        bundle = self.parent / "bundle"
        bundle.mkdir()
        (bundle / "public.txt").write_text("Public")
        archive = self.parent / "old.zip"
        archive.write_bytes(b"Existing artifact")
        with self.assertRaises(FileExistsError):
            release._write_archive(bundle, archive)
        self.assertEqual(archive.read_bytes(), b"Existing artifact")

    def test_failed_fixture_validation_cannot_produce_an_archive(self):
        self.validate.return_value = ["PRIVATE malformed input"]
        with self.assertRaisesRegex(ValueError, "fixture validation") as error:
            self.build()
        self.assertNotIn("PRIVATE", str(error.exception))
        self.compiler.assert_not_called()
        self.assertEqual(list(self.output.glob("*.zip")), [])

    def test_resource_paths_cannot_escape_the_fixture_directory(self):
        with patch.object(release, "FIXTURE_CATALOG", [{"filename": "../private.mp4", "redistributable": True}]), \
             self.assertRaisesRegex(ValueError, "managed fixture"):
            self.build()
        self.compiler.assert_not_called()

    def test_wrong_host_target_is_not_mislabeled(self):
        other = next(target for target in release.VALID_TARGETS if target != self.target)
        with self.assertRaisesRegex(ValueError, "build host"):
            release.build_release(self.output, other)
        self.compiler.assert_not_called()

    def test_source_edit_during_packaging_is_detected(self):
        def compile_and_edit(command):
            self.fake_compile(command)
            (self.root / "README.md").write_text("Concurrent work")
        self.compiler.side_effect = compile_and_edit
        with self.assertRaisesRegex(RuntimeError, "clean checkout"):
            self.build()
        self.assertEqual(list(self.output.glob("*.zip")), [])
        self.assertEqual((self.root / "README.md").read_text(), "Concurrent work")

    def test_source_commit_during_packaging_is_detected(self):
        def compile_and_commit(command):
            self.fake_compile(command)
            if len(self.commands) == 1:
                (self.root / "README.md").write_text("Concurrent commit")
                self.git("add", "README.md")
                self.git("commit", "-qm", "Concurrent source")
        self.compiler.side_effect = compile_and_commit
        with self.assertRaisesRegex(RuntimeError, "Source changed"):
            self.build()
        self.assertEqual(list(self.output.glob("*.zip")), [])

    def test_main_emits_candidate_channel_for_actions(self):
        output = self.parent / "actions-output.txt"
        with patch.object(sys, "argv", ["build_release.py", "--output-dir", str(self.output), "--target", self.target]), \
             patch.dict(os.environ, {"GITHUB_OUTPUT": str(output)}):
            self.assertEqual(release.main(), 0)
        self.assertEqual(output.read_bytes(), b"prerelease=true\n")

    def test_main_emits_stable_channel_only_for_a_matching_final_tag(self):
        output = self.parent / "actions-output.txt"
        self.git("tag", "v0.9.0")
        with patch.object(release, "__version__", "0.9.0"), \
             patch.object(sys, "argv", ["build_release.py", "--output-dir", str(self.output),
                                       "--target", self.target, "--release-tag", "v0.9.0"]), \
             patch.dict(os.environ, {"GITHUB_OUTPUT": str(output)}):
            self.assertEqual(release.main(), 0)
        self.assertEqual(output.read_bytes(), b"prerelease=false\n")

    @unittest.skipUnless(sys.platform == "win32" and shutil.which("pwsh"), "Windows PowerShell wrapper check")
    def test_windows_wrapper_stops_on_native_bootstrap_failure(self):
        fake_python = self.parent / "failing-python.cmd"
        fake_python.write_bytes(b"@exit /b 23\r\n")
        wrapper = Path(__file__).resolve().parents[1] / "scripts/build_windows_exe.ps1"
        result = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(wrapper),
                                 "-Python", str(fake_python), "-OutputDir", str(self.output)],
                                capture_output=True, text=True, timeout=20)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Python package bootstrap failed", result.stderr)
        self.assertFalse(self.output.exists())


class PackagedCodeOfRealityDiagnosticsTests(unittest.TestCase):
    """Native candidate builds must actually expose the seven bundled OCR references."""

    def valid_record(self):
        from laserlab.branding import BRAND_FONT_VARIANTS

        names = list(BRAND_FONT_VARIANTS)
        return {
            "ocr": {
                "tesseract": {"status": "unavailable"},
                "codeofreality": {
                    "selection": "enabled",
                    "reference_check": "completed",
                    "selected_variants": names,
                    "total_variants": len(names),
                    "verified_variants": len(names),
                    "variant_statuses": {name: "verified" for name in names},
                    "scientific_accuracy_validated": False,
                    "tesseract_language_model": False,
                },
            },
        }

    def test_native_diagnostics_allow_optional_tesseract_to_be_missing(self):
        release._assert_packaged_codeofreality_diagnostics(self.valid_record())

    def test_native_diagnostics_fail_if_codeofreality_not_selected_or_not_ready(self):
        for key, bad in (
            ("selection", "disabled"),
            ("reference_check", "failed"),
            ("verified_variants", 6),
            ("total_variants", 6),
            ("scientific_accuracy_validated", True),
            ("tesseract_language_model", True),
            ("selected_variants", ["classic"]),
            ("variant_statuses", {"classic": "verified"}),
        ):
            with self.subTest(field=key):
                record = self.valid_record()
                record["ocr"]["codeofreality"][key] = bad
                with self.assertRaisesRegex(RuntimeError, "Packaged CodeOfReality OCR diagnostics"):
                    release._assert_packaged_codeofreality_diagnostics(record)

    def test_native_diagnostics_detect_one_corrupt_reference(self):
        record = self.valid_record()
        record["ocr"]["codeofreality"]["variant_statuses"]["classic"] = "unexpected_fingerprint"
        with self.assertRaisesRegex(RuntimeError, "seven selected and verified"):
            release._assert_packaged_codeofreality_diagnostics(record)

    def test_native_diagnostics_detect_missing_separate_tesseract_status(self):
        record = self.valid_record()
        record["ocr"].pop("tesseract")
        with self.assertRaisesRegex(RuntimeError, "independent Tesseract state"):
            release._assert_packaged_codeofreality_diagnostics(record)


class PackagedTemplateExecutionTests(unittest.TestCase):
    @staticmethod
    def references(variants):
        from laserlab.font_ocr import reference_font_identity

        return [reference_font_identity(variant) for variant in variants]

    def test_all_cli_qualifiers_reject_wrong_or_unexpected_reference_metadata(self):
        variants = release.CLI_SMOKE_VARIANTS
        refs = self.references(variants)
        entrypoints = {
            "font-ocr": lambda record: release._assert_packaged_template_attempts(
                record, blank=True, variants=variants,
            ),
            "font-calibrate": release._assert_packaged_font_calibration,
            "symbol-compare": release._assert_packaged_symbol_controls,
        }
        bad_records = (
            {},
            {"selected_references": refs[::-1]},
            {"selected_references": refs + self.references(("symbols-outline",))},
            {"selected_references": [{**refs[0], "expected_font_sha256": "0" * 64}, refs[1]]},
            {"selected_references": [{**refs[0], "engine_version": "old"}, refs[1]]},
            {"selected_references": [{**refs[0], "path": "unexpected"}, refs[1]]},
        )
        for command, qualify in entrypoints.items():
            for case, record in enumerate(bad_records):
                with self.subTest(command=command, case=case):
                    with self.assertRaisesRegex(RuntimeError, f"{command}.*selected reference identities"):
                        qualify(record)

    def test_desktop_qualification_rejects_unsealed_or_misidentified_saved_selection(self):
        variants = ("oracle", "symbols-outline")
        record = {
            "selected_variants": list(variants), "selected_references": self.references(variants),
            "sealed": True, "blank_abstained": True,
        }
        release._assert_packaged_desktop_font_subset(record)
        with self.assertRaisesRegex(RuntimeError, "sealed font-subset"):
            release._assert_packaged_desktop_font_subset({**record, "sealed": False})
        with self.assertRaisesRegex(RuntimeError, "GUI.*reference identities"):
            release._assert_packaged_desktop_font_subset({**record, "selected_references": record["selected_references"][::-1]})

    def test_native_symbol_comparison_keeps_unavailable_controls_separate_from_ties(self):
        rows = []
        for variant in ("oracle", "classic"):
            attempt = {"engine_id": "codeofreality-template:" + variant, "available": True, "failure_reason": None}
            rows.append({"variant": variant, "laser": attempt, "reported_symbol": attempt})
        controls = [
            {"comparison": {"status": "unavailable"}, "difference_in_normalized_pixel_distance": None},
            {"comparison": {"status": "measured"}, "difference_in_normalized_pixel_distance": 0},
        ]
        record = {
            "font_attempts": rows, "control_comparisons": controls, "tesseract": None,
            "selected_references": self.references(release.CLI_SMOKE_VARIANTS),
            "control_summary": {
                "measured_control_count": 1, "unavailable_control_count": 1, "laser_equal_to_control_count": 1,
            },
            "independent_replicates": 0, "matched_negative_controls": 0, "statistical_significance_estimated": False,
        }
        release._assert_packaged_symbol_controls(record)
        bad_controls = [{**controls[0], "difference_in_normalized_pixel_distance": 0}, controls[1]]
        with self.assertRaisesRegex(RuntimeError, "confused unavailable"):
            release._assert_packaged_symbol_controls({**record, "control_comparisons": bad_controls})
        with self.assertRaisesRegex(RuntimeError, "confused unavailable"):
            release._assert_packaged_symbol_controls({**record, "independent_replicates": 1})
        with self.assertRaisesRegex(RuntimeError, "template subset"):
            release._assert_packaged_symbol_controls({**record, "tesseract": {}})
        with self.assertRaisesRegex(RuntimeError, "template subset"):
            release._assert_packaged_symbol_controls({**record, "font_attempts": rows[::-1]})

    def test_native_calibration_requires_software_positive_and_limits_claims(self):
        record = {
            "purpose": "synthetic-font-self-consistency-only", "independent_laser_capture_count": 0,
            "empirical_accuracy_validated": False, "evaluated_variants": 2,
            "selected_references": self.references(release.CLI_SMOKE_VARIANTS),
            "variants": [
                {"variant": key, "status": "evaluated", "correct_matches": 23, "failed_attempts": 0,
                 "negative_control_count": 3, "negative_control_failed_attempts": 0}
                for key in ("oracle", "classic")
            ],
        }
        release._assert_packaged_font_calibration(record)
        with self.assertRaisesRegex(RuntimeError, "synthetic subset"):
            release._assert_packaged_font_calibration({**record, "empirical_accuracy_validated": True})
        with self.assertRaisesRegex(RuntimeError, "synthetic subset"):
            release._assert_packaged_font_calibration({**record, "variants": record["variants"][::-1]})
        for field, wrong in (("correct_matches", 0), ("negative_control_count", 2),
                             ("negative_control_failed_attempts", 1)):
            with self.subTest(field=field):
                rows = [{**record["variants"][0], field: wrong}, record["variants"][1]]
                with self.assertRaisesRegex(RuntimeError, "positive witness or complete synthetic controls"):
                    release._assert_packaged_font_calibration({**record, "variants": rows})

    def test_native_identity_gate_rejects_mismatched_or_missing_executable_metadata(self):
        identity = {"version": release.__version__, "source_revision": "a" * 40,
                    "target": "linux-x86_64", "build_channel": "candidate"}
        for product in ("GUI", "CLI"):
            with self.subTest(product=product):
                release._assert_packaged_build_identity(identity, identity, product=product)
                for wrong in (None, {**identity, "source_revision": "b" * 40},
                              {**identity, "build_channel": "release"}):
                    with self.assertRaisesRegex(RuntimeError, f"Packaged {product} diagnostics"):
                        release._assert_packaged_build_identity(wrong, identity, product=product)

    def valid_record(self):
        from laserlab.branding import BRAND_FONT_VARIANTS

        return {"selected_references": self.references(BRAND_FONT_VARIANTS), "attempts": [
            {"engine_id": f"codeofreality-template:{variant}", "available": True,
             "failure_reason": None, "text": None, "confidence": None,
             "settings": {"language": None, "script": None},
             "word_boxes": [], "character_boxes": []}
            for variant in BRAND_FONT_VARIANTS
        ]}

    def test_blank_abstentions_and_shape_matches_are_valid(self):
        record = self.valid_record()
        release._assert_packaged_template_attempts(record, blank=True)
        record["attempts"][0]["text"] = "a"
        release._assert_packaged_template_attempts(record, blank=False)
        with self.assertRaisesRegex(RuntimeError, "blank control"):
            release._assert_packaged_template_attempts(record, blank=True)

    def test_missing_duplicate_and_unexpected_engines_are_rejected(self):
        for mode in ("missing", "duplicate", "tesseract"):
            with self.subTest(mode=mode):
                record = self.valid_record()
                if mode == "missing":
                    record["attempts"].pop()
                elif mode == "duplicate":
                    record["attempts"][-1] = record["attempts"][0].copy()
                else:
                    record["attempts"][0]["engine_id"] = "tesseract"
                with self.assertRaisesRegex(RuntimeError, "exactly the requested templates in order"):
                    release._assert_packaged_template_attempts(record, blank=False)

    def test_subset_requires_requested_order_and_no_extra_fonts(self):
        record = self.valid_record()
        attempts = {item["engine_id"].split(":", 1)[1]: item for item in record["attempts"]}
        subset = ("oracle", "classic")
        selected = [attempts[variant] for variant in subset]
        record = {"selected_references": self.references(subset), "attempts": selected}
        release._assert_packaged_template_attempts(record, blank=True, variants=subset)
        for wrong in (selected[::-1], selected + [attempts["symbols-outline"]], selected[:1]):
            with self.subTest(wrong=wrong):
                with self.assertRaisesRegex(RuntimeError, "in order"):
                    release._assert_packaged_template_attempts({**record, "attempts": wrong}, blank=True, variants=subset)

    def test_execution_errors_and_misleading_metadata_are_rejected(self):
        for field, value in (
            ("available", False), ("failure_reason", "failed"),
            ("confidence", 0.9), ("settings", {"language": "eng", "script": None}),
            ("settings", {"language": None}), ("settings", None),
        ):
            with self.subTest(field=field, value=value):
                record = self.valid_record()
                record["attempts"][0][field] = value
                with self.assertRaisesRegex(RuntimeError, "failed or reported misleading"):
                    release._assert_packaged_template_attempts(record, blank=False)

    def test_blank_control_rejects_spurious_boxes(self):
        record = self.valid_record()
        record["attempts"][0]["character_boxes"] = [{"character": "a"}]
        with self.assertRaisesRegex(RuntimeError, "blank control"):
            release._assert_packaged_template_attempts(record, blank=True)


class ReleaseVersionConsistencyTests(unittest.TestCase):
    def test_native_and_project_versions_match(self):
        root = Path(__file__).resolve().parents[1]
        project = (root / "pyproject.toml").read_text(encoding="utf-8").split("[project]", 1)[1].split("\n[", 1)[0]
        version = re.search(r'(?m)^version\s*=\s*"([^"\n]+)"\s*$', project)
        self.assertIsNotNone(version)
        self.assertEqual(version[1], release.__version__)



class VendoredCodeOfRealityReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.build_root = self.root / "work"
        self.build_root.mkdir()
        self.archive_path = self.root / release.VENDORED_FONT_ARCHIVE
        self.archive_path.parent.mkdir(parents=True)
        self.notice = self.root / release.VENDORED_FONT_ATTESTATION
        self.notice.parent.mkdir(parents=True)
        self.notice.write_text(
            "The maintainer reports direct permission from the creator on Discord for these seven fonts.",
            encoding="utf-8",
        )
        from laserlab.branding import BRAND_FONT_VARIANTS
        # Incompressible deterministic fixtures keep the tar.xz above the
        # release builder's minimum archive-size threshold.
        self.data = {filename: hashlib.shake_256(filename.encode()).digest(2048)
                     for _, filename, _ in BRAND_FONT_VARIANTS.values()}
        self.hashes = {name: hashlib.sha256(payload).hexdigest()
                       for name, payload in self.data.items()}

    def write_archive(self, *, entries=None):
        with tarfile.open(self.archive_path, "w:xz") as bundle:
            for name, payload in (entries if entries is not None else self.data.items()):
                info = tarfile.TarInfo(name)
                info.size = len(payload)
                bundle.addfile(info, io.BytesIO(payload))

    def stage(self):
        with patch.object(release, "ROOT", self.root), \
             patch.object(release, "VENDORED_FONT_ARCHIVE_SHA256", release._sha256(self.archive_path)), \
             patch.object(release, "_expected_font_hashes", return_value=self.hashes), \
             patch.dict(os.environ, {
                 "LASERLAB_RELEASE_FONTS_DIR": "",
                 "LASERLAB_FONT_REDISTRIBUTION_CONFIRMED": "",
             }):
            return release._stage_authorized_fonts(self.build_root)

    def test_vendored_archive_verifies_all_original_filenames_and_packages_permission(self):
        self.write_archive()
        destination = self.stage()
        self.assertEqual({f.name for f in destination.iterdir()}, set(self.data) | {release.FONT_RIGHTS_NOTICE})
        for name, payload in self.data.items():
            self.assertEqual((destination / name).read_bytes(), payload)
        self.assertIn("Discord", (destination / release.FONT_RIGHTS_NOTICE).read_text())

    def test_archive_rejects_unexpected_file_before_any_extraction(self):
        self.write_archive(entries=list(self.data.items()) + [("../escape.ttf", b"unexpected")])
        with self.assertRaisesRegex(ValueError, "exactly the seven reviewed"):
            self.stage()
        self.assertFalse((self.build_root / "resources" / "fonts").exists())

    def test_archive_rejects_bad_font_hash(self):
        self.write_archive(entries=[
            (name, b"not the reviewed font " * 128 if name == "CodeOfReality-Oracle.ttf" else payload)
            for name, payload in self.data.items()
        ])
        with self.assertRaisesRegex(ValueError, "font fingerprint mismatch"):
            self.stage()

    def test_vendored_archive_fingerprint_is_pinned_to_the_exact_source_bytes(self):
        self.write_archive()
        with patch.object(release, "ROOT", self.root), \
             patch.object(release, "_expected_font_hashes", return_value=self.hashes), \
             patch.dict(os.environ, {"LASERLAB_RELEASE_FONTS_DIR": ""}):
            with self.assertRaisesRegex(ValueError, "archive fingerprint mismatch"):
                release._stage_authorized_fonts(self.build_root)

    def test_archive_requires_a_true_record_of_maintainer_reported_permission(self):
        self.write_archive()
        self.notice.write_text("Some unrelated placeholder", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "attestation is incomplete"):
            self.stage()


class OptionalCodeOfRealityReleaseTests(unittest.TestCase):
    def test_checkout_without_vendored_archive_remains_a_valid_unbundled_development_build(self):
        with patch.dict(os.environ, {"LASERLAB_RELEASE_FONTS_DIR": "", "LASERLAB_FONT_REDISTRIBUTION_CONFIRMED": ""}):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                with patch.object(release, "ROOT", root):
                    self.assertIsNone(release._stage_authorized_fonts(root))

    def test_authorized_font_build_requires_a_real_rights_notice_file(self):
        from laserlab.branding import BRAND_FONT_VARIANTS

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "approved"
            source.mkdir()
            fixture = b"synthetic-font" * 200
            expected = {}
            for _, filename, _ in BRAND_FONT_VARIANTS.values():
                (source / filename).write_bytes(fixture)
                expected[filename] = hashlib.sha256(fixture).hexdigest()
            with patch.dict(os.environ, {
                "LASERLAB_RELEASE_FONTS_DIR": str(source),
                "LASERLAB_FONT_REDISTRIBUTION_CONFIRMED": "yes",
            }), patch.object(release, "_expected_font_hashes", return_value=expected):
                with self.assertRaisesRegex(ValueError, "CODEOFREALITY-PERMISSION.txt"):
                    release._stage_authorized_fonts(root)
                notice = source / release.FONT_RIGHTS_NOTICE
                notice.write_text("placeholder", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "notice"):
                    release._stage_authorized_fonts(root)
                self.assertFalse((root / "resources" / "fonts").exists())
                notice.write_text(
                    "This is a synthetic test permission notice; no real font distribution is authorized.",
                    encoding="utf-8",
                )
                destination = release._stage_authorized_fonts(root)
            self.assertTrue((destination / release.FONT_RIGHTS_NOTICE).is_file())

    def test_release_font_staging_requires_explicit_authorization_and_all_seven_files(self):
        from laserlab.branding import BRAND_FONT_VARIANTS

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "author-fonts"
            source.mkdir()
            for _, filename, _ in BRAND_FONT_VARIANTS.values():
                (source / filename).write_bytes(b"x" * 2048)
            (source / release.FONT_RIGHTS_NOTICE).write_text(
                "Verified author permission for distribution of all CodeOfReality styles in LaserLab.",
                encoding="utf-8",
            )
            build_root = root / "build"
            build_root.mkdir()
            with patch.dict(os.environ, {
                "LASERLAB_RELEASE_FONTS_DIR": str(source),
                "LASERLAB_FONT_REDISTRIBUTION_CONFIRMED": "",
            }):
                with self.assertRaisesRegex(ValueError, "permission to redistribute"):
                    release._stage_authorized_fonts(build_root)
            with patch.dict(os.environ, {
                "LASERLAB_RELEASE_FONTS_DIR": str(source),
                "LASERLAB_FONT_REDISTRIBUTION_CONFIRMED": "yes",
            }), patch.object(
                release, "_expected_font_hashes",
                return_value={spec[1]: hashlib.sha256(b"x" * 2048).hexdigest()
                              for spec in BRAND_FONT_VARIANTS.values()},
            ):
                (source / "CodeOfReality-Oracle.ttf").unlink()
                with self.assertRaisesRegex(ValueError, "CodeOfReality-Oracle"):
                    release._stage_authorized_fonts(build_root)
                (source / "CodeOfReality-Oracle.ttf").write_bytes(b"x" * 2048)
                destination = release._stage_authorized_fonts(build_root)
            self.assertIsNotNone(destination)
            self.assertEqual({p.name for p in destination.iterdir()}, {
                item[1] for item in BRAND_FONT_VARIANTS.values()
            } | {release.FONT_RIGHTS_NOTICE})
            command = release._pyinstaller_command(
                "laserlab_launcher.py", "LaserLab", root / "dist", root / "work",
                root / "spec", True, media_dir=root / "public-media", fonts_dir=destination,
            )
            self.assertEqual(command[command.index("--copy-metadata") + 1], "PyQt5")
            data_args = [command[index + 1] for index, value in enumerate(command) if value == "--add-data"]
            self.assertEqual(len(data_args), 2)
            self.assertTrue(data_args[0].endswith(os.pathsep + "sample_media"))
            self.assertEqual(data_args[1], f"{destination}{os.pathsep}fonts")


if __name__ == "__main__":
    unittest.main()
