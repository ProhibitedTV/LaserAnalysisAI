"""Compare a single public link on request, then separately confirm any local change."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .artifacts import sha256_json
from .catalog_cache import canonical_public_record, live_provenance
from .manifest import load_manifest, manifest_path, write_manifest
from .veilbreak_bridge import (
    VeilbreakClient, linked_record, read_public_record, validated_catalog_provenance,
)


@dataclass(frozen=True)
class SavedLink:
    directory: Path
    manifest_digest: str
    kind: str
    record_id: int

    @property
    def label(self) -> str:
        return f"{self.kind.capitalize()} #{self.record_id}"


@dataclass(frozen=True)
class LinkComparison:
    link: SavedLink
    changes: tuple[str, ...]
    replacement_json: str


def _editable(directory: Path) -> dict:
    if manifest_path(directory).is_symlink():
        raise ValueError("Open the original experiment before checking links.")
    data = load_manifest(directory)
    if not data.get("experiment_id") or data.get("experiment_purpose") == "demo":
        raise ValueError("Open a personal experiment before checking links.")
    if not isinstance(data.get("outputs"), dict) or data["outputs"].get("review_state") == "blinded":
        raise ValueError("Unblind the latest review before checking linked references.")
    records = data.get("external_dataset_references", [])
    if not isinstance(records, list) or not all(isinstance(row, dict) for row in records):
        raise ValueError("The saved references are invalid.")
    return data


def saved_links(directory: Path) -> list[SavedLink]:
    """Enumerate locally without trusting saved endpoints or titles."""
    directory = directory.resolve()
    data = _editable(directory)
    digest = sha256_json(data)
    links = []
    seen = set()
    for row in data.get("external_dataset_references", []):
        if row.get("source") != "veilbreak":
            continue
        kind, number = row.get("record_type"), row.get("record_id")
        if kind not in ("protocol", "experiment") or type(number) is not int or not 0 < number < 2**53:
            raise ValueError("The experiment has an invalid Veilbreak reference.")
        if (kind, number) in seen:
            raise ValueError("Duplicate Veilbreak link. Re-link it from the public catalog first.")
        seen.add((kind, number))
        links.append(SavedLink(directory, digest, kind, number))
    return links


def _current(link: SavedLink) -> tuple[dict, int]:
    data = _editable(link.directory)
    if sha256_json(data) != link.manifest_digest:
        raise ValueError("The experiment changed. Check the reference again.")
    for index, row in enumerate(data.get("external_dataset_references", [])):
        if (row.get("source") == "veilbreak" and row.get("record_type") == link.kind
                and row.get("record_id") == link.record_id):
            return data, index
    raise ValueError("The selected link is no longer available.")


def compare_link(link: SavedLink, *, client: VeilbreakClient | None = None) -> LinkComparison:
    data, index = _current(link)
    catalog = link.kind + "s"
    old = canonical_public_record(data["external_dataset_references"][index], catalog)
    live = read_public_record(catalog, link.record_id, client=client)
    new = canonical_public_record(live, catalog)
    new["catalog_provenance"] = live_provenance()
    changes = []
    fields = {"wavelength_nm": "Wavelength (nm)", "rated_power_mw": "Rated power (mW)",
              "projection_distance_meters": "Distance (m)", "laser_class_label": "Laser class",
              "laser_pattern_type": "Pattern", "equipment": "Equipment", "tags": "Tags"}
    for key, label in (("title", "Title"), *fields.items()):
        before, after = ((row if key == "title" else row["optical_metadata"])[key] for row in (old, new))
        if before != after:
            # Quote embedded newlines and controls so record text cannot invent another row.
            changes.append(f"{label}\n  Saved   {json.dumps(before, ensure_ascii=False, sort_keys=True)}"
                           f"\n  Public  {json.dumps(after, ensure_ascii=False, sort_keys=True)}")
    _current(link)
    return LinkComparison(link, tuple(changes), json.dumps(new, allow_nan=False))


def apply_comparison(comparison: LinkComparison, *, confirmed: bool = False) -> None:
    """Use the reviewed response, never a second network read."""
    if confirmed is not True or not comparison.changes:
        raise ValueError("Review and confirm a changed reference before saving.")
    link = comparison.link
    new = json.loads(comparison.replacement_json)
    if new["record_id"] != link.record_id or new["record_type"] != link.kind:
        raise ValueError("The public record does not match the link.")
    reviewed = canonical_public_record(new, link.kind + "s")
    reviewed["catalog_provenance"] = validated_catalog_provenance(new["catalog_provenance"])
    replacement = linked_record(reviewed)
    data, index = _current(link)
    data["external_dataset_references"][index] = replacement
    write_manifest(link.directory, data)
