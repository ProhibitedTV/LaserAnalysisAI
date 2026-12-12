from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from laserlab.preferences import load_preferences, remember_experiment, set_auto_update_checks
from laserlab.release_updates import MAX_RELEASE_BYTES, RELEASES_PAGE, parse_latest_release

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def payload(**changes):
    data = {"tag_name": "v0.10.0", "draft": False, "prerelease": False}
    data.update(changes)
    return json.dumps(data).encode()


class ReleaseMetadataTests(unittest.TestCase):
    def test_numeric_versions_and_only_canonical_link(self):
        found = parse_latest_release(payload(html_url="https://other.invalid", body="<img src='x'>"), "0.9.9")
        self.assertTrue(found.newer)
        self.assertEqual(found.notes_url, f"{RELEASES_PAGE}/tag/v0.10.0")
        self.assertFalse(parse_latest_release(payload(), "0.10.0").newer)
        self.assertFalse(parse_latest_release(payload(), "0.11.0").newer)
        self.assertFalse(parse_latest_release(payload(), "0.10.0+local").newer)
        self.assertTrue(parse_latest_release(payload(), "0.10.0rc1").newer)

    def test_malformed_versions_and_unpublished_metadata_fail_closed(self):
        for raw in [
            payload(draft=True), payload(prerelease=True), payload(draft=None),
            payload(tag_name="v0.10.0/../../elsewhere"), payload(tag_name="v0.10.0-rc1"),
            payload(tag_name="v0.010.0"), b"[]", b"not json", b"x" * (MAX_RELEASE_BYTES + 1),
        ]:
            with self.subTest(raw=raw[:80]), self.assertRaises(ValueError):
                parse_latest_release(raw, "0.9.9")

    def test_opt_in_is_explicit_and_survives_other_writes(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "preferences.json"
            self.assertFalse(load_preferences(path)["auto_update_checks"])
            path.write_text('{"schema_version": 1, "auto_update_checks": "true"}')
            self.assertFalse(load_preferences(path)["auto_update_checks"])
            with self.assertRaises(ValueError):
                set_auto_update_checks(1, path)
            set_auto_update_checks(True, path)
            remember_experiment(root, path)
            self.assertTrue(load_preferences(path)["auto_update_checks"])
            set_auto_update_checks(False, path)
            self.assertFalse(load_preferences(path)["auto_update_checks"])


try:
    from PyQt5.QtCore import QEventLoop, QTimer
    from PyQt5.QtWidgets import QApplication
    from gui.release_check import ReleaseCheck
    from gui.lab_dashboard import LabDashboardWindow
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt5 required")
class DesktopReleaseCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_dashboard_offline_by_default_and_checks_only_after_opt_in_or_click(self):
        with patch.object(ReleaseCheck, "start") as start:
            window = LabDashboardWindow(preferences={})
            try:
                self.assertIsNone(window.release_check._worker)
                self.assertFalse(window.auto_updates_action.isChecked())
                self.assertFalse(window._startup_update_timer.isActive())
                window._check_for_updates_at_startup()
                start.assert_not_called()
                window.check_updates_action.trigger()
                start.assert_called_once_with(manual=True)
                start.reset_mock()
                window.auto_updates_action.setChecked(True)
                window._check_for_updates_at_startup()
                start.assert_called_once_with(manual=False)
                result = parse_latest_release(payload(), "0.9.9")
                with patch.object(window, "_show_update_info") as dialog:
                    window._release_check_completed(result, manual=False)
                    dialog.assert_not_called()
                    self.assertTrue(window.update_available_action.isVisible())
                    window.update_available_action.trigger()
                    dialog.assert_called_once_with(unittest.mock.ANY, result.notes_url)
            finally:
                window.close()

    def test_window_close_cancels_pending_startup(self):
        with patch.object(ReleaseCheck, "cancel") as cancel:
            window = LabDashboardWindow(preferences={"auto_update_checks": True})
            self.assertTrue(window._startup_update_timer.isActive())
            window.close()
            self.assertFalse(window._startup_update_timer.isActive())
            cancel.assert_called_once()

    def test_http_request_is_metadata_only_and_does_not_follow_redirects(self):
        calls = []
        outcome = {"status": 200, "body": payload()}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                calls.append((self.path, dict(self.headers)))
                self.send_response(outcome["status"])
                self.send_header("Content-Length", str(len(outcome["body"])))
                self.send_header("Location", "/not-allowed")
                self.send_header("Set-Cookie", "server=value")
                self.end_headers()
                try:
                    self.wfile.write(outcome["body"])
                except OSError:
                    pass

            def log_message(self, *_args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/latest"
                check = ReleaseCheck(self.app)
                with patch("laserlab.release_updates.LATEST_RELEASE_API", url):
                    result = self._result(check)
                    self.assertTrue(result[0].newer)
                    self.assertTrue(result[1])
                    outcome.update(status=302, body=b"")
                    self.assertEqual(self._result(check), (None, True))
                    outcome.update(status=200, body=b"x" * (MAX_RELEASE_BYTES + 1))
                    self.assertEqual(self._result(check), (None, True))
                self.assertEqual([path for path, _ in calls], ["/latest"] * 3)
                for _, headers in calls:
                    self.assertEqual(headers["User-Agent"], "LaserLab-Release-Check")
                    self.assertNotIn("Cookie", headers)
                    self.assertNotIn("Authorization", headers)
                    self.assertNotIn("Referer", headers)
            finally:
                server.shutdown()
                thread.join()

    def _result(self, check):
        loop = QEventLoop()
        result = []

        def finished(release, manual):
            result.append((release, manual))
            loop.quit()

        check.completed.connect(finished)
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(loop.quit)
        try:
            timeout.start(6500)
            check.start(manual=True)
            loop.exec_()
            self.assertEqual(len(result), 1)
            return result[0]
        finally:
            check.completed.disconnect(finished)
            check.cancel()
