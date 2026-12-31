"""Measure actual M5 phases on synthetic environments; not hardware performance."""
import json
import platform
import tracemalloc
from datetime import UTC, datetime
from time import perf_counter

import networkx

from benchmarks.synthetic import topology
from fabricwise.adapters.file_import import load_policy
from fabricwise.assessment import CandidateAllocation, RiskPolicy
from fabricwise.assessment.engine import (
    correlate_assessment,
    finish_assessment,
    prepare_assessment,
)
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.policies import evaluate_context


def measure():
    stamp = datetime(2026,12,31,tzinfo=UTC)
    output = {"environment":{"python":platform.python_version(),"platform":platform.platform(),"networkx":networkx.__version__},
              "method":"Single run per size, prebuilt synthetic snapshot and evidence, four-GPU two-node candidate within full inventory, 6 hypothetical failure probes, tracemalloc peak Python allocations (not RSS). Preparation includes shared evidence/graph work.",
              "results":[]}
    for count in (8,64,256):
        raw=topology(count)
        for g in raw["gpus"]:
            g["memory_bytes"]=80*2**30
        for nic in raw["network_adapters"]:
            nic["rdma_capable"]=True
        raw["fabrics"][0]["qos_profile_id"]="synthetic-qos"
        raw["qos_profiles"]=[{"id":"synthetic-qos","name":"Synthetic","roce_mode":"lossless",
                             "traffic_classes":[{"id":"synthetic-tc","dscp_values":[26],"pfc_enabled":True,"ecn_enabled":True}]}]
        snapshot=InfrastructureSnapshot.model_validate(raw)
        policy=load_policy("examples/policies/strict_roce_training.yaml")
        allocation=CandidateAllocation(id=f"benchmark-{count}",workload_id=policy.workload.id,node_ids=["node-0","node-1"],
                       gpu_ids=[g.id for g in snapshot.gpus if g.node_id in ("node-0","node-1")],
                       nic_ids=[g.id for g in snapshot.network_adapters if g.node_id in ("node-0","node-1")],
                       fabric_ids=["fabric"],endpoints=[{"source":"node-0","destination":"node-1"}])
        records=[]
        def add(resource,attr,value,unit=None):
            records.append(Evidence(id=f"synthetic-{len(records)}",resource_id=resource,attribute=attr,value=value,unit=unit,
                                    evidence_type="observed",source_id="synthetic",observed_at=stamp,collected_at=stamp))
        for g in snapshot.gpus:
            add(g.id,"gpu_allocatable","AVAILABLE")
            add(g.id,"gpu_memory_available",64,"GiB")
        for p in snapshot.network_ports:
            add(p.id,"negotiated_link_speed",200,"Gbps")
        for link in snapshot.network_links:
            add(link.id,"link_operational_status","UP")
        tracemalloc.start()
        start=perf_counter()
        prepared=prepare_assessment(snapshot,policy,records,allocation,as_of=stamp,risk_policy=RiskPolicy(max_failure_probes=6))
        t1=perf_counter()
        policy_result=evaluate_context(prepared.context)
        t2=perf_counter()
        correlation=correlate_assessment(prepared)
        t3=perf_counter()
        result=finish_assessment(prepared,policy_result,correlation)
        t4=perf_counter()
        _,peak=tracemalloc.get_traced_memory()
        tracemalloc.stop()
        output["results"].append({"gpu_nodes":count,"inventory_gpus":len(snapshot.gpus),"candidate_gpus":len(allocation.gpu_ids),
                                  "records":len(records),"failure_probes":len(result.failure_impacts),
                                  "preparation_ms":round((t1-start)*1000,3),"policy_ms":round((t2-t1)*1000,3),
                                  "correlation_ms":round((t3-t2)*1000,3),"summary_ms":round((t4-t3)*1000,3),
                                  "total_ms":round((t4-start)*1000,3),"peak_traced_mib":round(peak/2**20,3),
                                  "readiness":result.overall_readiness.value})
    return output


if __name__=="__main__":
    print(json.dumps(measure(),indent=2))
