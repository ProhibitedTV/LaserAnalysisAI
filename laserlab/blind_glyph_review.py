"""Local in-memory review ceremony; not a security or preregistration boundary."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from math import isfinite
from secrets import SystemRandom, token_hex
from typing import Literal


Choice = Literal["sketch", "nothing", "unsure"]
Point = tuple[float, float]
_CHOICES = ("sketch", "nothing", "unsure")
_MAX_TRIALS = 256
_MAX_REVIEWERS = 12
_MAX_POINTS = 2048
_SKETCH_GRID = 64
_SKETCH_METHOD = "crop-position-stroke-mask-iou-v1"


@dataclass(frozen=True)
class TrialPrompt:
    """Only the opaque trial identifier and its place in this reviewer's order."""

    trial_id: str
    position: int
    total: int


@dataclass(frozen=True)
class Response:
    choice: Choice
    strokes: tuple[tuple[Point, ...], ...] = ()

    def __post_init__(self):
        if self.choice not in _CHOICES:
            raise ValueError("Choose sketch, nothing, or unsure.")
        if not isinstance(self.strokes, tuple):
            raise ValueError("Strokes must be immutable.")
        if self.choice != "sketch":
            if self.strokes:
                raise ValueError("Only a sketch response can carry strokes.")
            return
        if not self.strokes or len(self.strokes) > _MAX_POINTS:
            raise ValueError("A sketch needs at least one nonempty stroke.")
        total = 0
        for stroke in self.strokes:
            if not isinstance(stroke, tuple) or not stroke:
                raise ValueError("Each stroke must contain at least one point.")
            total += len(stroke)
            if total > _MAX_POINTS:
                raise ValueError("Sketch exceeds the point limit.")
            for point in stroke:
                if not isinstance(point, tuple) or len(point) != 2 or any(
                    type(c) not in (float, int) or not (0 <= c <= 1) or not isfinite(c)
                    for c in point
                ):
                    raise ValueError("Use finite normalized crop coordinates from 0 to 1.")


def _stroke_mask(response: Response) -> int:
    """Rasterize on the shared crop grid without translating or aligning strokes."""
    from PIL import Image, ImageDraw

    image = Image.new("1", (_SKETCH_GRID, _SKETCH_GRID))
    draw = ImageDraw.Draw(image)
    edge = _SKETCH_GRID - 1
    for stroke in response.strokes:
        points = [(round(x * edge), round(y * edge)) for x, y in stroke]
        for first, second in zip(points, points[1:]):
            # Canonicalize direction so a reversed stroke scores identically.
            draw.line(sorted((first, second)), fill=1, width=3)
        for x, y in points:
            draw.ellipse((x - 1, y - 1, x + 1, y + 1), fill=1)
    return int.from_bytes(image.tobytes(), "big")


class BlindGlyphReview:
    """Collect independent responses before allowing a descriptive comparison.

    The caller privately associates the generated IDs with prepared crops. This
    object never receives paths, source roles, OCR, fonts, or reviewer names.
    The application must avoid disclosing those details alongside the pixels.
    """

    def __init__(self, trial_count: int, reviewer_count: int):
        if type(trial_count) is not int or not 2 <= trial_count <= _MAX_TRIALS:
            raise ValueError("Use 2 to 256 trials.")
        if type(reviewer_count) is not int or not 2 <= reviewer_count <= _MAX_REVIEWERS:
            raise ValueError("Use 2 to 12 reviewers.")
        self.trial_ids = self._tokens(trial_count)
        self.reviewer_ids = self._tokens(reviewer_count)
        rng = SystemRandom()
        self._order = {r: tuple(rng.sample(self.trial_ids, trial_count)) for r in self.reviewer_ids}
        self._responses: dict[str, dict[str, Response]] = {r: {} for r in self.reviewer_ids}

    @staticmethod
    def _tokens(count: int) -> tuple[str, ...]:
        ids = tuple(token_hex(16) for _ in range(count))
        if len(set(ids)) != count:
            raise RuntimeError("Could not assign unique opaque review IDs.")
        return ids

    def next_trial(self, reviewer_id: str) -> TrialPrompt | None:
        if reviewer_id not in self._responses:
            raise ValueError("Unknown reviewer token.")
        order = self._order[reviewer_id]
        index = len(self._responses[reviewer_id])
        return None if index == len(order) else TrialPrompt(order[index], index + 1, len(order))

    def submit(self, reviewer_id: str, trial_id: str, response: Response) -> None:
        prompt = self.next_trial(reviewer_id)
        if prompt is None or prompt.trial_id != trial_id:
            raise ValueError("Only the current unanswered trial accepts a response.")
        if type(response) is not Response:
            raise ValueError("A validated response is required.")
        self._responses[reviewer_id][trial_id] = response

    def report(self) -> dict:
        if any(self.next_trial(r) is not None for r in self.reviewer_ids):
            raise ValueError("All assigned responses are required before showing a comparison.")
        rows = []
        for trial_id in self.trial_ids:
            responses = [self._responses[r][trial_id] for r in self.reviewer_ids]
            choices = Counter(response.choice for response in responses)
            masks = [_stroke_mask(r) for r in responses if r.choice == "sketch"]
            scores = [(a & b).bit_count() / (a | b).bit_count() for a, b in combinations(masks, 2)]
            rows.append({
                "trial_id": trial_id,
                "choices": {c: choices[c] for c in _CHOICES},
                "sketch_pair_count": len(scores),
                "mean_sketch_overlap_iou": sum(scores) / len(scores) if scores else None,
            })
        return {
            "trial_count": len(self.trial_ids),
            "reviewers_per_trial": len(self.reviewer_ids),
            "trials": rows,
            "sketch_overlap_method": _SKETCH_METHOD,
            "interpretation": (
                "Descriptive counts and positional overlap of submitted sketch pairs on the synthetic crop grid. "
                "Nothing and Unsure are not sketches. Reviewers can trace the same visible marks; similarity "
                "does not establish symbol identity, independence, or significance."
            ),
        }
