import pytest
from pydantic import ValidationError

from fabricwise.graph import build_graph
from fabricwise.models.snapshot import InfrastructureSnapshot


def test_typed_edges(model):
    edges = list(model.graph.edges(data=True))
    assert {d["relationship"] for _, _, d in edges} >= {"ownership", "physical", "accelerator",
                                                        "fabric_membership", "failure_domain_membership"}
    assert model.graph.has_edge("gpu-0-0", "nic-0-0", ("accelerator", "pcie-0-0"))
    assert model.graph.has_edge("gpu-0-0", "gpu-0-1", ("accelerator", "nvlink-0"))
    assert ("port", "nic-0-0-p-0") in model.physical
    assert "node-0" not in model.physical


def test_revalidation(snapshot):
    snapshot.network_links[0].endpoint_a = "missing"
    with pytest.raises(ValidationError):
        build_graph(snapshot)


def test_no_inferred_nvlink(snapshot):
    snapshot.topology_connections = [e for e in snapshot.topology_connections if e.id != "nvlink-0"]
    assert not build_graph(snapshot).graph.has_edge("gpu-0-0", "gpu-0-1")


@pytest.mark.parametrize("field,value", [
    ("failure_domain_coverage", ["missing"]),
    ("failure_domain_coverage", ["node-0", "node-0"]),
    ("failure_domains", [{"id": "domain", "kind": "power", "member_ids": ["missing"]}]),
])
def test_new_schema_validation(snapshot, field, value):
    raw = snapshot.model_dump()
    raw[field] = value
    with pytest.raises(ValidationError):
        InfrastructureSnapshot.model_validate(raw)


def test_fabric_conflict(snapshot):
    raw = snapshot.model_dump()
    raw["fabrics"].append({"id": "other-fabric", "technology": "ethernet"})
    raw["network_ports"][0]["fabric_id"] = "other-fabric"
    with pytest.raises(ValidationError):
        InfrastructureSnapshot.model_validate(raw)


def test_no_mutation(snapshot):
    before = snapshot.model_dump()
    graph = build_graph(snapshot)
    assert snapshot.model_dump() == before
    assert graph.snapshot is not snapshot


def test_numa_is_affinity_not_network(snapshot):
    raw = snapshot.model_dump()
    raw["cpus"] = [{"id": "cpu-0", "node_id": "node-0"}]
    raw["topology_connections"].append({"id": "numa-0", "source_id": "gpu-0-0",
                                         "target_id": "cpu-0", "connection_type": "numa_affinity"})
    m = build_graph(InfrastructureSnapshot.model_validate(raw))
    assert m.graph.has_edge("gpu-0-0", "cpu-0", ("affinity", "numa-0"))
    assert "cpu-0" not in m.physical


def test_distinct_fabric_hubs(snapshot):
    raw = snapshot.model_dump()
    raw["fabrics"].append({"id": "other", "technology": "ethernet"})
    # One physical switch may contain independently scoped ports when no
    # switch-wide fabric is declared. It must not bridge those scopes.
    for s in raw["switches"]:
        s["fabric_id"] = None
    for link in raw["network_links"]:
        if link["id"] == "access-0-0":
            link["fabric_id"] = "other"
            for p in raw["network_ports"]:
                if p["id"] in (link["endpoint_a"], link["endpoint_b"]):
                    p["fabric_id"] = "other"
    m = build_graph(InfrastructureSnapshot.model_validate(raw))
    assert ("switch", "leaf-0-0", "other") in m.physical
    assert ("switch", "leaf-0-0", "fabric") in m.physical
    assert not m.physical.has_edge(("switch", "leaf-0-0", "other"), ("switch", "leaf-0-0", "fabric"))
