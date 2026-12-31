import pytest
from pydantic import ValidationError

from fabricwise.adapters.file_import import load_evidence, load_policy, load_snapshot
from fabricwise.models.snapshot import InfrastructureSnapshot


def sample(): return load_snapshot("examples/clusters/small_cluster.yaml")
def test_valid_model():
    obj = sample()
    assert len(obj.gpus) == 1
    assert obj.gpus[0].memory_bytes == 85899345920

def test_policy_and_evidence():
    assert load_policy("examples/policies/distributed_training.yaml").workload.network.rdma_required
    assert load_evidence("examples/evidence/observations.yaml")[0].value == 200000000000

@pytest.mark.parametrize("section,field,value", [
    ("gpus", "node_id", "missing-node"),
    ("network_adapters", "node_id", "missing-node"),
    ("network_links", "endpoint_a", "missing-port"),
    ("network_ports", "owner_id", "missing-switch"),
    ("topology_connections", "source_id", "missing-gpu"),
])
def test_dangling_references(section, field, value):
    data = sample().model_dump(mode="json")
    data[section][0][field] = value
    with pytest.raises(ValidationError):
        InfrastructureSnapshot.model_validate(data)

def test_duplicate_ids():
    data = sample().model_dump(mode="json")
    data["gpus"][0]["id"] = data["nodes"][0]["id"]
    with pytest.raises(ValidationError):
        InfrastructureSnapshot.model_validate(data)

def test_missing_memory_not_zero():
    data = sample().model_dump(mode="json")
    data["gpus"][0].pop("memory_bytes")
    assert InfrastructureSnapshot.model_validate(data).gpus[0].memory_bytes is None
