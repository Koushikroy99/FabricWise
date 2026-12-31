from fabricwise.adapters.file_import import load_snapshot
from fabricwise.assessment import CandidateAllocation, RiskPolicy, assess
from fabricwise.policies import evaluate_policy, load_policy


def test_determinism_and_immutability(assets,run):
    s,p,e,a=assets
    before=(s.model_dump(),p.model_dump(),[r.model_dump() for r in e],a.model_dump())
    one=run()
    assert one.model_dump_json()==run().model_dump_json()
    assert (s.model_dump(),p.model_dump(),[r.model_dump() for r in e],a.model_dump())==before


def test_compatibility(assets,stamp):
    s,p,e,_=assets
    assert evaluate_policy(s,p,e,as_of=stamp).summary_counts=={"PASS":13,"FAIL":0,"WARNING":0,"UNKNOWN":1}


def test_ready_compute_only(assets,stamp):
    _,_,e,_=assets
    s=load_snapshot("examples/clusters/policy_ready_cluster.yaml")
    p=load_policy("examples/policies/single_node_inference.yaml")
    a=CandidateAllocation(id="single",workload_id=p.workload.id,node_ids=["node-0"],gpu_ids=["gpu-0-0","gpu-0-1"],
                          nic_ids=[],fabric_ids=[],endpoints=[])
    result=assess(s,p,e,a,as_of=stamp,risk_policy=RiskPolicy(max_failure_probes=0))
    assert result.overall_readiness=="READY"
    assert not result.policy_result.connectivity


def test_failure_does_not_hide_unknown(assets,run):
    assets[0].gpus[0].memory_bytes=0
    r=run()
    assert r.overall_readiness=="NOT_READY"
    assert "compute.memory_capacity" in r.mandatory_failure_ids
    assert "network.operational_connectivity" in r.mandatory_unknown_ids


def test_no_network_or_hardware_access(assets,stamp,monkeypatch):
    import socket

    def forbidden(*args,**kwargs):
        raise AssertionError("Network attempted")
    monkeypatch.setattr(socket,"create_connection",forbidden)
    monkeypatch.setattr(socket.socket,"connect",forbidden)
    assert assess(*assets,as_of=stamp,risk_policy=RiskPolicy(max_failure_probes=1)).overall_readiness=="INDETERMINATE"


def test_example_loader():
    from pathlib import Path

    from fabricwise.assessment import load_assessment_request

    expected = {"ready_workload": "READY", "insufficient_gpu_memory": "NOT_READY",
                "missing_gpu_nic_relationship": "INDETERMINATE", "degraded_network_link": "NOT_READY",
                "shared_failure_domain": "NOT_READY", "incomplete_evidence": "INDETERMINATE"}
    for name, status in expected.items():
        req = load_assessment_request(Path("examples/assessments") / f"{name}.yaml")
        result = assess(req.snapshot, req.policy, req.evidence, req.allocation, as_of=req.as_of,
                        risk_policy=req.risk_policy)
        assert req.synthetic and result.overall_readiness == status
