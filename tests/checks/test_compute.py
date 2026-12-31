import pytest


@pytest.mark.parametrize("count,expected", [(2, "PASS"), (3, "FAIL"), (0, "PASS")])
def test_gpu_count(policy_data, run_policy, count, expected):
    policy_data["workload"]["compute"]["required_gpu_count"] = count
    findings, _ = run_policy()
    assert findings["compute.installed"].status == expected


def test_no_availability(run_policy):
    f, _ = run_policy()
    assert f["compute.allocatable"].status == "UNKNOWN"


def test_explicit_availability(policy_data, make_policy_evidence, run_policy):
    policy_data["workload"]["evidence_requirements"] = {"gpu_allocatable": {"required_type": "observed", "max_age_seconds": 60}}
    records = [make_policy_evidence("gpu_allocatable", "AVAILABLE", id=f"e-{i}", resource=f"gpu-0-{i}")
               for i in range(2)]
    f, _ = run_policy(records)
    assert f["compute.allocatable"].status == "PASS"
    assert f["compute.allocatable"].evidence_ids == ["e-0", "e-1"]


def test_mixed_memory(policy_snapshot, policy_data, run_policy):
    policy_data["workload"]["compute"]["min_gpu_memory_bytes"] = 80
    policy_snapshot.gpus[0].memory_bytes = 100
    policy_snapshot.gpus[1].memory_bytes = 40
    f, _ = run_policy()
    assert f["compute.memory_capacity"].status == "FAIL"
    assert f["compute.memory_available"].status == "UNKNOWN"


def test_missing_memory(policy_data, run_policy):
    policy_data["workload"]["compute"]["min_gpu_memory_bytes"] = 80
    assert run_policy()[0]["compute.memory_capacity"].status == "UNKNOWN"


def test_available_memory(policy_data, make_policy_evidence, run_policy):
    policy_data["workload"]["compute"]["min_gpu_memory_bytes"] = 80
    policy_data["workload"]["evidence_requirements"] = {"gpu_memory_available": {"required_type": "observed", "max_age_seconds": 60}}
    records = [make_policy_evidence("gpu_memory_available", 100, unit="bytes", id=f"e-{i}", resource=f"gpu-0-{i}")
               for i in range(2)]
    f, _ = run_policy(records)
    assert f["compute.memory_available"].status == "PASS"
    assert f["compute.memory_capacity"].status == "UNKNOWN"


def test_missing_scope_gpu(policy_data, run_policy):
    policy_data["workload"]["scope"]["gpu_ids"] = ["gpu-0-0", "gpu-missing"]
    assert run_policy()[0]["compute.installed"].status == "UNKNOWN"
