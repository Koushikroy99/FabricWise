import pytest

from fabricwise.adapters.file_import import load_snapshot
from fabricwise.graph import analyze_connectivity, build_graph
from fabricwise.graph.results import GraphStatus


def test_connected(model, stamp):
    r = analyze_connectivity(model, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True)
    assert r.status == GraphStatus.MODELED_CONNECTED
    assert len(r.paths) == 2
    assert all(len(p.link_ids) == 4 for p in r.paths)


def test_unknown_forwarding(model, stamp):
    r = analyze_connectivity(model, "node-0", "node-1", as_of=stamp)
    assert r.status == GraphStatus.OPERATIONAL_UNKNOWN


def test_direct_cable(model, stamp):
    assert analyze_connectivity(model, "nic-0-0", "leaf-0-0", as_of=stamp).status == GraphStatus.MODELED_CONNECTED


@pytest.mark.parametrize("source", ["absent", "gpu-0-0", "node-1"])
def test_missing_or_overlapping(model, stamp, source):
    assert analyze_connectivity(model, source, "node-1", as_of=stamp).status == GraphStatus.INSUFFICIENT_DATA


def test_disconnected(stamp):
    m = build_graph(load_snapshot("examples/clusters/disconnected_cluster.yaml"))
    assert analyze_connectivity(m, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True).status == GraphStatus.MODELED_DISCONNECTED


def test_path_bounds_and_order(snapshot, stamp):
    a = analyze_connectivity(build_graph(snapshot), "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True, max_paths=1)
    for section in type(snapshot).model_fields:
        records = getattr(snapshot, section)
        if isinstance(records, list):
            records.reverse()
    b = analyze_connectivity(build_graph(snapshot), "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True, max_paths=1)
    assert a == b and a.paths_truncated


def test_time_validation(model, stamp):
    with pytest.raises(ValueError):
        analyze_connectivity(model, "node-0", "node-1", as_of=stamp.replace(tzinfo=None))


def test_large_topology_bounded(stamp):
    from benchmarks.synthetic import topology
    from fabricwise.models.snapshot import InfrastructureSnapshot

    m = build_graph(InfrastructureSnapshot.model_validate(topology(256)))
    r = analyze_connectivity(m, "node-0", "node-255", as_of=stamp, assume_switch_forwarding=True, max_paths=1)
    assert len(r.paths) == 1 and r.paths_truncated
