import json

import pytest

from fabricwise.policies import load_policy


def test_json_loader(tmp_path, policy_data):
    p = tmp_path / "policy.json"
    p.write_text(json.dumps(policy_data))
    assert load_policy(p).workload.id == "test"


@pytest.mark.parametrize("bad", [{"required_gpu_count": -1}, {"required_gpu_count": 1, "unknown": 4}])
def test_invalid_schema(tmp_path, policy_data, bad):
    policy_data["workload"]["compute"] = bad
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(policy_data))
    with pytest.raises(ValueError):
        load_policy(p)


def test_unsupported_classification(tmp_path, policy_data):
    policy_data["workload"]["classifications"] = {"magic": "MANDATORY"}
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(policy_data))
    with pytest.raises(ValueError, match="Unsupported"):
        load_policy(p)


@pytest.mark.parametrize("name,counts", [
    ("single_node_inference", {"PASS": 6, "FAIL": 0, "WARNING": 0, "UNKNOWN": 0}),
    ("distributed_training", {"PASS": 9, "FAIL": 2, "WARNING": 1, "UNKNOWN": 1}),
    ("hpc_mpi", {"PASS": 4, "FAIL": 0, "WARNING": 0, "UNKNOWN": 1}),
    ("strict_roce_training", {"PASS": 13, "FAIL": 0, "WARNING": 0, "UNKNOWN": 1}),
])
def test_example_results(name, counts, policy_stamp):
    from fabricwise.adapters.file_import import load_evidence, load_snapshot
    from fabricwise.policies import evaluate_policy

    policy = load_policy(f"examples/policies/{name}.yaml")
    snapshot = load_snapshot("examples/clusters/policy_ready_cluster.yaml")
    records = [] if name == "hpc_mpi" else load_evidence("examples/evidence/synthetic_policy_observations.yaml")
    assert evaluate_policy(snapshot, policy, records, as_of=policy_stamp).summary_counts == counts
