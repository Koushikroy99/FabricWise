"""Minimal deterministic rule engine; no live hardware assertions."""
from __future__ import annotations


def evaluate(cluster: dict, policy: dict) -> dict:
    if cluster.get("apiVersion") != "fabricwise/v1alpha1":
        raise ValueError("Unsupported or missing cluster apiVersion")
    if not isinstance(cluster.get("nodes"), list):
        raise ValueError("cluster.nodes must be a list")  # noqa: TRY004
    required = policy.get("min_gpus_per_node")
    if not isinstance(required, int) or isinstance(required, bool) or required < 0:
        raise ValueError("policy.min_gpus_per_node must be a nonnegative integer")
    findings = []
    for node in cluster["nodes"]:
        if not isinstance(node, dict) or not isinstance(node.get("id"), str) or not node["id"]:
            raise ValueError("Every node must have a nonempty string id")
        count = node.get("gpu_count")
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            status, reason = "UNKNOWN", "Missing or invalid declared gpu_count"
        elif count < required:
            status, reason = "FAIL", f"Declared {count} GPUs; requires {required}"
        else:
            status, reason = "PASS", f"Declared {count} GPUs; requires {required}"
        findings.append({"rule_id": "FW-COMPUTE-001", "resource": node["id"], "status": status,
                         "reason": reason, "evidence_type": "declared_snapshot"})
    if not findings:
        findings.append({"rule_id": "FW-COMPUTE-001", "resource": "cluster", "status": "UNKNOWN",
                         "reason": "No nodes supplied", "evidence_type": "declared_snapshot"})
    order = {"PASS": 0, "WARN": 1, "UNKNOWN": 2, "FAIL": 3}
    overall = max((f["status"] for f in findings), key=lambda s: order[s])
    return {"schema_version": "fabricwise/report/v1alpha1", "overall": overall,
            "limitations": ["Snapshot assertions only; live GPU or network health not tested"],
            "findings": findings}
