"""The build-only CLI prints the executable's identity without opening diagnostics."""
import contextlib
import io
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from laserlab import __version__
from laserlab.cli import main
from laserlab.diagnostics import BUILD_IDENTITY_RESOURCE


class BuildInfoCLITests(unittest.TestCase):
    def test_build_info_skips_logging_runtime_probes_and_external_manifest(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            embedded = root / BUILD_IDENTITY_RESOURCE
            embedded.parent.mkdir(parents=True, exist_ok=True)
            embedded.write_text(json.dumps({
                "version": __version__, "build_channel": "release", "target": "linux-x86_64",
                "source_revision": "a" * 40, "launcher_path": "FIXTURE_PRIVATE_PATH",
            }))
            output = io.StringIO()
            with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "_MEIPASS", folder, create=True
            ), patch("laserlab.cli.configure_logging") as logging, patch(
                "laserlab.cli.collect_diagnostics"
            ) as diagnostics, contextlib.redirect_stdout(output):
                self.assertEqual(main(["build-info"]), 0)
            diagnostics.assert_not_called()
            logging.assert_not_called()
            self.assertEqual(output.getvalue(), (
                f"LaserLab {__version__}\nBuild: release / linux-x86_64\nSource revision: {'a' * 40}\n"
            ))

    def test_source_launcher_ignores_a_nearby_build_manifest(self):
        launcher = Path(__file__).resolve().parents[1] / "laserlab_cli_launcher.py"
        with TemporaryDirectory() as folder:
            (Path(folder) / "BUILD-INFO.json").write_text(json.dumps({
                "version": __version__, "build_channel": "release", "target": "linux-x86_64",
                "source_revision": "f" * 40, "launcher_path": "FIXTURE_PRIVATE_PATH",
            }))
            result = subprocess.run(
                [sys.executable, str(launcher), "build-info"], cwd=folder, check=True,
                text=True, encoding="utf-8", capture_output=True, timeout=20,
            )
        self.assertEqual(result.stdout, f"LaserLab {__version__}\nSource revision: not recorded\n")
        self.assertEqual(result.stderr, "")
