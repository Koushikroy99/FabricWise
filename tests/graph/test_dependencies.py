import pytest

from fabricwise.graph import analyze_connectivity, analyze_dependencies
from fabricwise.graph.results import GraphStatus


@pytest.mark.parametrize("query,resource,expected", [
    ("node_gpus", "node-0", "gpu-0-0"), ("gpu_nics", "gpu-0-0", "nic-0-0"),
    ("nic_ports", "nic-0-0", "nic-0-0-p-0"), ("nic_switches", "nic-0-0", "leaf-0-0"),
    ("switch_dependencies", "leaf-0-0", "node-0"), ("gpu_relationships", "gpu-0-0", "gpu-0-1"),
])
def test_queries(model, stamp, query, resource, expected):
    assert expected in analyze_dependencies(model, query, resource, as_of=stamp).related_resource_ids


def test_resources_links(model, stamp):
    r = analyze_dependencies(model, "resources_links", "nic-0-0", other_id="leaf-0-0", as_of=stamp)
    assert r.relationship_ids == ["access-0-0"]


def test_link_paths(model, stamp):
    c = analyze_connectivity(model, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True)
    r = analyze_dependencies(model, "link_paths", "access-0-0", paths=c.paths, as_of=stamp)
    assert len(r.paths) == 1


def test_job_not_invented(model, stamp):
    assert analyze_dependencies(model, "workload_allocation", "node-0", as_of=stamp).status == GraphStatus.NOT_APPLICABLE
