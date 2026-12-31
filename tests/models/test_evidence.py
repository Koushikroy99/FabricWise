from datetime import UTC, datetime

from fabricwise.adapters.file_import import load_evidence


def test_staleness():
    e = load_evidence("examples/evidence/observations.yaml")[0]
    assert e.is_stale(900, datetime(2026, 12, 30, 8, 16, tzinfo=UTC))
    assert not e.is_stale(900, datetime(2026, 12, 30, 8, 10, tzinfo=UTC))
