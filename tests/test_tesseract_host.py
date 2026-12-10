from __future__ import annotations

import os
import shutil
import subprocess
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from laserlab.ocr_adapters import OCRRequest, TesseractAdapter
from laserlab.tesseract_host import host_environment


class FrozenHostTesseractTests(unittest.TestCase):
    def test_restores_original_library_path_for_child_only(self):
        env = {"LD_LIBRARY_PATH": "/bundle:/user/lib", "LD_LIBRARY_PATH_ORIG": "/user/lib", "PATH": "/usr/bin"}
        with patch.dict(os.environ, env, clear=True), patch("sys.platform", "linux"), patch("sys.frozen", True, create=True):
            self.assertEqual(host_environment(), dict(env, LD_LIBRARY_PATH="/user/lib"))
            self.assertEqual(dict(os.environ), env)

    def test_removes_bundle_only_without_original_and_leaves_other_paths_alone(self):
        env = {"LD_LIBRARY_PATH": "/bundle", "PATH": "/usr/bin", "TESSDATA_PREFIX": "/data"}
        with patch.dict(os.environ, env, clear=True), patch("sys.platform", "linux"):
            with patch("sys.frozen", False, create=True):
                self.assertEqual(host_environment(), env)
            with patch("sys.frozen", True, create=True):
                self.assertEqual(host_environment(), {"PATH": "/usr/bin", "TESSDATA_PREFIX": "/data"})
            self.assertEqual(dict(os.environ), env)

    def test_all_packaged_adapter_calls_use_the_shared_host_environment(self):
        responses = [
            b"tesseract 5.5.0\n",
            b"TEST\n",
            b"text\tconf\tleft\ttop\twidth\theight\nTEST\t96.0\t1\t2\t15\t10\n",
            b"T 1 2 5 10 0\n",
        ]
        outputs = [subprocess.CompletedProcess([], 0, response, b"") for response in responses]
        with patch.dict(os.environ, {"LD_LIBRARY_PATH": "/bundle", "LD_LIBRARY_PATH_ORIG": "/real"}, clear=True), \
             patch("sys.platform", "linux"), patch("sys.frozen", True, create=True), \
             patch("laserlab.tesseract_host.subprocess.run", side_effect=outputs) as run:
            # Exercise a Linux child command even when the test host is Windows.
            attempt = TesseractAdapter(executable_path="/usr/bin/tesseract").run(
                OCRRequest(Image.new("L", (80, 24), 255))
            )
            self.assertEqual(os.environ["LD_LIBRARY_PATH"], "/bundle")
        self.assertEqual(attempt["engine_version"], "5.5.0")
        self.assertEqual(attempt["text"], "TEST")
        self.assertEqual(attempt["word_boxes"][0]["text"], "TEST")
        self.assertEqual(attempt["character_boxes"][0]["character"], "T")
        self.assertEqual(run.call_count, 4)
        for call in run.call_args_list:
            self.assertEqual(call.args[0][0], "/usr/bin/tesseract")
            self.assertEqual(call.kwargs["env"]["LD_LIBRARY_PATH"], "/real")

    @unittest.skipUnless(shutil.which("tesseract"), "Tesseract executable not installed")
    def test_recognizes_known_text_with_the_real_host_engine(self):
        image = Image.new("L", (640, 200), 255)
        ImageDraw.Draw(image).text((35, 35), "TEST 472", font_size=75, fill=0)
        with patch("sys.platform", "linux"), patch("sys.frozen", True, create=True), \
             patch.dict(os.environ, {"LD_LIBRARY_PATH": "/nonexistent/frozen-bundle"}):
            os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
            attempt = TesseractAdapter().run(OCRRequest(image))
        self.assertTrue(attempt["available"], attempt)
        self.assertEqual(attempt["text"], "TEST 472")
        self.assertTrue(attempt["word_boxes"])
        self.assertTrue(attempt["character_boxes"])
