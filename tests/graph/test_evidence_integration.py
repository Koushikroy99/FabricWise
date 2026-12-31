from datetime import timedelta

import pytest

from fabricwise.graph import analyze_connectivity, build_graph
from fabricwise.graph.results import GraphStatus, OperationalStatus
from fabricwise.models.evidence import Evidence
from fabricwise.models.workload import EvidenceRequirement


def evidence(stamp, name, value, link="access-0-0", delta=0):
    return Evidence(id=name, resource_id=link, attribute="link_operational_status", value=value,
                    evidence_type="observed", source_id=name, observed_at=stamp-timedelta(seconds=delta),
                    collected_at=stamp)


def overlay(snapshot, stamp, records):
    return build_graph(snapshot, evidence=records, as_of=stamp,
                       status_requirement=EvidenceRequirement(required_type="observed", max_age_seconds=60))


@pytest.mark.parametrize("case", ["missing", "stale", "conflict"])
def test_unknown(snapshot, stamp, case):
    records = [] if case == "missing" else [evidence(stamp, "a", "DOWN", delta=90)] if case == "stale" else [
        evidence(stamp, "a", "UP"), evidence(stamp, "b", "DOWN")]
    m = overlay(snapshot, stamp, records)
    assert m.link_states["access-0-0"] == "UNKNOWN"
    assert m.evidence_report is not None
    if case == "conflict":
        assert len(m.evidence_report.provenance) == 2


def test_down_overlay_preserves_topology(snapshot, stamp):
    records = [evidence(stamp, "a", "DOWN"), evidence(stamp, "b", "DOWN", link="access-0-1")]
    before = [r.model_dump() for r in records]
    m = overlay(snapshot, stamp, records)
    result = analyze_connectivity(m, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True)
    assert result.status == GraphStatus.MODELED_CONNECTED
    assert result.operational_status == OperationalStatus.MODELED_BLOCKED_BY_OBSERVED_DOWN
    assert set(result.supporting_evidence_ids) == {"a", "b"}
    assert len(m.snapshot.network_links) == len(snapshot.network_links)
    assert [r.model_dump() for r in records] == before
    with pytest.raises(ValueError):
        analyze_connectivity(m, "node-0", "node-1", as_of=stamp+timedelta(days=1))


def test_negotiated_speed(snapshot, stamp):
    record = Evidence(id="speed", resource_id="nic-0-0-p-0", attribute="negotiated_link_speed", value=200,
                      unit="Gbps", evidence_type="observed", source_id="synthetic", observed_at=stamp,
                      collected_at=stamp)
    req = EvidenceRequirement(required_type="observed", max_age_seconds=60)
    m = build_graph(snapshot, evidence=[record], as_of=stamp, status_requirement=req, speed_requirement=req)
    assert m.evidence_report.provenance[0].normalized_value == 200000000000
    assert m.negotiated_speed_bps["nic-0-0-p-0"] == 200000000000
    assert m.negotiated_speed_bps["nic-0-1-p-0"] is None
    result = analyze_connectivity(m, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True)
    assert "speed" in result.supporting_evidence_ids
