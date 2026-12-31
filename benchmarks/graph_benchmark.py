"""Laptop-scale synthetic graph timings; run from the repository root.

PYTHONPATH=src:. python -m benchmarks.graph_benchmark
"""

import json
import platform
import tracemalloc
from datetime import UTC, datetime
from time import perf_counter

import networkx as nx

from benchmarks.synthetic import topology
from fabricwise.graph import (
    analyze_connectivity,
    analyze_failure,
    analyze_redundancy,
    build_graph,
)
from fabricwise.models.snapshot import InfrastructureSnapshot


def measure():
    data = {"environment": {"python": platform.python_version(), "networkx": nx.__version__,
                            "platform": platform.platform(), "processor": platform.processor()},
            "method": "Single run per size, prevalidated synthetic snapshot, tracemalloc peak across four operations; not RSS.",
            "results": []}
    stamp = datetime(2026, 12, 31, tzinfo=UTC)
    for count in (8, 64, 256):
        snap = InfrastructureSnapshot.model_validate(topology(count))
        tracemalloc.start()
        start = perf_counter()
        m = build_graph(snap)
        built = perf_counter()
        args = (m, "node-0", f"node-{count-1}")
        opts = dict(as_of=stamp, assume_switch_forwarding=True)
        con = analyze_connectivity(*args, **opts)
        connected = perf_counter()
        red = analyze_redundancy(*args, **opts)
        redundant = perf_counter()
        fail = analyze_failure(m, "switch", "spine-0", args[1], args[2], **opts)
        end = perf_counter()
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        data["results"].append({"gpu_nodes": count, "resources": m.graph.number_of_nodes(),
                                "physical_links": len(snap.network_links), "build_ms": round((built-start)*1000, 3),
                                "connectivity_ms": round((connected-built)*1000, 3),
                                "redundancy_ms": round((redundant-connected)*1000, 3),
                                "failure_ms": round((end-redundant)*1000, 3),
                                "peak_traced_mib": round(peak/2**20, 3), "connectivity": con.status,
                                "independent_paths": red.independent_path_count,
                                "after_failure_paths": fail.redundancy_after.independent_path_count})
    return data


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
