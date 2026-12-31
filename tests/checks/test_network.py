import pytest

from fabricwise.adapters.file_import import load_snapshot


@pytest.mark.parametrize("case,expected", [("fresh", "PASS"), ("slow", "FAIL"), ("stale", "UNKNOWN"),
                                          ("conflict", "UNKNOWN"), ("configured", "UNKNOWN"), ("declared", "UNKNOWN")])
def test_speed(policy_data, make_policy_evidence, run_policy, case, expected):
    w = policy_data["workload"]
    w["network"]["min_link_speed_bps"] = 200_000_000_000
    w["evidence_requirements"] = {"negotiated_link_speed": {"required_type": "observed", "max_age_seconds": 60}}
    records = [make_policy_evidence("configured_link_speed" if case == "configured" else "negotiated_link_speed",
                                    100 if case == "slow" else 200, unit="Gbps", delta=61 if case == "stale" else 0,
                                    kind="declared" if case == "declared" else "observed")]
    if case == "conflict":
        records.append(make_policy_evidence("negotiated_link_speed", 100, unit="Gbps", id="e2"))
    f, _ = run_policy(records)
    assert f["network.speed"].status == expected


def endpoints(policy_data, assume=True):
    policy_data["workload"]["scope"].update(endpoints=[{"source": "node-0", "destination": "node-1"}],
                                          assume_switch_forwarding=assume)


def test_connected_modeled(policy_data, run_policy):
    endpoints(policy_data)
    f, _ = run_policy()
    assert f["network.modeled_connectivity"].status == "PASS"
    assert f["network.operational_connectivity"].status == "UNKNOWN"
    assert f["network.modeled_connectivity"].assumptions


def test_forwarding_unknown(policy_data, run_policy):
    endpoints(policy_data, False)
    assert run_policy()[0]["network.modeled_connectivity"].status == "UNKNOWN"


def test_disconnected(policy_data, run_policy):
    endpoints(policy_data)
    s = load_snapshot("examples/clusters/disconnected_cluster.yaml")
    f, _ = run_policy(snapshot=s)
    assert f["network.modeled_connectivity"].status == "FAIL"
    assert f["network.operational_connectivity"].status == "UNKNOWN"


def test_missing_endpoint(policy_data, run_policy):
    endpoints(policy_data)
    policy_data["workload"]["scope"]["endpoints"][0]["destination"] = "missing"
    assert run_policy()[0]["network.modeled_connectivity"].status == "UNKNOWN"


def test_observed_down(policy_data, make_policy_evidence, run_policy):
    endpoints(policy_data)
    policy_data["workload"]["evidence_requirements"] = {"link_operational_status": {"required_type": "observed", "max_age_seconds": 60}}
    records = [make_policy_evidence("link_operational_status", "DOWN", id=f"d{i}", resource=f"access-0-{i}")
               for i in range(2)]
    f, r = run_policy(records)
    assert f["network.modeled_connectivity"].status == "PASS"
    assert f["network.operational_connectivity"].status == "FAIL"
    assert r.graph_evidence_report is not None
    assert {"d0", "d1"} <= set(f["network.operational_connectivity"].evidence_ids)


@pytest.mark.parametrize("kind", ["link", "switch", "failure_domain"])
def test_redundancy(policy_data, run_policy, kind):
    endpoints(policy_data)
    policy_data["workload"]["network"].update(min_independent_paths=2, path_diversity=kind)
    f, r = run_policy()
    assert f["network.redundancy"].status == "PASS"
    assert r.redundancy[0].independent_path_count >= 2


def test_exact_deficit(policy_data, run_policy):
    endpoints(policy_data)
    policy_data["workload"]["network"].update(min_independent_paths=2, path_diversity="switch")
    f, r = run_policy(snapshot=load_snapshot("examples/clusters/two_node_roce.yaml"))
    assert r.redundancy[0].count_is_exact
    assert f["network.redundancy"].status == "FAIL"


def test_missing_domains(policy_snapshot, policy_data, run_policy):
    endpoints(policy_data)
    policy_data["workload"]["network"].update(min_independent_paths=2, path_diversity="failure_domain")
    policy_snapshot.failure_domain_coverage = []
    f, r = run_policy()
    assert not r.redundancy[0].count_is_exact
    assert f["network.redundancy"].status == "UNKNOWN"


def test_lower_bound(policy_snapshot, policy_data, run_policy):
    endpoints(policy_data)
    policy_data["workload"]["network"].update(min_independent_paths=2, path_diversity="failure_domain")
    policy_snapshot.failure_domain_coverage = [i for i in policy_snapshot.failure_domain_coverage if i != "access-0-1"]
    f, r = run_policy()
    assert r.redundancy[0].independent_path_count == 1
    assert not r.redundancy[0].count_is_exact
    assert f["network.redundancy"].status == "UNKNOWN"


def test_unsupported_diversity(policy_data, run_policy):
    endpoints(policy_data)
    policy_data["workload"]["network"].update(min_independent_paths=2, path_diversity="node")
    assert run_policy()[0]["network.redundancy"].status == "UNKNOWN"


def test_fabric_and_rdma(policy_data, policy_snapshot, run_policy):
    policy_data["workload"]["network"].update(allowed_fabrics=["ethernet"], required_rdma_protocols=["roce_v2"], rdma_required=True)
    policy_snapshot.network_adapters[0].rdma_capable = True
    f, _ = run_policy()
    assert f["network.fabric"].status == f["network.rdma_protocol"].status == f["network.rdma_capability"].status == "PASS"


def test_rdma_none_is_not_capable(policy_data, policy_snapshot, run_policy):
    policy_data["workload"]["network"]["rdma_required"] = True
    policy_snapshot.fabrics[0].rdma_protocol = "none"
    f, _ = run_policy()
    assert f["network.rdma_protocol"].status == "FAIL"
