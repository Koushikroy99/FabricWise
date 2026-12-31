from decimal import Decimal

import pytest

from fabricwise.evidence.consistency import normalize_unit


@pytest.mark.parametrize("value,unit,canonical,expected", [
    (1, "bits/sec", "bits/sec", 1),
    (1, "Kbps", "bits/sec", 1000),
    (1, "Mbps", "bits/sec", 1000000),
    (0.2, "Gbps", "bits/sec", 200000000),
    (1, "bytes", "bytes", 1),
    (1, "KiB", "bytes", 1024),
    (1, "MiB", "bytes", 1048576),
    (1, "GiB", "bytes", 1073741824),
    (1, "seconds", "seconds", 1),
    (125, "milliseconds", "seconds", Decimal("0.125")),
])
def test_conversions(value, unit, canonical, expected):
    assert normalize_unit(value, unit, canonical) == expected


@pytest.mark.parametrize("value,unit", [
    (True, "Gbps"), ("1", "Gbps"), (-1, "Gbps"), (float("inf"), "Gbps"),
    (float("nan"), "Gbps"), (1, None), (1, "GBps"), (1, "bytes"), (1, "gbps"),
])
def test_invalid_or_incompatible(value, unit):
    with pytest.raises(ValueError):
        normalize_unit(value, unit, "bits/sec")
