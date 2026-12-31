"""Freshness is evaluated at an explicit, timezone-aware instant."""

from datetime import UTC, datetime, timedelta
from enum import StrEnum

from fabricwise.models.enums import EvidenceType
from fabricwise.models.evidence import Evidence


class Freshness(StrEnum):
    CURRENT = "CURRENT"
    STALE = "STALE"
    FUTURE = "FUTURE"
    MISSING_TIMESTAMP = "MISSING_TIMESTAMP"


def utc_time(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Evaluation timestamp must be timezone-aware")
    return value.astimezone(UTC)


def evaluate_freshness(
    record: Evidence, as_of: datetime, max_age_seconds: int | None,
) -> Freshness:
    as_of = utc_time(as_of)
    if max_age_seconds is not None and (
        type(max_age_seconds) is not int or max_age_seconds < 0
    ):
        raise ValueError("Maximum evidence age must be a nonnegative integer or None")
    collected = utc_time(record.collected_at)
    observed = utc_time(record.observed_at) if record.observed_at is not None else None
    if observed is not None and observed > collected:
        raise ValueError("Observation timestamp is later than collection timestamp")
    if collected > as_of or (observed is not None and observed > as_of):
        return Freshness.FUTURE
    if observed is None and record.evidence_type != EvidenceType.DECLARED:
        return Freshness.MISSING_TIMESTAMP
    timestamp = observed if observed is not None else collected
    if max_age_seconds is not None:
        # Integer microseconds avoid rounding large elapsed times or overflowing timedelta.
        age = as_of - timestamp
        if age // timedelta(microseconds=1) > max_age_seconds * 1_000_000:
            return Freshness.STALE
    return Freshness.CURRENT
