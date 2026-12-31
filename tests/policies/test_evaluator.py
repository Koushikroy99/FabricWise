def test_mandatory_failure(policy_data, run_policy):
    policy_data["workload"]["compute"]["required_gpu_count"] = 3
    _, r = run_policy()
    assert "compute.installed" in r.mandatory_failures


def test_mandatory_unknown(run_policy):
    _, r = run_policy()
    assert "compute.allocatable" in r.mandatory_unknowns


def test_advisory_warning(policy_data, run_policy):
    policy_data["workload"]["compute"]["required_gpu_count"] = 3
    policy_data["workload"]["classifications"] = {"compute.installed": "ADVISORY"}
    f, r = run_policy()
    assert f["compute.installed"].status == "WARNING"
    assert "compute.installed" in r.advisory_warnings and "compute.installed" not in r.mandatory_failures


def test_advisory_unknown_stays_unknown(policy_data, run_policy):
    policy_data["workload"]["classifications"] = {"compute.allocatable": "ADVISORY"}
    f, _ = run_policy()
    assert f["compute.allocatable"].status == "UNKNOWN"


def test_deterministic(policy_data, make_policy_evidence, run_policy):
    policy_data["workload"]["evidence_requirements"] = {"negotiated_link_speed": {"required_type": "observed"}}
    entries = [make_policy_evidence("negotiated_link_speed", v, id=f"e{i}", unit="Gbps") for i, v in enumerate([100, 200])]
    assert run_policy(entries)[1].model_dump_json() == run_policy(entries[::-1])[1].model_dump_json()


def test_no_overall_verdict(run_policy):
    _, r = run_policy()
    assert "overall_status" not in r.model_dump()
    assert sum(r.summary_counts.values()) == len(r.findings)
