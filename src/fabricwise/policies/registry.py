"""Fixed, trusted rule definitions; no dynamic policy code."""
from dataclasses import dataclass
from typing import Callable

from fabricwise.checks import compute, consistency, evidence, network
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
        Rule("FW-EVID-001", "Freshness", ("evidence.freshness",), ("policy-selected claims",), evidence.freshness),
        Rule("FW-EVID-002", "Conflicts", ("evidence.conflicts",), ("policy-selected claims",), evidence.conflicts),
    ])
