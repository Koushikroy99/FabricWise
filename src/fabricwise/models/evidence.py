import json
import re
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import field_validator, model_validator

from .common import Resource
from .enums import EvidenceType


class Evidence(Resource):
    resource_id: str
    attribute: str
    value: Any
    unit: str | None = None
    evidence_type: EvidenceType
    source_id: str
    source_record_id: str | None = None
    observed_at: datetime | None = None
    collected_at: datetime
    schema_version: Literal["0.2"] = "0.2"
    measurement_method: str | None = None
    measurement_scope: str | None = None

    @field_validator("id", "resource_id", "attribute", "source_id",
                     "source_record_id", "measurement_method", "measurement_scope")
    @classmethod
    def nonblank(cls, value: str | None) -> str | None:
        if value is not None and (not value.strip() or value != value.strip()):
            raise ValueError("Identifiers and context must be nonblank and trimmed")
        return value

    @field_validator("value")
    @classmethod
    def json_value(cls, value: Any) -> Any:
        # Evidence has to remain round-trip serializable in an explainable report.
        def canonical(item: Any, depth: int = 0) -> Any:
            if depth > 64:
                raise ValueError("Evidence value nesting exceeds 64 levels")
            if type(item) is dict:
                if any(type(key) is not str for key in item):
                    raise ValueError("Evidence object keys must be strings")
                return {key: canonical(item[key], depth + 1) for key in sorted(item)}
            if type(item) is list:
                return [canonical(value, depth + 1) for value in item]
            if item is None or type(item) in (str, int, float, bool):
                return item
            raise ValueError("Evidence value must be JSON-compatible data")

        try:
            result = canonical(value)
            json.dumps(result, allow_nan=False)
        except (ValueError, TypeError, RecursionError) as exc:
            raise ValueError("Evidence value must be finite JSON-compatible data") from exc
        return result

    @field_validator("observed_at", "collected_at", mode="before")
    @classmethod
    def timestamp_input(cls, value: Any) -> Any:
        if value is not None and not isinstance(value, (str, datetime)):
            raise ValueError("Use an explicit timezone-aware timestamp, not an epoch number")
        if isinstance(value, str) and not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})", value
        ):
            raise ValueError("Use ISO 8601 with an explicit UTC offset or Z")
        if isinstance(value, str) and value.endswith("-00:00"):
            raise ValueError("Unknown UTC offset -00:00 is ambiguous")
        return value

    @field_validator("observed_at", "collected_at")
    @classmethod
    def utc_timestamp(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.utcoffset() is None:
            raise ValueError("Evidence timestamps must have a timezone")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def timestamps(self):
        if self.observed_at and self.observed_at > self.collected_at:
            raise ValueError("observed_at cannot be later than collected_at")
        return self

    def is_stale(self, max_age_seconds: int, as_of: datetime) -> bool:
        """Legacy helper. Unusable time evidence is conservatively not fresh."""
        from fabricwise.evidence.freshness import Freshness, evaluate_freshness

        return evaluate_freshness(self, as_of, max_age_seconds) != Freshness.CURRENT
