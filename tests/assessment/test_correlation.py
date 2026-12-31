from datetime import timedelta

import pytest

from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot


def test_same_gpu_set(assets, run, findings):
    _,_,_,a = assets
    f = findings(run())
    assert f["compute.installed"].status == f["compute.memory_capacity"].status == "PASS"
    assert f["compute.installed"].resource_ids == f["compute.memory_capacity"].resource_ids == a.gpu_ids
    assert f["cross.gpu_nic"].status == "PASS"


@pytest.mark.parametrize("memory,expected", [(0,"FAIL"),(None,"UNKNOWN")])
def test_memory(assets, run, findings, memory, expected):
    assets[0].gpus[0].memory_bytes = memory
    f = findings(run())
    assert f["compute.installed"].status == "PASS"
    assert f["compute.memory_capacity"].status == expected


def test_missing_availability(assets, run, findings):
    records = assets[2]
    records[:] = [r for r in records if r.attribute != "gpu_allocatable"]
    f = findings(run())
    assert f["cross.selected_gpu_availability"].status == "UNKNOWN"


def test_surplus_unavailable(assets, run, findings):
    _,p,records,_ = assets
    p.workload.compute.required_gpu_count = 2
    next(r for r in records if r.attribute=="gpu_allocatable").value = "UNAVAILABLE"
    f = findings(run())
    assert f["compute.allocatable"].status == "PASS"
    assert f["cross.selected_gpu_availability"].status == "FAIL"


def test_missing_gpu_nic(assets, run, findings):
    s,_,_,_ = assets
    s.topology_connections = [e for e in s.topology_connections if e.id != "pcie-0-0"]
    assert findings(run())["cross.gpu_nic"].status == "UNKNOWN"


def test_cross_node_pcie(assets):
    s,_,_,_ = assets
    raw = s.model_dump()
    next(e for e in raw["topology_connections"] if e["id"]=="pcie-0-0")["target_id"] = "nic-1-0"
    with pytest.raises(ValueError, match="same node"):
        InfrastructureSnapshot.model_validate(raw)


def test_disconnected_selected_nics(assets, run, findings):
    s,_,_,a = assets
    a.nic_ids = ["nic-0-0", "nic-1-0"]
    # Remove former coverage before the cable because assignment validates references.
    s.failure_domain_coverage.remove("access-0-0")
    s.network_links = [link for link in s.network_links if link.id != "access-0-0"]
    f = findings(run())
    assert f["network.modeled_connectivity"].status == "FAIL"


def test_one_rail_cannot_use_unselected_nic(assets, run, findings):
    _,_,_,a = assets
    a.nic_ids = ["nic-0-0", "nic-1-0"]
    result = run()
    assert findings(result)["network.redundancy"].status == "FAIL"
    assert all("nic-0-1" not in p.adapter_ids for r in result.policy_result.connectivity for p in r.paths)


def test_missing_domain_data(assets, run, findings):
    s,p,_,_ = assets
    s.failure_domain_coverage = []
    p.workload.network.path_diversity = "failure_domain"
    assert findings(run())["network.redundancy"].status == "UNKNOWN"


@pytest.mark.parametrize("mode", ["slow","stale","conflict"])
def test_path_port_evidence(assets, run, findings, mode):
    _,_,records,_ = assets
    r = next(r for r in records if r.attribute=="negotiated_link_speed" and r.resource_id=="spine-0-p-0")
    if mode == "slow":
        r.value=100
    elif mode=="stale":
        r.observed_at -= timedelta(hours=1)
        r.collected_at -= timedelta(hours=1)
    else:
        records.append(Evidence.model_validate({**r.model_dump(), "id":"conflicting", "value":100}))
    f = findings(run())
    assert f["network.speed"].status == ("FAIL" if mode=="slow" else "UNKNOWN")
    assert r.id in f["network.speed"].evidence_ids


def test_down_is_not_operational_pass(assets, run, findings):
    for r in assets[2]:
        if r.attribute=="link_operational_status" and r.resource_id.startswith("access-0-"):
            r.value="DOWN"
    f = findings(run())
    assert f["network.modeled_connectivity"].status == "PASS"
    assert f["network.operational_connectivity"].status == "FAIL"


def test_unknown_fabric_no_false_disconnection(assets, run, findings):
    a=assets[3]
    a.fabric_ids=[]
    f=findings(run())
    assert f["cross.fabric_membership"].status == "UNKNOWN"
    assert f["network.modeled_connectivity"].status == "UNKNOWN"


def test_partial_down_is_advisory(assets,run,findings):
    next(r for r in assets[2] if r.attribute=="link_operational_status" and r.resource_id=="access-0-0").value="DOWN"
    f=findings(run())
    assert f["cross.observed_link_down"].status=="WARNING"
    assert f["network.operational_connectivity"].status=="UNKNOWN"


def test_wrong_selected_fabric(assets,run,findings):
    from fabricwise.models.network import NetworkFabric

    assets[0].fabrics.append(NetworkFabric(id="other-fabric",technology="ethernet"))
    assets[3].fabric_ids=["other-fabric"]
    assert findings(run())["cross.fabric_membership"].status=="FAIL"


def test_uncertain_fabric_coverage(assets,run,findings):
    s,_,_,a=assets
    # Explicitly remove both endpoint and cable declarations for an access link.
    a.nic_ids=["nic-0-0","nic-1-0"]
    link=next(x for x in s.network_links if x.id=="access-0-0")
    for p in s.network_ports:
        if p.id in (link.endpoint_a,link.endpoint_b):
            p.fabric_id=None
    next(sw for sw in s.switches if sw.id=="leaf-0-0").fabric_id=None
    link.fabric_id=None
    assert findings(run())["network.modeled_connectivity"].status=="UNKNOWN"


def test_contradictory_physical_memory(assets, run, findings, stamp):
    _, policy, records, _ = assets
    from fabricwise.models.workload import EvidenceRequirement

    policy.workload.evidence_requirements["gpu_memory_capacity"] = EvidenceRequirement(required_type="observed")
    for i in range(2):
        for j in range(2):
            records.append(Evidence(id=f"capacity-{i}-{j}", resource_id=f"gpu-{i}-{j}",
                                    attribute="gpu_memory_capacity", value=96, unit="GiB",
                                    evidence_type="observed", source_id="synthetic", observed_at=stamp,
                                    collected_at=stamp))
    assert findings(run())["cross.memory_consistency"].status == "UNKNOWN"
