import pytest

from fabricwise.assessment import CandidateAllocation, validate_allocation


def test_valid(assets):
    s, p, _, a = assets
    assert validate_allocation(s, a, workload_id=p.workload.id) == a


@pytest.mark.parametrize("field,missing", [("gpu_ids","unknown-gpu"),("nic_ids","unknown-nic"),
                                          ("fabric_ids","unknown-fabric"),("node_ids","unknown-node")])
def test_unknown(assets, field, missing):
    s,p,_,a = assets
    getattr(a, field).append(missing)
    with pytest.raises(ValueError, match="Unknown"):
        validate_allocation(s,a,workload_id=p.workload.id)


def test_duplicate(assets):
    _,_,_,a = assets
    raw = a.model_dump()
    raw["gpu_ids"].append(raw["gpu_ids"][0])
    with pytest.raises(ValueError, match="unique"):
        CandidateAllocation.model_validate(raw)


@pytest.mark.parametrize("kind", ["GPU","NIC"])
def test_unselected_node(assets, kind):
    s,p,_,a = assets
    a.node_ids = ["node-0"]
    if kind == "NIC":
        a.gpu_ids = [g.id for g in s.gpus if g.node_id == "node-0"]
    with pytest.raises(ValueError, match=f"{kind} resources"):
        validate_allocation(s,a,workload_id=p.workload.id)


def test_missing_endpoint(assets):
    s,p,_,a = assets
    a.endpoints[0].destination = "missing"
    with pytest.raises(ValueError, match="endpoint"):
        validate_allocation(s,a,workload_id=p.workload.id)


def test_unselected_nic_endpoint(assets):
    s,p,_,a = assets
    a.nic_ids.remove("nic-0-0")
    a.endpoints[0].source = "nic-0-0"
    with pytest.raises(ValueError, match="endpoint"):
        validate_allocation(s,a,workload_id=p.workload.id)


def test_wrong_workload(assets):
    s,_,_,a = assets
    with pytest.raises(ValueError, match="workload ID"):
        validate_allocation(s,a,workload_id="different")
