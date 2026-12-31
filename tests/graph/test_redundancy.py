import pytest

from fabricwise.adapters.file_import import load_snapshot
from fabricwise.graph import analyze_redundancy, build_graph
from fabricwise.graph.results import RedundancyStatus
from fabricwise.models.snapshot import InfrastructureSnapshot


@pytest.mark.parametrize("diversity", ["link", "switch", "failure_domain"])
def test_independent(model, stamp, diversity):
    r = analyze_redundancy(model, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True, path_diversity=diversity)
    assert r.independent_path_count == 2
    assert r.status == RedundancyStatus.MODELED_DIVERSITY_MET
    assert not set(r.paths[0].link_ids) & set(r.paths[1].link_ids)


def test_single_path(stamp):
    m = build_graph(load_snapshot("examples/clusters/two_node_roce.yaml"))
    r = analyze_redundancy(m, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True)
    assert r.count_is_exact and r.independent_path_count == 1
    assert r.status == RedundancyStatus.MODELED_DIVERSITY_NOT_MET


def test_shared_switch(snapshot, stamp):
    raw = snapshot.model_dump()
    for p in raw["network_ports"]:
        if p["owner_id"] == "leaf-1-0":
            p["owner_id"] = "leaf-0-0"
            p["port_number"] += "-parallel"
    m = build_graph(InfrastructureSnapshot.model_validate(raw))
    kwargs = dict(as_of=stamp, assume_switch_forwarding=True)
    assert analyze_redundancy(m, "node-0", "node-1", **kwargs).independent_path_count == 2
    assert analyze_redundancy(m, "node-0", "node-1", path_diversity="switch", **kwargs).independent_path_count == 1


def test_unknown_forwarding(model, stamp):
    assert analyze_redundancy(model, "node-0", "node-1", as_of=stamp).status == RedundancyStatus.INSUFFICIENT_DATA


def test_parallel_physical_links(snapshot, stamp):
    raw = snapshot.model_dump()
    for p in raw["network_ports"]:
        if p["owner_id"] == "spine-1":
            p["owner_id"] = "spine-0"
            p["port_number"] += "-parallel"
    for p in raw["network_ports"]:
        if p["owner_id"].startswith("leaf-1-"):
            p["owner_id"] = p["owner_id"].replace("leaf-1-", "leaf-0-")
            p["port_number"] += "-parallel"
    m = build_graph(InfrastructureSnapshot.model_validate(raw))
    r = analyze_redundancy(m, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True)
    assert r.independent_path_count == 2


def test_existing_policy_mapping(model, stamp):
    from fabricwise.graph import analyze_policy_redundancy
    from fabricwise.models.workload import NetworkRequirements

    req = NetworkRequirements(min_independent_paths=2, path_diversity="switch")
    assert analyze_policy_redundancy(model, "node-0", "node-1", req, as_of=stamp,
                                     assume_switch_forwarding=True).independent_path_count == 2
    with pytest.raises(ValueError):
        analyze_policy_redundancy(model, "node-0", "node-1", NetworkRequirements(), as_of=stamp)
