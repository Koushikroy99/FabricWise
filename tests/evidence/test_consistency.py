from fabricwise.evidence import resolve_evidence
from fabricwise.evidence.consistency import group_evidence


def test_distinct_attributes_and_types(make_record):
    records = [
        make_record(id="a", attribute="configured_link_speed", value=400, evidence_type="declared"),
        make_record(id="b"),
        make_record(id="c", attribute="measured_throughput", value=190, evidence_type="tested",
                    measurement_method="rdma-test", measurement_scope="a/b"),
        make_record(id="d", attribute="network.port.negotiated_speed_bps", unit="Mbps", value=200000),
        make_record(id="e", evidence_type="declared"),
    ]
    grouped = group_evidence(records)
    assert len(grouped) == 4
    assert any([r.id for r in group] == ["b", "d"] for group in grouped.values())


def test_distinct_measures_do_not_conflict(snapshot, as_of, make_record, make_request):
    records = [
        make_record(id="a", attribute="configured_link_speed", value=400, evidence_type="declared"),
        make_record(id="b"),
        make_record(id="c", attribute="measured_throughput", value=190, evidence_type="tested",
                    measurement_method="rdma-test", measurement_scope="a/b"),
    ]
    reqs = [make_request(attribute="configured_link_speed", required_type="declared"),
            make_request(), make_request(attribute="measured_throughput", required_type="tested",
                                         measurement_method="rdma-test", measurement_scope="a/b")]
    report = resolve_evidence(snapshot, records, reqs, as_of=as_of)
    assert all(r.status == "CONSISTENT" for r in report.results)
    assert len(report.provenance) == 3


def test_gpu_capacity_and_utilization_separate(make_record):
    records = [make_record(resource_id="gpu-001", attribute="gpu_memory_capacity", unit="GiB", value=80),
               make_record(id="b", resource_id="gpu-001", attribute="gpu_memory_utilization", unit="GiB", value=20)]
    assert len(group_evidence(records)) == 2
