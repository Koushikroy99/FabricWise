"""Inventory and independently observed availability checks."""
from fabricwise.checks import combine, finding
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import Classification


def capacity(ctx):
    required = ctx.policy.workload.compute.required_gpu_count
    ids = ctx.selected["gpus"]
    invalid = ctx.invalid["gpus"]
    status = S.UNKNOWN if invalid else S.PASS if len(ids) >= required else S.FAIL
    result = [finding(ctx, "FW-COMP-001", "compute.installed", status,
                      f"Documented eligible GPUs: {len(ids)}; required: {required}; unresolved scope: {list(invalid)}.",
                      resources=ids + invalid, limitations=["Inventory count is not an allocation or live availability."])]
    if required == 0:
        return result
    values = [ctx.value(i, "gpu_allocatable", observed=True) for i in ids]
    available = values.count("AVAILABLE")
    unknown = values.count(None)
    status = S.UNKNOWN if invalid else S.PASS if available >= required else (
        S.FAIL if available + unknown < required else S.UNKNOWN)
    result.append(finding(ctx, "FW-COMP-001", "compute.allocatable", status,
                          f"Observed allocatable: {available}; availability unknown: {unknown}; required: {required}.",
                          resources=ids + invalid, evidence=ctx.evidence_ids(ids, "gpu_allocatable"),
                          limitations=["Availability observations are not reservations or scheduler guarantees."]))
    return result


def memory(ctx):
    minimum = ctx.policy.workload.compute.min_gpu_memory_bytes
    if minimum is None:
        return []
    ids = ctx.selected["gpus"]
    invalid = ctx.invalid["gpus"]
    inventory = {g.id: g.memory_bytes for g in ctx.snapshot.gpus}
    results = []
    for req, attr, values, default in (
        ("compute.memory_capacity", "gpu_memory_capacity", {
            i: ctx.value(i, "gpu_memory_capacity") if "gpu_memory_capacity" in ctx.requirements else inventory[i]
            for i in ids}, Classification.MANDATORY),
        ("compute.memory_available", "gpu_memory_available", {
            i: ctx.value(i, "gpu_memory_available", observed=True) for i in ids}, Classification.ADVISORY),
    ):
        statuses = [S.UNKNOWN if v is None else S.PASS if v >= minimum else S.FAIL for v in values.values()]
        if invalid:
            statuses.append(S.UNKNOWN)
        results.append(finding(ctx, "FW-COMP-002", req, combine(statuses),
                               f"Minimum {minimum} bytes per eligible GPU; values: {values}; unresolved: {list(invalid)}.",
                               resources=ids + invalid, evidence=ctx.evidence_ids(ids, attr), default=default,
                               limitations=["All selected GPUs are checked; no allocation or free-memory inference."]))
    return results
