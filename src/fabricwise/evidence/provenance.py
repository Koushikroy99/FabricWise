"""Preserve all original record fields and normalization outcomes."""

import json
from decimal import Decimal
from typing import Literal

from pydantic import Field

from fabricwise.models.common import StrictModel
from fabricwise.models.evidence import Evidence

from .consistency import normalize_value, semantic_spec


class Provenance(StrictModel):
    original: Evidence
    canonical_attribute: str | None = None
    normalized_value: Decimal | Literal["UP", "DOWN", "AVAILABLE", "UNAVAILABLE"] | None = None
    normalized_unit: str | None = None
    issues: list[str] = Field(default_factory=list)


def normalize_record(record: Evidence) -> Provenance:
    result = Provenance(original=record.model_copy(deep=True))
    try:
        spec = semantic_spec(record.attribute)
        result.canonical_attribute = spec.attribute
        result.normalized_value = normalize_value(record, spec.unit)
        result.normalized_unit = spec.unit
    except ValueError as exc:
        result.issues.append(str(exc))
    return result


def unique_records(records: list[Evidence]) -> list[Evidence]:
    """Exact repeated IDs are idempotent; contradictory ID reuse is invalid."""
    by_id: dict[str, Evidence] = {}
    for raw in records:
        # Revalidate copies, including instances mutated after construction.
        record = Evidence.model_validate(raw.model_dump(mode="python"))
        prior = by_id.get(record.id)
        if prior is not None and json.dumps(prior.model_dump(mode="json"), sort_keys=True) != json.dumps(record.model_dump(mode="json"), sort_keys=True):
            raise ValueError(f"Conflicting reuse of evidence ID: {record.id!r}")
        by_id[record.id] = record
    return [by_id[key] for key in sorted(by_id)]
