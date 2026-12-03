"""Descriptive reference-font coverage by source class after explicit unblinding."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .branding import BRAND_FONT_VARIANTS
from .capture_inference import sample_class


SOURCE_CLASSES = {
    "empirical_laser": "Empirical laser (declared)",
    "declared_matched_control": "Matched control (declared)",
    "generated_null": "Generated null probe",
}
OUTCOMES = {
    "possible_match": "Possible match",
    "abstained": "Abstained",
    "unavailable": "Unavailable",
    "failed": "Failed",
    "unknown": "Unknown status",
}
INTERPRETATION = (
    "These are descriptive ROI attempt counts, not independent trials. Repeated frames and "
    "preprocessing variants can contribute multiple attempts. Generated null probes are not "
    "empirical controls. Possible shape matches are not decoding or evidence of origin."
)


def summarize_font_controls(run_record: dict[str, Any]) -> dict[str, Any]:
    """Summarize only audited variants and eligible source classes; never inspect sealed records."""
    state = run_record.get("review_state")
    if not isinstance(state, dict) or state.get("unblinded") is not True:
        return {"status": "sealed"}
    provenance = run_record.get("font_ocr_provenance")
    if not isinstance(provenance, dict):
        return {"status": "selection_not_recorded"}
    refs = provenance.get("selected_references")
    if provenance.get("schema_version") != 1 or not isinstance(refs, list):
        return {"status": "selection_not_recorded"}
    variants = list(dict.fromkeys(
        ref["variant"] for ref in refs if isinstance(ref, dict)
        and isinstance(ref.get("variant"), str) and ref["variant"] in BRAND_FONT_VARIANTS
    ))
    if not variants:
        return {"status": "not_selected"}
    engines = {f"codeofreality-template:{variant}": variant for variant in variants}
    observations = Counter()
    no_attempt = Counter()
    outcomes = Counter()
    for record in run_record.get("results", []):
        source = sample_class(record)
        if source not in SOURCE_CLASSES:
            continue
        observations[source] += 1
        attempted = set()
        for attempt in record.get("ocr_attempts", []):
            variant = engines.get(attempt.get("engine_id"))
            if variant is None:
                continue
            attempted.add(variant)
            outcomes[variant, source, _outcome(attempt)] += 1
        for variant in variants:
            if variant not in attempted:
                no_attempt[variant, source] += 1

    return {
        "status": "descriptive" if observations else "no_eligible_observations",
        "interpretation": INTERPRETATION,
        "rows": [
            {
                "variant": variant,
                "source_class": source,
                "observations": observations[source],
                "observations_without_attempt": no_attempt[variant, source],
                **{key: outcomes[variant, source, key] for key in OUTCOMES},
            }
            for variant in variants for source in SOURCE_CLASSES
        ],
    }


def _outcome(attempt: dict[str, Any]) -> str:
    if attempt.get("available") is False:
        return "unavailable"
    if attempt.get("failure_reason"):
        return "failed"
    if attempt.get("available") is not True:
        return "unknown"
    return "possible_match" if attempt.get("text") else "abstained"
