"""Strict parsing for LaserLab's public stable release metadata."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from time import monotonic
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

LATEST_RELEASE_API = "https://api.github.com/repos/ProhibitedTV/LaserAnalysisAI/releases/latest"
RELEASES_PAGE = "https://github.com/ProhibitedTV/LaserAnalysisAI/releases"
MAX_RELEASE_BYTES = 512 * 1024
_VERSION = r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})"
_LOCAL_VERSION = re.compile(
    _VERSION + r"(?:(?:a|b|rc)[0-9]+|\.dev[0-9]+)?(?:\+[a-zA-Z0-9]+(?:[.-][a-zA-Z0-9]+)*)?"
)


@dataclass(frozen=True)
class StableRelease:
    tag: str
    newer: bool

    @property
    def notes_url(self) -> str:
        # The validated tag is the only piece derived from the response.
        return f"{RELEASES_PAGE}/tag/{self.tag}"


def parse_latest_release(raw: bytes, installed: str) -> StableRelease:
    """Compare stable versions numerically; never consume URLs or HTML from GitHub."""
    if len(raw) > MAX_RELEASE_BYTES:
        raise ValueError("Release metadata exceeded the size limit.")
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("draft") is not False or data.get("prerelease") is not False:
        raise ValueError("Expected a published stable release.")
    tag = data.get("tag_name")
    latest = re.fullmatch("v" + _VERSION, tag) if isinstance(tag, str) else None
    local = _LOCAL_VERSION.fullmatch(installed)
    if latest is None or local is None:
        raise ValueError("Unrecognized LaserLab version.")
    latest_number = tuple(int(part) for part in latest.groups())
    installed_number = tuple(int(part) for part in local.groups())
    suffix = installed[local.end(3):].split("+", 1)[0]
    newer = latest_number > installed_number or (latest_number == installed_number and bool(suffix))
    return StableRelease(tag, newer)


def fetch_latest_release(installed: str) -> StableRelease:
    """Fetch only public metadata, using Python's certificate-verified HTTPS."""

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    request = Request(
        LATEST_RELEASE_API,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "LaserLab-Release-Check"},
    )
    # No cookie jar, authorization handler, or application/project input.
    opener = build_opener(NoRedirect)
    deadline = monotonic() + 5.0
    data = bytearray()
    try:
        with opener.open(request, timeout=4.0) as reply:
            if reply.status != 200:
                raise ValueError("Unexpected release endpoint response.")
            while True:
                if monotonic() >= deadline:
                    raise TimeoutError("Release check timed out.")
                chunk = reply.read1(min(32 * 1024, MAX_RELEASE_BYTES + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > MAX_RELEASE_BYTES:
                    raise ValueError("Release metadata exceeded the size limit.")
    except HTTPError as error:
        error.close()
        raise OSError("Release endpoint did not return a stable release.") from error
    return parse_latest_release(bytes(data), installed)
