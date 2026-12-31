from datetime import UTC, datetime

import pytest

from fabricwise.adapters.file_import import load_evidence, load_snapshot
from fabricwise.assessment import CandidateAllocation, RiskPolicy, assess
from fabricwise.policies import load_policy


@pytest.fixture
def assets():
    snapshot = load_snapshot("examples/clusters/policy_ready_cluster.yaml")
    policy = load_policy("examples/policies/strict_roce_training.yaml")
    records = load_evidence("examples/evidence/synthetic_policy_observations.yaml")
    allocation = CandidateAllocation(id="candidate", workload_id=policy.workload.id,
                                     gpu_ids=[g.id for g in snapshot.gpus], node_ids=["node-0", "node-1"],
                                     nic_ids=[n.id for n in snapshot.network_adapters], fabric_ids=["fabric"],
                                     endpoints=[{"source":"node-0","destination":"node-1"}])
    return snapshot, policy, records, allocation


@pytest.fixture
def stamp():
    return datetime(2026, 12, 31, tzinfo=UTC)


@pytest.fixture
def run(assets, stamp):
    def evaluate(risk_policy=RiskPolicy(max_failure_probes=0)):
        return assess(*assets, as_of=stamp, risk_policy=risk_policy)
    return evaluate


@pytest.fixture
def findings():
    def index(result):
        return {f.requirement_id: f for f in result.policy_findings + result.cross_layer_findings}
    return index
