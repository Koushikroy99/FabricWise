"""Convert two exported Prometheus instant-vector responses; no network access."""
from decimal import Decimal, InvalidOperation
from math import isfinite

from pydantic import Field

from fabricwise.models.common import StrictModel
from fabricwise.telemetry.onboarding import COUNTERS, Mapping, Packet, Sample


class Series(StrictModel):
    mapping: str
    attribute: str
    labels: dict[str, str] = Field(min_length=1)


class ExportPair(StrictModel):
    synthetic: bool = Field(strict=True)
    mappings: list[Mapping] = Field(min_length=1, max_length=512)
    series: list[Series] = Field(min_length=1, max_length=1024)
    before: dict
    after: dict


def _select(response, labels):
    data = response.get("data")
    if response.get("status") != "success" or not isinstance(data, dict) or data.get("resultType") != "vector":
        raise ValueError("Expected successful Prometheus instant-vector export")
    entries = data.get("result")
    if not isinstance(entries, list) or len(entries) > 10000 or not all(isinstance(e, dict) for e in entries):
        raise ValueError("Invalid or oversized vector")
    matches = [e for e in entries if e.get("metric") == labels]
    if len(matches) > 1:
        raise ValueError("Ambiguous series mapping")
    if not matches:
        return None
    pair = matches[0].get("value")
    if not isinstance(pair, list) or len(pair) != 2 or isinstance(pair[0], bool):
        raise ValueError("Invalid Prometheus sample")
    try:
        stamp, value = float(pair[0]), Decimal(str(pair[1]))
    except (ValueError, TypeError, InvalidOperation) as exc:
        raise ValueError("Invalid vector sample") from exc
    if not isfinite(stamp) or not value.is_finite() or value < 0 or value != value.to_integral_value() or value > 2**64-1:
        raise ValueError("Counter must be a bounded nonnegative integer")
    from datetime import UTC, datetime
    try:
        return datetime.fromtimestamp(stamp, UTC).isoformat(), int(value)
    except (ValueError, OverflowError, OSError) as exc:
        raise ValueError("Invalid vector timestamp") from exc


def convert(pair: ExportPair) -> Packet:
    records = []
    keys = set()
    aliases = {m.alias for m in pair.mappings}
    for series in pair.series:
        key = (series.mapping, series.attribute)
        if key in keys or series.mapping not in aliases or series.attribute not in COUNTERS:
            raise ValueError("Unknown or duplicate explicit counter mapping")
        keys.add(key)
        before, after = (_select(r, series.labels) for r in (pair.before, pair.after))
        if before is None or after is None:
            # Missing series remains missing, not zero.
            continue
        t0, v0 = before
        t1, v1 = after
        records.append(Sample(mapping=series.mapping, record_id=f"prom:{series.attribute}:{t0}:{t1}",
                              attribute=series.attribute, unit="events/sec", observed_at=t1, collected_at=t1,
                              method="counter_delta_rate", scope="host-port", counter_start=v0, counter_end=v1,
                              counter_start_at=t0))
    return Packet(schema_version="1.0", synthetic=pair.synthetic, mappings=pair.mappings, samples=records)
