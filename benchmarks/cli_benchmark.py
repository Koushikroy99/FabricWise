"""Repeated offline CLI timings on synthetic inventories, not hardware benchmarks."""
import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import networkx

from benchmarks.synthetic import topology
from fabricwise.adapters.file_import import load_policy
from fabricwise.assessment import CandidateAllocation, RiskPolicy
from fabricwise.commands.actions import execute_request
from fabricwise.commands.inputs import assessment_inputs
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.reports import render


def synthetic_request(count):
    stamp = datetime(2026, 12, 31, tzinfo=UTC)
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

    return {"synthetic": True, "snapshot": snapshot.model_dump(mode="json"),
            "policy": policy.model_dump(mode="json"), "evidence": [r.model_dump(mode="json") for r in records],
            "allocation": allocation.model_dump(mode="json"), "as_of": stamp.isoformat(),
            "risk_policy": RiskPolicy(max_failure_probes=6).model_dump(mode="json")}


def stats(samples):
    return {"median": round(statistics.median(samples), 3), "min": round(min(samples), 3), "max": round(max(samples), 3)}


def measure(repetitions=3):
    result = {"environment": {"python": platform.python_version(), "platform": platform.platform(),
                              "networkx": networkx.__version__},
              "repetitions": repetitions,
              "method": "Traced in-process input/assessment/report phases; separate untraced subprocess wall time includes Python startup, argument parsing and JSON stdout. Peak traced Python allocations, not RSS. Four selected GPUs on two nodes; full inventory, six hypothetical probes.",
              "results": []}
    with tempfile.TemporaryDirectory() as directory:
        for count in (8, 64, 256):
            raw = synthetic_request(count)
            path = Path(directory) / f"request-{count}.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            args = argparse.Namespace(request=path, cluster=None, evidence=None, policy=None, allocation=None, as_of=None)
            samples = {key: [] for key in ("input_ms", "assessment_ms", "serialization_ms", "traced_total_ms", "peak_traced_mib", "cli_wall_ms")}
            for _ in range(repetitions):
                tracemalloc.start()
                t0 = perf_counter()
                req, _ = assessment_inputs(args)
                t1 = perf_counter()
                report = execute_request(req)
                t2 = perf_counter()
                content = render(report, "json")
                t3 = perf_counter()
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                times = [(t1-t0)*1000, (t2-t1)*1000, (t3-t2)*1000, (t3-t0)*1000, peak/2**20]
                for key, val in zip(list(samples)[:5], times, strict=True):
                    samples[key].append(val)
                t0 = perf_counter()
                proc = subprocess.run([sys.executable, "-m", "fabricwise.cli", "assess", "--request", str(path), "--format", "json"],
                                      env={**os.environ, "PYTHONPATH": str(Path("src").resolve())}, capture_output=True, check=False)
                samples["cli_wall_ms"].append((perf_counter()-t0)*1000)
                assert proc.returncode == 2 and json.loads(proc.stdout) == json.loads(content)
            result["results"].append({"gpu_nodes": count, "input_bytes": path.stat().st_size,
                                      "records": len(raw["evidence"]), "readiness": report.assessment.overall_readiness.value,
                                      **{key: stats(values) for key, values in samples.items()}})
    return result


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
