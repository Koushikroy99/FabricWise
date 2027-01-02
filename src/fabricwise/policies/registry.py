"""Fixed, trusted rule definitions; no dynamic policy code."""
from dataclasses import dataclass
from typing import Callable

from fabricwise.checks import (
    affinity,
    compute,
    congestion,
    consistency,
    evidence,
    network,
    qualification,
    transport,
)
from fabricwise.models.assessment import Finding
from fabricwise.models.workload import Classification

from .context import EvaluationContext


@dataclass(frozen=True)
class Rule:
    id: str
    description: str
    requirement_ids: tuple[str, ...]
    required_evidence: tuple[str, ...]
    evaluate: Callable[[EvaluationContext], list[Finding]]
    classification: Classification = Classification.MANDATORY


class RuleRegistry:
    def __init__(self, rules):
        self.rules = tuple(sorted(rules, key=lambda r: r.id))
        if len({r.id for r in self.rules}) != len(self.rules):
            raise ValueError("Duplicate rule ID")
        ids = [i for r in self.rules for i in r.requirement_ids]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate requirement ID")
        self.requirement_ids = frozenset(ids)


def default_registry():
    return RuleRegistry([
        Rule("FW-COMP-001", "GPU capacity", ("compute.installed", "compute.allocatable"), ("gpu_allocatable",), compute.capacity),
        Rule("FW-COMP-002", "GPU memory", ("compute.memory_capacity", "compute.memory_available"),
             ("gpu_memory_capacity", "gpu_memory_available"), compute.memory),
        Rule("FW-NET-001", "Negotiated speed", ("network.speed",), ("negotiated_link_speed",), network.speed),
        Rule("FW-NET-002", "Connectivity and fabric", ("network.modeled_connectivity", "network.operational_connectivity",
             "network.fabric", "network.rdma_protocol", "network.rdma_capability"), ("link_operational_status",), network.connectivity),
        Rule("FW-NET-003", "Modeled path redundancy", ("network.redundancy",), (), network.redundancy),
        Rule("FW-NET-004", "Declared QoS", ("network.qos",), (), consistency.qos),
        Rule("FW-NET-005", "Observed RoCEv2 transport", ("network.roce_v2.scope", "network.roce_v2.roce_dscp_priority",
             "network.roce_v2.roce_pfc_state", "network.roce_v2.roce_ecn_state", "network.roce_v2.roce_mtu"), (), transport.evaluate_roce),
        Rule("FW-NET-006", "Observed InfiniBand transport", ("network.infiniband.scope", "network.infiniband.ib_port_state",
             "network.infiniband.ib_active_mtu", "network.infiniband.ib_subnet_manager_state"), (), transport.evaluate_ib),
        Rule("FW-NET-007", "Observed host congestion and DCQCN", ("network.congestion.scope",
             "network.congestion.dcqcn_state", "network.congestion.roce_ecn_marked_rate",
             "network.congestion.roce_cnp_ignored_rate", "network.congestion.interface_rx_drop_rate",
             "network.congestion.roce_cnp_sent_rate", "network.congestion.roce_cnp_handled_rate", "network.congestion.host_max_queue_occupancy_bytes"),
             (), congestion.evaluate),
        Rule("FW-NET-008", "Observed GPU-to-NIC NUMA locality", ("network.affinity.same_numa",),
             ("device_numa_node",), affinity.evaluate),
        Rule("FW-QUAL-001", "GPU, PCIe and workload test qualification", qualification.QUAL_IDS, (), qualification.evaluate),
        Rule("FW-EVID-001", "Freshness", ("evidence.freshness",), ("policy-selected claims",), evidence.freshness),
        Rule("FW-EVID-002", "Conflicts", ("evidence.conflicts",), ("policy-selected claims",), evidence.conflicts),
    ])
