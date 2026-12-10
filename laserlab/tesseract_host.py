"""Invoke system Tesseract without a frozen Linux app's bundled libraries."""

from __future__ import annotations

import csv
import io
import os
import re
import shlex
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any


def uses_isolated_host_tesseract() -> bool:
    return sys.platform.startswith("linux") and bool(getattr(sys, "frozen", False))


def host_environment() -> dict[str, str]:
    """Return a child environment without changing process-wide library lookup."""
    env = os.environ.copy()
    if uses_isolated_host_tesseract():
        original = env.get("LD_LIBRARY_PATH_ORIG")
        if original is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original
    return env


class HostTesseract:
    """Support the subset of pytesseract calls used by the review adapter."""

    Output = SimpleNamespace(DICT="dict")

    def __init__(self, executable: str) -> None:
        self.executable = executable

    def _run(self, args: list[str], *, data: bytes | None = None, timeout: float | None = None) -> str:
        result = subprocess.run(
            [self.executable, *args], input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, timeout=timeout, env=host_environment(),
        )
        if result.returncode:
            detail = result.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"Tesseract exited with status {result.returncode}: {detail[:500]}")
        return result.stdout.decode("utf-8", errors="replace")

    def get_tesseract_version(self) -> str:
        output = self._run(["--version"], timeout=10.0)
        match = re.search(r"(?m)^tesseract\s+(\S+)", output)
        if not match:
            raise RuntimeError("Unrecognized Tesseract version")
        return match.group(1)

    def _image(self, image: Any, mode: str, *, config: str, lang: str | None = None,
               timeout: float = 0) -> str:
        from PIL import Image

        with io.BytesIO() as buffer:
            if isinstance(image, (str, Path)):
                with Image.open(image) as opened:
                    opened.save(buffer, format="PNG")
            else:
                if not isinstance(image, Image.Image):
                    image = Image.fromarray(image)
                image.save(buffer, format="PNG")
            encoded = buffer.getvalue()
        args = ["stdin", "stdout", *shlex.split(config)]
        if lang:
            args.extend(["-l", lang])
        if mode:
            args.append(mode)
        return self._run(args, data=encoded, timeout=timeout or None)

    def image_to_string(self, image: Any, **kwargs: Any) -> str:
        return self._image(image, "", **kwargs)

    def image_to_data(self, image: Any, *, output_type: str, **kwargs: Any) -> dict[str, list[str]]:
        if output_type != self.Output.DICT:
            raise ValueError("Tesseract TSV must be requested as columns")
        columns: dict[str, list[str]] = defaultdict(list)
        for row in csv.DictReader(io.StringIO(self._image(image, "tsv", **kwargs)), delimiter="\t", quoting=csv.QUOTE_NONE):
            for key, value in row.items():
                if key is not None:
                    columns[key].append(value or "")
        return dict(columns)

    def image_to_boxes(self, image: Any, **kwargs: Any) -> str:
        return self._image(image, "makebox", **kwargs)
