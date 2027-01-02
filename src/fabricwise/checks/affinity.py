"""Optional candidate-scoped NUMA locality assessment; no performance inference."""

from decimal import Decimal

from fabricwise.checks import combine, finding
from fabricwise.models.enums import EvidenceType
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import EvidenceRequirement, NetworkRequirements

ATTRIBUTE = "device_numa_node"
REQUIREMENT = "network.affinity.same_numa"


def evidence_requirements(network: NetworkRequirements) -> dict[str, EvidenceRequirement]:
    if network.affinity is None:
        return {}
    return {ATTRIBUTE: EvidenceRequirement(required_type=EvidenceType.OBSERVED,
                                           max_age_seconds=network.affinity.max_age_seconds,
                                           measurement_method=network.affinity.measurement_method,
                                           measurement_scope="host-device")}


def evaluate(ctx):
    if ctx.policy.workload.network.affinity is None:
        return []
    gpu_ids = set(ctx.selected["gpus"])
    nic_ids = set(ctx.selected["network_adapters"])
    owners = {r.id: r.node_id for r in (*ctx.snapshot.gpus, *ctx.snapshot.network_adapters)}
    pairs: set[tuple[str, str]] = set()
    edges: set[str] = set()
    declared: dict[str, set[int | None]] = {}
    cpu = {r.id: r for r in ctx.snapshot.cpus}
    devices = gpu_ids | nic_ids
    for edge in ctx.snapshot.topology_connections:
        left, right = edge.source_id, edge.target_id
        if edge.connection_type.value == "pcie":
            if left in nic_ids and right in gpu_ids:
                left, right = right, left
            if left in gpu_ids and right in nic_ids:
                pairs.add((left, right))
                edges.add(edge.id)
        elif edge.connection_type.value == "numa_affinity":
            if left in cpu:
                left, right = right, left
            if left in devices and right in cpu:
                declared.setdefault(left, set()).add(cpu[right].numa_node)
                edges.add(edge.id)
    values = {r: ctx.value(r, ATTRIBUTE, observed=True) for r in devices}
    outcomes, notes = [], []
    for gpu, nic in sorted(pairs):
        g, n = values[gpu], values[nic]
        # A known conflicting declaration is not silently overridden by a measurement.
        conflict = any(len(declared.get(r, set())) > 1 or
                       (v is not None and any(d is not None and d != v
                                            for d in declared.get(r, set())))
                       for r, v in ((gpu, g), (nic, n)))
        if (owners[gpu] != owners[nic] or conflict or
                not isinstance(g, Decimal) or not isinstance(n, Decimal)):
            status = S.UNKNOWN
        else:
            status = S.PASS if g == n else S.FAIL
        outcomes.append(status)
        notes.append(f"{gpu} (NUMA {g}) / {nic} (NUMA {n}): {status.value}"
                     + (" [declared locality ambiguous or conflicting]" if conflict else ""))
    missing = (gpu_ids - {g for g, _ in pairs}) | (nic_ids - {n for _, n in pairs})
    invalid = set(ctx.invalid["gpus"]) | set(ctx.invalid["network_adapters"])
    if missing or invalid or not pairs:
        outcomes.append(S.UNKNOWN)
        notes.append(f"Unpaired={sorted(missing)}; invalid={sorted(invalid)}; explicit pairs={len(pairs)}")
    return [finding(ctx, "FW-NET-008", REQUIREMENT, combine(outcomes), "; ".join(notes),
                    resources=devices | edges | invalid, evidence=ctx.evidence_ids(devices, ATTRIBUTE),
                    limitations=["Only explicitly declared selected GPU-to-NIC PCIe pairs are compared.",
                                 "NUMA identifiers are host-local. Same NUMA does not prove GPUDirect RDMA, PCIe bandwidth or optimal placement."],
                    recommendation=None if combine(outcomes) == S.PASS else
                    "Inspect explicit GPU/NIC pairing and current host-local NUMA observations; review workload placement.")]
