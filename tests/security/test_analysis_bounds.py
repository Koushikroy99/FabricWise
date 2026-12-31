from datetime import UTC, datetime

import networkx as nx
import pytest

from fabricwise.assessment import CandidateAllocation
from fabricwise.evidence.consistency import normalize_unit
from fabricwise.graph.failure_domains import build_domain_index
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import AssessmentScope


@pytest.mark.parametrize("cls,base", [(AssessmentScope, {}), (CandidateAllocation, {
    "id":"c", "workload_id":"w", "gpu_ids":[], "node_ids":[], "nic_ids":[], "fabric_ids":[]})])
def test_endpoint_budget(cls, base):
    with pytest.raises(ValueError):
        cls.model_validate({**base,"endpoints":[{"source":f"n{i}", "destination":f"n{i+1}"} for i in range(65)]})


@pytest.mark.parametrize("value,unit", [(10**101,"Gbps"), (2,"unknown"), (float("inf"),"Gbps"), (True,"Gbps")])
def test_invalid_quantity(value, unit):
    with pytest.raises(ValueError):
        normalize_unit(value, unit, "bits/sec")


def test_domain_expansion_budget():
    # 501 domains with a root containing 500 modeled descendants: enough
    # to cross the explicit expansion limit without materializing millions.
    graph = nx.DiGraph()
    graph.add_edges_from(("cluster", f"n{i}") for i in range(500))
    snap = InfrastructureSnapshot.model_validate({
        "schema_version":"0.2","snapshot":{"id":"synthetic","generated_at":datetime(2026,1,1,tzinfo=UTC)},
        "clusters":[{"id":"cluster","name":"Synthetic"}],
        "failure_domains":[{"id":f"domain-{i}","kind":"power","member_ids":["cluster"]} for i in range(501)]
    })
    with pytest.raises(ValueError, match="budget"):
        build_domain_index(snap, graph, {})
