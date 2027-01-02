"""Opt-in GPU, PCIe and explicit test-result threshold checks."""
from decimal import Decimal

from fabricwise.checks import combine, finding
from fabricwise.models.enums import EvidenceType
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import EvidenceRequirement, WorkloadProfile

# attribute: (policy field, comparison, inventory scope, exact measurement method)
METRICS = {
    "gpu_temperature_c": ("max_temperature_c", "max", "gpus", "nvidia_smi"),
    "gpu_uncorrectable_ecc_total": ("max_uncorrectable_ecc_total", "max", "gpus", "nvidia_smi"),
    "gpu_xid_events": ("max_xid_events", "max", "gpus", "driver_log_window"),
    "gpu_pcie_link_width": ("min_pcie_link_width", "min", "gpus", "linux_pci_sysfs"),
    "nic_pcie_link_width": ("min_nic_pcie_link_width", "min", "network_adapters", "linux_pci_sysfs"),
    "gpu_pcie_link_speed": ("min_pcie_link_speed_gtps", "min", "gpus", "linux_pci_sysfs"),
    "nic_pcie_link_speed": ("min_nic_pcie_link_speed_gtps", "min", "network_adapters", "linux_pci_sysfs"),
    "rdma_test_bandwidth": ("min_rdma_bandwidth_bps", "min", "nodes", "rdma_bandwidth_test"),
    "nccl_allreduce_bus_bandwidth": ("min_nccl_bus_bandwidth_bps", "min", "nodes", "nccl_allreduce_test"),
}
QUAL_IDS = tuple("qualification." + key for key in METRICS)


def evidence_requirements(workload: WorkloadProfile) -> dict[str, EvidenceRequirement]:
    q = workload.qualification
    if q is None:
        return {}
    return {
        attr: EvidenceRequirement(
            required_type=EvidenceType.TESTED if section == "nodes" else EvidenceType.OBSERVED,
            max_age_seconds=q.max_age_seconds, measurement_method=method,
            measurement_scope=q.test_scope if section == "nodes" else (
                "host-device-log-window" if attr == "gpu_xid_events" else "host-device"),
        )
        for attr, (field, _, section, method) in METRICS.items() if getattr(q, field) is not None
    }


def evaluate(ctx):
    q = ctx.policy.workload.qualification
    if q is None:
        return []
    out = []
    for attr, (field, direction, section, _) in METRICS.items():
        target = getattr(q, field)
        if target is None:
            continue
        ids = ctx.selected[section] + ctx.invalid[section]
        values = {rid: ctx.value(rid, attr) for rid in ids}
        states = []
        for value in values.values():
            if not isinstance(value, Decimal):
                states.append(S.UNKNOWN)
            else:
                meets = value <= target if direction == "max" else value >= target
                states.append(S.PASS if meets else S.FAIL)
        out.append(finding(ctx, "FW-QUAL-001", "qualification." + attr, combine(states),
                           f"Explicit {direction} threshold={target}; applicable values={values}.",
                           resources=ids, evidence=ctx.evidence_ids(ids, attr),
                           limitations=["Point-in-time imported or locally observed evidence, not a hardware certification.",
                                        "Test results apply only to the declared workload/candidate and measurement context."]))
    return out
