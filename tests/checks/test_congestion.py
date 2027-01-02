"""Host-scoped congestion evidence, no assumption of live hardware behavior."""
import pytest

ROCE = {"dscp": 48, "priority": 3, "pfc_enabled": True, "ecn_enabled": True,
        "min_mtu_bytes": 9000, "max_age_seconds": 60}


def roce_records(make):
    return [
        make("roce_dscp_priority", 3, unit="priority", id="dscp").model_copy(update={"measurement_scope": "dscp:48"}),
        make("roce_pfc_state", "ENABLED", id="pfc").model_copy(update={"measurement_scope": "priority:3"}),
        make("roce_ecn_state", "ENABLED", id="ecn").model_copy(update={"measurement_scope": "dscp:48"}),
        make("roce_mtu", 9000, unit="bytes", id="mtu"),
    ]


@pytest.mark.parametrize("case,expected", [
    ("pass", "PASS"), ("over", "FAIL"), ("missing", "UNKNOWN"),
    ("stale", "UNKNOWN"), ("declared", "UNKNOWN"), ("wrong_method", "UNKNOWN"),
    ("conflict", "UNKNOWN"), ("negative", "UNKNOWN"),
])
def test_congestion_rate(policy_data, make_policy_evidence, run_policy, case, expected):
    policy_data["workload"]["network"].update(roce_v2=ROCE, congestion={
        "require_dcqcn": False, "max_cnp_ignored_per_second": 0, "max_age_seconds": 60,
    })
    records = roce_records(make_policy_evidence)
    entry = make_policy_evidence("roce_cnp_ignored_rate", 2 if case == "over" else -1 if case == "negative" else 0,
                                 unit="events/sec", id="rate", delta=61 if case == "stale" else 0,
                                 kind="declared" if case == "declared" else "observed")
    entry.measurement_method = "instant" if case == "wrong_method" else "counter_delta_rate"
    entry.measurement_scope = "host-port"
    if case != "missing":
        records.append(entry)
    if case == "conflict":
        records.append(entry.model_copy(update={"id": "conflict", "value": 1}))
    findings, _ = run_policy(records)
    assert findings["network.congestion.scope"].status.value == "PASS"
    assert findings["network.congestion.roce_cnp_ignored_rate"].status.value == expected


@pytest.mark.parametrize("value,status", [("ENABLED", "PASS"), ("DISABLED", "FAIL"), (None, "UNKNOWN")])
def test_dcqcn(policy_data, make_policy_evidence, run_policy, value, status):
    policy_data["workload"]["network"].update(roce_v2=ROCE, congestion={"max_age_seconds": 60})
    records = roce_records(make_policy_evidence)
    if value:
        entry = make_policy_evidence("dcqcn_state", value, id="dcqcn")
        entry.measurement_scope = "host-port"
        records.append(entry)
    assert run_policy(records)[0]["network.congestion.dcqcn_state"].status.value == status


def test_empty_congestion_policy(policy_data, run_policy):
    policy_data["workload"]["network"].update(roce_v2=ROCE, congestion={"require_dcqcn": False, "max_age_seconds": 60})
    with pytest.raises(ValueError, match="must specify DCQCN"):
        run_policy()


def test_switch_ports_not_required(policy_data, make_policy_evidence, run_policy):
    policy_data["workload"]["network"].update(roce_v2=ROCE, congestion={"max_age_seconds": 60})
    policy_data["workload"]["scope"]["port_ids"].append("leaf-0-0-p-up-0")
    records = roce_records(make_policy_evidence)
    entry = make_policy_evidence("dcqcn_state", "ENABLED", id="dcqcn")
    entry.measurement_scope = "host-port"
    records.append(entry)
    f, r = run_policy(records)
    assert f["network.congestion.dcqcn_state"].status.value == "PASS"
    assert [row.resource_id for row in r.evidence_report.results if row.attribute == "dcqcn_state"] == ["nic-0-0-p-0"]


def test_congestion_example():
    from fabricwise.assessment.engine import load_assessment_request
    from fabricwise.commands.actions import execute_request

    report = execute_request(load_assessment_request("examples/assessments/roce_v2_congestion.yaml"))
    assert report.synthetic
    assert report.assessment.overall_readiness.value == "NOT_READY"
    findings = {f.requirement_id: f for f in report.assessment.policy_findings}
    assert findings["network.congestion.dcqcn_state"].status.value == "PASS"
    assert findings["network.congestion.roce_cnp_ignored_rate"].status.value == "FAIL"


@pytest.mark.parametrize(("case", "expected"), [
    ("exact", "PASS"), ("over", "FAIL"), ("missing", "UNKNOWN"),
    ("stale", "UNKNOWN"), ("wrong_method", "UNKNOWN"), ("conflict", "UNKNOWN"),
    ("negative", "UNKNOWN"), ("fraction", "UNKNOWN"), ("declared", "UNKNOWN"),
    ("wrong_scope", "UNKNOWN"),
])
def test_queue_occupancy(policy_data, make_policy_evidence, run_policy, case, expected):
    policy_data["workload"]["network"].update(roce_v2=ROCE, congestion={
        "require_dcqcn": False, "max_queue_occupancy_bytes": 128, "max_age_seconds": 60,
    })
    records = roce_records(make_policy_evidence)
    value = {"over": 129, "negative": -1, "fraction": 1.5}.get(case, 128)
    entry = make_policy_evidence("host_max_queue_occupancy_bytes", value, unit="bytes",
                                 id="queue", delta=61 if case == "stale" else 0,
                                 kind="declared" if case == "declared" else "observed")
    entry.measurement_method = "counter_delta_rate" if case == "wrong_method" else "queue_snapshot_max"
    entry.measurement_scope = "switch-port" if case == "wrong_scope" else "host-port"
    if case != "missing":
        records.append(entry)
    if case == "conflict":
        records.append(entry.model_copy(update={"id": "conflict", "value": 1}))
    f, _ = run_policy(records)
    assert f["network.congestion.host_max_queue_occupancy_bytes"].status.value == expected


def test_queue_example():
    from fabricwise.assessment.engine import load_assessment_request
    from fabricwise.commands.actions import execute_request

    report = execute_request(load_assessment_request("examples/assessments/roce_v2_queue_congestion.yaml"))
    assert report.synthetic
    assert report.assessment.overall_readiness.value == "NOT_READY"
    findings = {f.requirement_id: f for f in report.assessment.policy_findings}
    assert findings["network.congestion.roce_ecn_marked_rate"].status.value == "FAIL"
    assert findings["network.congestion.host_max_queue_occupancy_bytes"].status.value == "FAIL"
    assert findings["network.congestion.roce_cnp_ignored_rate"].status.value == "PASS"
