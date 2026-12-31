import pytest

from fabricwise.adapters.file_import import load_snapshot
from fabricwise.graph import analyze_failure, analyze_redundancy, build_graph
from fabricwise.graph.results import RedundancyStatus


@pytest.mark.parametrize("failure_type,resource", [
    ("link", "access-0-0"), ("nic", "nic-0-0"), ("switch", "leaf-0-0"), ("switch", "spine-0"),
    ("failure_domain", "domain-spine-0"),
])
def test_failure(model, stamp, failure_type, resource):
    r = analyze_failure(model, failure_type, resource, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True)
    assert r.redundancy_before.independent_path_count == 2
    assert r.redundancy_after.independent_path_count == 1
    assert r.lost_paths and r.remaining_paths
    assert r.affected_endpoint_ids == ["node-0", "node-1"]
    assert model.graph.has_node("spine-0")


@pytest.mark.parametrize("domain", ["shared-rack", "shared-power"])
def test_shared_domain(stamp, domain):
    s = load_snapshot("examples/clusters/shared_failure_domain.yaml")
    s.failure_domains = [d for d in s.failure_domains if not d.id.startswith("shared-") or d.id == domain]
    r = analyze_redundancy(build_graph(s), "node-0", "node-1", as_of=stamp,
                           assume_switch_forwarding=True, path_diversity="failure_domain")
    assert r.count_is_exact and r.independent_path_count == 1


def test_missing_coverage(snapshot, stamp):
    snapshot.failure_domain_coverage = []
    r = analyze_redundancy(build_graph(snapshot), "node-0", "node-1", as_of=stamp,
                           assume_switch_forwarding=True, path_diversity="failure_domain")
    assert r.status == RedundancyStatus.INSUFFICIENT_DATA


def test_bounded_domain_search(model, stamp):
    r = analyze_redundancy(model, "node-0", "node-1", as_of=stamp, assume_switch_forwarding=True,
                           path_diversity="failure_domain", max_candidates=1)
    assert r.status == RedundancyStatus.INSUFFICIENT_DATA and not r.count_is_exact
