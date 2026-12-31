import pytest


@pytest.mark.parametrize("case,expected", [("current", "PASS"), ("stale", "UNKNOWN"),
                                          ("future", "UNKNOWN"), ("missing", "UNKNOWN")])
def test_freshness(policy_data, make_policy_evidence, run_policy, case, expected):
    policy_data["workload"]["evidence_requirements"] = {"negotiated_link_speed": {"required_type": "observed", "max_age_seconds": 60}}
    records = [] if case == "missing" else [make_policy_evidence("negotiated_link_speed", 200, unit="Gbps",
                                                               delta={"stale": 61, "future": -1}.get(case, 0))]
    f, r = run_policy(records)
    assert f["evidence.freshness"].status == expected
    if records:
        assert r.evidence_report.provenance[0].original == records[0]


def test_conflicts(policy_data, make_policy_evidence, run_policy):
    policy_data["workload"]["evidence_requirements"] = {"negotiated_link_speed": {"required_type": "observed", "max_age_seconds": 60}}
    records = [make_policy_evidence("negotiated_link_speed", v, unit="Gbps", id=f"e{i}") for i, v in enumerate([100, 200])]
    f, _ = run_policy(records)
    assert f["evidence.freshness"].status == "PASS"
    assert f["evidence.conflicts"].status == "UNKNOWN"
    assert f["evidence.conflicts"].evidence_ids == ["e0", "e1"]


def test_incompatible_metrics(policy_data, make_policy_evidence, run_policy):
    policy_data["workload"]["evidence_requirements"] = {"negotiated_link_speed": {"required_type": "observed"}}
    records = [make_policy_evidence("negotiated_link_speed", 200, unit="Gbps"),
               make_policy_evidence("configured_link_speed", 400, unit="Gbps", id="e2")]
    assert run_policy(records)[0]["evidence.conflicts"].status == "PASS"


def test_unsupported_attribute(policy_data, run_policy):
    policy_data["workload"]["evidence_requirements"] = {"magic_unknown": {"required_type": "observed"}}
    f, _ = run_policy()
    assert f["evidence.freshness"].status == f["evidence.conflicts"].status == "UNKNOWN"
