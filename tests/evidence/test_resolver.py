from datetime import UTC, datetime

import pytest

from fabricwise.adapters.file_import import load_evidence, load_policy
from fabricwise.evidence import ResolutionStatus, resolve_evidence


def test_single_record(snapshot, as_of, make_record, make_request):
    result = resolve_evidence(snapshot, [make_record()], [make_request()], as_of=as_of)
    assert result.results[0].status == ResolutionStatus.CONSISTENT
    assert result.results[0].applicable_evidence_ids == ["evd-1"]
    assert result.results[0].evaluated_at == as_of


def test_equal_and_conflicting_records(snapshot, as_of, make_record, make_request):
    first = make_record()
    equal = make_record(id="evd-2", value=200000, unit="Mbps", source_id="other")
    different = make_record(id="evd-3", value=100, source_id="other")
    assert resolve_evidence(snapshot, [first, equal], [make_request()], as_of=as_of).results[0].status == ResolutionStatus.CONSISTENT
    result = resolve_evidence(snapshot, [first, equal, different], [make_request()], as_of=as_of).results[0]
    assert result.status == ResolutionStatus.CONFLICTING
    assert result.conflicting_evidence_ids == ["evd-1", "evd-2", "evd-3"]


@pytest.mark.parametrize("changes,status,reason", [
    ({"observed_at": "2026-12-30T07:00:00Z"}, "STALE", "STALE"),
    ({"collected_at": "2026-12-30T09:00:00Z"}, "INSUFFICIENT", "FUTURE"),
    ({"observed_at": None}, "INSUFFICIENT", "MISSING_TIMESTAMP"),
    ({"unit": "GBps"}, "INSUFFICIENT", "Unsupported"),
    ({"evidence_type": "declared"}, "INSUFFICIENT", "Evidence type"),
    ({"source_id": "unapproved"}, "INSUFFICIENT", "Source is not allowed"),
])
def test_exclusions(snapshot, as_of, make_record, make_request, changes, status, reason):
    request = make_request(allowed_source_ids=["lab"])
    result = resolve_evidence(snapshot, [make_record(**changes)], [request], as_of=as_of).results[0]
    assert result.status == status
    assert result.excluded_evidence_ids == ["evd-1"]
    assert any(reason in item for item in result.exclusion_reasons["evd-1"])
    assert result.missing_requirements


def test_missing(snapshot, as_of, make_request):
    result = resolve_evidence(snapshot, [], [make_request()], as_of=as_of).results[0]
    assert result.status == "MISSING"
    assert result.missing_requirements


def test_unknown_resource(snapshot, as_of, make_record, make_request):
    report = resolve_evidence(snapshot, [make_record(resource_id="unknown")],
                              [make_request(resource_id="unknown")], as_of=as_of)
    assert report.results[0].status == "INSUFFICIENT"
    assert "Unknown resource ID" in report.provenance[0].issues


def test_wrong_resource_type(snapshot, as_of, make_record, make_request):
    report = resolve_evidence(snapshot, [make_record(resource_id="gpu-001")],
                              [make_request(resource_id="gpu-001")], as_of=as_of)
    assert report.results[0].status == "INSUFFICIENT"
    assert report.results[0].applicable_evidence_ids == []


def test_tested_context(snapshot, as_of, make_record, make_request):
    request = make_request(attribute="measured_throughput", required_type="tested",
                           measurement_method="rdma-test", measurement_scope="port-a/port-b")
    base = make_record(attribute="measured_throughput", evidence_type="tested")
    missing = resolve_evidence(snapshot, [base], [request], as_of=as_of).results[0]
    assert missing.status == "INSUFFICIENT"
    valid = make_record(id="valid", attribute="measured_throughput", evidence_type="tested",
                        measurement_method="rdma-test", measurement_scope="port-a/port-b")
    other = make_record(id="other", attribute="measured_throughput", evidence_type="tested",
                        measurement_method="rdma-test", measurement_scope="port-a/port-c", value=12)
    result = resolve_evidence(snapshot, [base, valid, other], [request], as_of=as_of).results[0]
    assert result.status == "CONSISTENT"
    assert result.applicable_evidence_ids == ["valid"]
    assert result.excluded_evidence_ids == ["evd-1", "other"]


def test_deterministic(snapshot, as_of, make_record, make_request):
    records = [make_record(), make_record(id="evd-2", value=100)]
    requests = [make_request(), make_request(attribute="configured_link_speed", required_type="declared")]
    first = resolve_evidence(snapshot, records, requests, as_of=as_of)
    second = resolve_evidence(snapshot, records[::-1], requests[::-1], as_of=as_of)
    assert first.model_dump_json() == second.model_dump_json()


def test_no_age_window_different_times(snapshot, as_of, make_record, make_request):
    records = [make_record(), make_record(id="evd-2", observed_at="2026-12-30T08:00:01Z", value=3)]
    result = resolve_evidence(snapshot, records, [make_request(max_age_seconds=None)], as_of=as_of).results[0]
    assert result.status == "INSUFFICIENT"
    assert not result.conflicting_evidence_ids


@pytest.mark.parametrize("name,expected", [
    ("consistent", "CONSISTENT"), ("conflicting", "CONFLICTING"),
    ("stale", "STALE"), ("missing", "MISSING"),
])
def test_example_files(snapshot, name, expected, make_request):
    policy = load_policy("examples/policies/distributed_training.yaml")
    request = make_request(attribute="network_link_speed")
    request.requirement = policy.workload.evidence_requirements["network_link_speed"]
    records = load_evidence(f"examples/evidence/{name}_evidence.yaml")
    result = resolve_evidence(snapshot, records, [request],
                              as_of=datetime(2026, 12, 30, 8, 10, tzinfo=UTC)).results[0]
    assert result.status == expected
