"""Tiny offline terminal exercise for the blind-review ceremony (synthetic only)."""

from __future__ import annotations

import argparse
from getpass import GetPassWarning, getpass
import json
import sys
import warnings
from typing import Callable, TextIO

from .blind_glyph_review import BlindGlyphReview, Response

_CROPS = (
    (".......", "...#...", "..#.#..", "...#...", "......."),
    (".....", ".##..", "...#.", "..#..", "..#..", ".#...", "....."),
    (".....", ".....", ".....", ".....", "....."),
)


def _response(raw: str) -> Response:
    raw = raw.strip()
    if raw in ("nothing", "unsure"):
        return Response(raw)
    if not raw.startswith("sketch ") or len(raw) > 32768:
        raise ValueError("Invalid response.")
    drawing = json.loads(raw[7:])
    if not isinstance(drawing, list) or any(not isinstance(stroke, list) for stroke in drawing):
        raise ValueError("Invalid sketch.")
    if any(not isinstance(point, list) for stroke in drawing for point in stroke):
        raise ValueError("Invalid sketch point.")
    return Response("sketch", tuple(tuple(tuple(point) for point in stroke) for stroke in drawing))


def run_demo(reviewer_count: int, *, read_private: Callable[[str], str], output: TextIO) -> dict:
    """Display synthetic pixels, collect hidden responses, then report aggregate counts."""
    review = BlindGlyphReview(len(_CROPS), reviewer_count)
    images = dict(zip(review.trial_ids, _CROPS))
    print("Synthetic practice only; no recordings, OCR, or font labels.", file=output)
    for slot, reviewer_id in enumerate(review.reviewer_ids, start=1):
        print(f"Reviewer {slot}: use the terminal alone for this turn.", file=output, flush=True)
        while (prompt := review.next_trial(reviewer_id)) is not None:
            print(f"Crop {prompt.position}/{prompt.total}", file=output)
            print("\n".join(images[prompt.trial_id]), file=output, flush=True)
            while True:
                raw = read_private("Enter nothing, unsure, sketch JSON, or ? for help: ")
                if raw.strip() == "?":
                    print("Nothing = no visible mark; unsure = not confident enough to choose. "
                          "For a sketch, enter one list of strokes, each a list of [x,y] points. "
                          "Use 0 to 1 from left to right and top to bottom. "
                          "Example format: sketch [[[x1,y1],[x2,y2]]]; replace x and y with numbers. "
                          "Help does not submit an answer.", file=output, flush=True)
                    continue
                try:
                    response = _response(raw)
                except (ValueError, RecursionError):
                    print("Invalid response. Try this crop again.", file=output, flush=True)
                    continue
                review.submit(reviewer_id, prompt.trial_id, response)
                break
    report = review.report()
    print(json.dumps(report, indent=2), file=output)
    return report


def _read_hidden(prompt: str) -> str:
    # getpass normally falls back to echoing input when it cannot control the
    # terminal. Stop before reading anything instead.
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return getpass(prompt)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewers", type=int, choices=range(2, 13), default=2, metavar="2–12")
    args = parser.parse_args(argv)
    if not sys.stdin.isatty():
        parser.error("The demo requires an interactive terminal for hidden response entry.")
    try:
        run_demo(args.reviewers, read_private=_read_hidden, output=sys.stdout)
    except (EOFError, GetPassWarning, KeyboardInterrupt):
        print("\nReview cancelled. No report was generated.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
