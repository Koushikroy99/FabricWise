"""Actual single-run synthetic policy timings (preparation included in total)."""
import json
import platform
import tracemalloc
from dataclasses import replace
from datetime import UTC, datetime
from time import perf_counter

import networkx

from benchmarks.synthetic import topology
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import WorkloadPolicy
from fabricwise.policies import build_context, evaluate_context
from fabricwise.policies.registry import RuleRegistry, default_registry


def measure():
    stamp = datetime(2026, 12, 31, tzinfo=UTC)
    output = {"environment": {"python": platform.python_version(), "platform": platform.platform(),
                             "networkx": networkx.__version__},
              "method": "Single run per size, prevalidated synthetic inputs; total includes context/graph/evidence prep and summary. Peak tracemalloc Python allocations, not RSS.",
              "results": []}
    for count in (8, 64, 256):
        raw = topology(count)
        for g in raw["gpus"]:
            g["memory_bytes"] = 80 * 2**30
        for a in raw["network_adapters"]:
            a["rdma_capable"] = True
        raw["fabrics"][0]["qos_profile_id"] = "qos"
        raw["qos_profiles"] = [{"id": "qos", "name": "synthetic", "roce_mode": "lossless",
                                "traffic_classes": [{"id": "tc", "dscp_values": [26], "pfc_enabled": True}]}]
        snapshot = InfrastructureSnapshot.model_validate(raw)
        ports = ["nic-0-0-p-0", f"nic-{count-1}-0-p-0"]
        links = ["access-0-0", f"access-{count-1}-0"]
        policy = WorkloadPolicy.model_validate({"schema_version": "0.2", "workload": {
            "id": "benchmark", "type": "synthetic", "name": "Synthetic benchmark",
            "compute": {"required_gpu_count": count*2, "min_gpu_memory_bytes": 64*2**30},
            "network": {"rdma_required": True, "allowed_fabrics": ["ethernet"], "required_rdma_protocols": ["roce_v2"],
                        "min_link_speed_bps": 200_000_000_000, "min_independent_paths": 2, "path_diversity": "link",
                        "qos": {"roce_mode": "lossless", "traffic_classes": [{"dscp_values": [26], "pfc_enabled": True}]}},
            "scope": {"port_ids": ports, "link_ids": links, "adapter_ids": ["nic-0-0", f"nic-{count-1}-0"],
                      "fabric_ids": ["fabric"], "endpoints": [{"source": "node-0", "destination": f"node-{count-1}"}],
                      "assume_switch_forwarding": True},
            "evidence_requirements": {a: {"required_type": "observed", "max_age_seconds": 60}
                                      for a in ("gpu_allocatable", "gpu_memory_available", "negotiated_link_speed", "link_operational_status")}}})
        records = []
        def add(resource, attribute, value, unit=None):
            records.append(Evidence(id=f"e{len(records)}", resource_id=resource, attribute=attribute,
                                    value=value, unit=unit, evidence_type="observed", source_id="synthetic",
                                    observed_at=stamp, collected_at=stamp))
        for gpu in snapshot.gpus:
            add(gpu.id, "gpu_allocatable", "AVAILABLE")
            add(gpu.id, "gpu_memory_available", 64, "GiB")
        for port in ports:
            add(port, "negotiated_link_speed", 200, "Gbps")
        for link in links:
            add(link, "link_operational_status", "UP")
        timings = {}
        def wrap(rule):
            def timed(ctx):
                start = perf_counter()
                result = rule.evaluate(ctx)
                timings[rule.id] = round((perf_counter()-start)*1000, 3)
                return result
            return replace(rule, evaluate=timed)
        registry = RuleRegistry([wrap(r) for r in default_registry().rules])
        tracemalloc.start()
        start = perf_counter()
        ctx = build_context(snapshot, policy, records, as_of=stamp)
        prepared = perf_counter()
        result = evaluate_context(ctx, registry)
        end = perf_counter()
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        output["results"].append({"gpu_nodes": count, "gpu_count": len(snapshot.gpus), "evidence_records": len(records),
                                  "rules": len(timings), "findings": len(result.findings),
                                  "context_ms": round((prepared-start)*1000, 3), "total_ms": round((end-start)*1000, 3),
                                  "rule_ms": timings, "peak_traced_mib": round(peak/2**20, 3),
                                  "summary_counts": result.summary_counts})
    return output


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
