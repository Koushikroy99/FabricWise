"""Deterministic, finding-linked investigation guidance, never remediation."""
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import Classification

from .results import Recommendation
from .summary import finding_id

_ACTIONS = {
    "compute.installed": "Review the documented candidate GPU selection and required GPU count.",
    "compute.allocatable": "Collect scheduler allocation evidence for the selected GPUs before approval.",
    "cross.selected_gpu_availability": "Collect scheduler allocation evidence for each proposed GPU.",
    "compute.memory_capacity": "Verify physical memory capacity for each selected GPU; revise the proposed selection if needed.",
    "compute.memory_available": "Collect current available GPU-memory evidence for the same selected GPUs.",
    "cross.observed_link_down": "Investigate the observed DOWN link and collect updated link-status evidence.",
    "cross.failure_domain_coverage": "Provide explicit rack, power and fabric failure-domain membership and coverage.",
    "network.speed": "Inspect NIC and switch-port negotiation, optics, cabling and configuration; collect current speed observations.",
    "network.operational_connectivity": "Collect applicable end-to-end operational connectivity evidence; investigate observed DOWN links if present.",
    "network.modeled_connectivity": "Verify modeled endpoint selection, physical cabling and declared fabric membership.",
    "network.redundancy": "Investigate the required path diversity and supply explicit rack, power and fabric failure-domain information.",
    "network.affinity.same_numa": "Verify observed GPU and NIC NUMA locality, explicit PCIe pairs and candidate allocation; collect current evidence before changing placement.",
    "cross.gpu_nic": "Document explicit GPU-to-NIC PCIe relationships; do not infer them from server ownership.",
    "cross.fabric_membership": "Verify selected NIC ports and their explicit fabric memberships.",
    "cross.endpoint_coverage": "Specify relevant candidate endpoint pairs and verify selected NIC path coverage.",
    "cross.speed_path_coverage": "Review incomplete path witnesses and collect negotiated-speed evidence for relevant ports.",
    "evidence.freshness": "Collect current applicable evidence under the workload's source and age requirements.",
    "evidence.conflicts": "Investigate conflicting or insufficient evidence using original sources and timestamps.",
    "network.rdma_capability": "Verify declared RDMA capability and collect operational transport evidence as required.",
    "network.qos": "Review declared traffic class, PFC and ECN configuration against the explicit workload policy.",
}


def recommendations(findings):
    output = []
    for f in findings:
        if f.status == S.PASS:
            continue
        fid = finding_id(f)
        if f.classification == Classification.MANDATORY:
            priority = 1 if f.status == S.FAIL else 2
        else:
            priority = 3 if f.status == S.WARNING else 4
        action = _ACTIONS.get(fid)
        if action is None:
            action = ("Review the documented shared component and hypothetical failure impact before approving the candidate."
                      if fid.startswith("cross.risk.") else "Investigate this specific requirement using its documented resources and evidence.")
        output.append(Recommendation(finding_id=fid, priority=priority, resource_ids=f.resource_ids, action=action))
    return sorted(output, key=lambda r: (r.priority, r.finding_id))
