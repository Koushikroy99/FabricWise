from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from fabricwise.evidence.freshness import Freshness, evaluate_freshness


def test_boundary(make_record, as_of):
    record = make_record()
    assert evaluate_freshness(record, as_of, 600) == Freshness.CURRENT
    assert evaluate_freshness(record, as_of + timedelta(microseconds=1), 600) == Freshness.STALE
    assert evaluate_freshness(record, as_of, None) == Freshness.CURRENT


def test_declared_collection_fallback(make_record, as_of):
    record = make_record(evidence_type="declared", observed_at=None)
    assert evaluate_freshness(record, as_of, 595) == Freshness.CURRENT


def test_missing_observation_is_not_fresh(make_record, as_of):
    record = make_record(observed_at=None)
    assert evaluate_freshness(record, as_of, None) == Freshness.MISSING_TIMESTAMP
    assert record.is_stale(900, as_of)


def test_future_collection(make_record):
    assert evaluate_freshness(make_record(), datetime(2026, 12, 30, 8, tzinfo=UTC), 900) == Freshness.FUTURE


@pytest.mark.parametrize("value", ["2026-12-30T08:00:00", 1798617600, "1798617600", "2026-12-30T08:00:00-00:00", "not-a-time"])
def test_bad_timestamp(make_record, value):
    with pytest.raises(ValidationError):
        make_record(collected_at=value)


def test_timezone_normalization(make_record):
    assert make_record(observed_at="2026-12-30T13:30:00+05:30").observed_at == datetime(2026, 12, 30, 8, tzinfo=UTC)


def test_invalid_evaluation_time(make_record):
    with pytest.raises(ValueError, match="timezone"):
        evaluate_freshness(make_record(), datetime(2026, 12, 30, 8), 900)


@pytest.mark.parametrize("age", [-1, True, 1.5])
def test_invalid_age(make_record, as_of, age):
    with pytest.raises(ValueError):
        evaluate_freshness(make_record(), as_of, age)


def test_observation_after_collection(make_record):
    with pytest.raises(ValidationError):
        make_record(observed_at="2026-12-30T09:00:00Z")
