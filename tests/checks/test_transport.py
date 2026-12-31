"""Exercise observed transport requirements using synthetic facts only."""
import pytest

ROCE = {
    "dscp": 48, "priority": 3, "pfc_enabled": True, "ecn_enabled": True,
    "min_mtu_bytes": 9000, "max_age_seconds": 60,
}
IB = {"min_active_mtu_bytes": 4096, "max_age_seconds": 60}


def roce_records(make):
    facts = [
        ("roce_dscp_priority", 3, "priority", "dscp:48"),
        ("roce_pfc_state", "ENABLED", "feature_state", "priority:3"),
        ("roce_ecn_state", "ENABLED", "feature_state", "dscp:48"),
        ("roce_mtu", 9000, "bytes", None),
    ]
    return [make(a, v, id=a, unit=u).model_copy(update={"measurement_scope": scope})
            for a, v, u, scope in facts]


@pytest.mark.parametrize("case,expected", [
    ("pass", "PASS"), ("disabled", "FAIL"), ("missing", "UNKNOWN"),
    ("stale", "UNKNOWN"), ("declared", "UNKNOWN"), ("wrong_scope", "UNKNOWN"),
    ("conflict", "UNKNOWN"), ("invalid_unit", "UNKNOWN"),
])
def test_roce_pfc(policy_data, make_policy_evidence, run_policy, case, expected):
    policy_data["workload"]["network"]["roce_v2"] = ROCE
    records = roce_records(make_policy_evidence)
    if case == "missing":
        records.pop(1)
    elif case == "disabled":
        records[1].value = "DISABLED"
    elif case == "stale":
        records[1] = make_policy_evidence("roce_pfc_state", "ENABLED", id="old", delta=61).model_copy(
            update={"measurement_scope": "priority:3"})
    elif case == "declared":
        records[1].evidence_type = "declared"
    elif case == "wrong_scope":
        records[1].measurement_scope = "priority:4"
    elif case == "conflict":
        records.append(records[1].model_copy(update={"id": "contradiction", "value": "DISABLED"}))
    elif case == "invalid_unit":
        records[1].unit = "bytes"
    findings, result = run_policy(records)
    assert findings["network.roce_v2.scope"].status == "PASS"
    assert findings["network.roce_v2.roce_pfc_state"].status == expected
    assert findings["network.roce_v2.roce_dscp_priority"].status == "PASS"
    assert findings["network.roce_v2.roce_ecn_state"].status == "PASS"
    assert findings["network.roce_v2.roce_mtu"].status == "PASS"
    if case == "pass":
        assert "roce_pfc_state" in findings["network.roce_v2.roce_pfc_state"].evidence_ids
    elif case == "disabled":
        assert "network.roce_v2.roce_pfc_state" in result.mandatory_failures


@pytest.mark.parametrize("attribute,value,expected", [
    ("roce_dscp_priority", 1, "FAIL"), ("roce_dscp_priority", 8, "UNKNOWN"),
    ("roce_dscp_priority", True, "UNKNOWN"), ("roce_ecn_state", "DISABLED", "FAIL"),
    ("roce_mtu", 1500, "FAIL"), ("roce_mtu", 0, "UNKNOWN"),
])
def test_roce_values(policy_data, make_policy_evidence, run_policy, attribute, value, expected):
    policy_data["workload"]["network"]["roce_v2"] = ROCE
    records = roce_records(make_policy_evidence)
    next(r for r in records if r.attribute == attribute).value = value
    assert run_policy(records)[0][f"network.roce_v2.{attribute}"].status == expected


@pytest.mark.parametrize("case,expected", [
    ("pass", "PASS"), ("port_down", "FAIL"), ("mtu_small", "FAIL"),
    ("sm_disabled", "FAIL"), ("sm_missing", "UNKNOWN"), ("sm_optional", "PASS"),
])
def test_ib(policy_data, policy_snapshot, make_policy_evidence, run_policy, case, expected):
    policy_data["workload"]["network"]["infiniband"] = {
        **IB, "require_subnet_manager": case != "sm_optional"
    }
    snapshot = policy_snapshot.model_dump(mode="json")
    snapshot["fabrics"][0].update(technology="infiniband", rdma_protocol="native_infiniband")
    from fabricwise.models.snapshot import InfrastructureSnapshot
    updated = InfrastructureSnapshot.model_validate(snapshot)
    records = [
        make_policy_evidence("ib_port_state", "DOWN" if case == "port_down" else "ACTIVE", id="state"),
        make_policy_evidence("ib_active_mtu", 2048 if case == "mtu_small" else 4096, id="mtu", unit="bytes"),
    ]
    if case not in ("sm_missing", "sm_optional"):
        records.append(make_policy_evidence("ib_subnet_manager_state",
                       "DISABLED" if case == "sm_disabled" else "ENABLED", id="sm", resource="fabric"))
    findings, _ = run_policy(records, snapshot=updated)
    assert findings["network.infiniband.scope"].status == "PASS"
    relevant = [f.status.value for key, f in findings.items() if key.startswith("network.infiniband.")]
    assert expected in relevant
    if expected == "PASS":
        assert set(relevant) == {"PASS"}


def test_wrong_transport(policy_data, make_policy_evidence, run_policy):
    policy_data["workload"]["network"]["infiniband"] = IB
    findings, _ = run_policy([])
    assert findings["network.infiniband.scope"].status == "FAIL"
    assert findings["network.infiniband.ib_port_state"].status == "UNKNOWN"


def test_empty_scope(policy_data, make_policy_evidence, run_policy):
    policy_data["workload"]["network"]["roce_v2"] = ROCE
    policy_data["workload"]["scope"]["port_ids"] = []
    findings, _ = run_policy(roce_records(make_policy_evidence))
    assert findings["network.roce_v2.scope"].status == "UNKNOWN"
    assert findings["network.roce_v2.roce_pfc_state"].status == "UNKNOWN"


def test_weak_override_rejected(policy_data, run_policy):
    policy_data["workload"]["network"]["roce_v2"] = ROCE
    policy_data["workload"]["evidence_requirements"] = {
        "roce_pfc_state": {"required_type": "declared", "measurement_scope": "priority:3"}
    }
    with pytest.raises(ValueError, match="weakens"):
        run_policy()


def test_mixed_transport_rejected(policy_data, run_policy):
    policy_data["workload"]["network"].update(roce_v2=ROCE, infiniband=IB)
    with pytest.raises(ValueError, match="separate transport"):
        run_policy()


@pytest.mark.parametrize("name,expected,key,status", [
    ("roce_v2_pfc_mismatch", "NOT_READY", "network.roce_v2.roce_pfc_state", "FAIL"),
    ("infiniband_active_ports", "INDETERMINATE", "network.infiniband.ib_port_state", "PASS"),
])
def test_transport_assessment_examples(name, expected, key, status):
    from fabricwise.assessment.engine import load_assessment_request
    from fabricwise.commands.actions import execute_request

    report = execute_request(load_assessment_request(f"examples/assessments/{name}.yaml"))
    assert report.synthetic
    assert report.assessment.overall_readiness.value == expected
    findings = {f.requirement_id: f for f in report.assessment.policy_findings}
    assert findings[key].status.value == status


@pytest.mark.parametrize("field,value", [("max_age_seconds", 61), ("measurement_scope", "priority:4")])
def test_weak_freshness_or_wrong_context(policy_data, run_policy, field, value):
    policy_data["workload"]["network"]["roce_v2"] = ROCE
    requirement = {"required_type": "observed", "max_age_seconds": 60, "measurement_scope": "priority:3"}
    requirement[field] = value
    policy_data["workload"]["evidence_requirements"] = {"roce_pfc_state": requirement}
    with pytest.raises(ValueError, match="weakens"):
        run_policy()
