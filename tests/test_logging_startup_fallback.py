"""Unwritable diagnostic storage must not block first use."""
import io
import logging
from contextlib import redirect_stderr
from pathlib import Path
import tempfile
import unittest

from laserlab import diagnostics


class LoggingStartupFallbackTests(unittest.TestCase):
    def test_log_path_collision_falls_back_without_exposing_the_path(self):
        logger = logging.getLogger("laserlab")
        for handler in list(logger.handlers):
            if getattr(handler, "_laserlab_managed", False):
                logger.removeHandler(handler)
                handler.close()
        with tempfile.TemporaryDirectory() as temp:
            try:
                collision = Path(temp) / "not-a-directory"
                collision.touch()
                console = io.StringIO()
                with redirect_stderr(console):
                    self.assertIs(diagnostics.configure_logging(collision / "log", install_hook=False), logger)
                    diagnostics.configure_logging(collision / "log", install_hook=False)
                    logger.info("read /home/example/private/report.pdf")
                self.assertEqual(sum(getattr(h, "_laserlab_managed", False) for h in logger.handlers), 1)
                self.assertEqual(console.getvalue().count("without a saved log"), 1)
                self.assertNotIn(str(collision), console.getvalue())
                self.assertNotIn("/home/example", console.getvalue())
                recovered = Path(temp) / "writable" / "laserlab.log"
                diagnostics.configure_logging(recovered, install_hook=False)
                logger.info("Logging restored")
                self.assertIn("Logging restored", recovered.read_text(encoding="utf-8"))
                self.assertFalse(any(getattr(h, "_laserlab_fallback", False) for h in logger.handlers))
            finally:
                self._clear_managed(logger)

    @staticmethod
    def _clear_managed(logger):
        for handler in list(logger.handlers):
            if getattr(handler, "_laserlab_managed", False):
                logger.removeHandler(handler)
                handler.close()
