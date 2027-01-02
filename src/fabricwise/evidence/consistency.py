"""Explicit semantic vocabulary and exact canonical-unit comparisons."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, localcontext
from typing import Literal

from fabricwise.models.enums import EvidenceType
from fabricwise.models.evidence import Evidence


@dataclass(frozen=True, order=True)
class SemanticSpec:
    attribute: str
    unit: str
    resource_sections: tuple[str, ...]


_SPECS = (
    SemanticSpec("gpu_temperature_c", "C", ("gpus",)),
    SemanticSpec("gpu_uncorrectable_ecc_total", "count", ("gpus",)),
    SemanticSpec("gpu_xid_events", "count", ("gpus",)),
    SemanticSpec("gpu_pcie_link_width", "lanes", ("gpus",)),
    SemanticSpec("nic_pcie_link_width", "lanes", ("network_adapters",)),
    SemanticSpec("gpu_pcie_link_speed", "GT/s", ("gpus",)),
    SemanticSpec("nic_pcie_link_speed", "GT/s", ("network_adapters",)),
    SemanticSpec("rdma_test_bandwidth", "bits/sec", ("nodes",)),
    SemanticSpec("nccl_allreduce_bus_bandwidth", "bits/sec", ("nodes",)),
    SemanticSpec("link_operational_status", "state", ("network_links",)),
    SemanticSpec("configured_link_speed", "bits/sec", ("network_ports",)),
    SemanticSpec("negotiated_link_speed", "bits/sec", ("network_ports",)),
    SemanticSpec("measured_throughput", "bits/sec", ("network_ports", "network_links")),
    SemanticSpec("gpu_allocatable", "availability", ("gpus",)),
    SemanticSpec("device_numa_node", "numa_node", ("gpus", "network_adapters")),
    SemanticSpec("gpu_memory_available", "bytes", ("gpus",)),
    SemanticSpec("gpu_memory_capacity", "bytes", ("gpus",)),
    SemanticSpec("gpu_memory_utilization", "bytes", ("gpus",)),
    SemanticSpec("measured_latency", "seconds", ("network_ports", "network_links")),
    SemanticSpec("roce_dscp_priority", "priority", ("network_ports",)),
    SemanticSpec("roce_pfc_state", "feature_state", ("network_ports",)),
    SemanticSpec("roce_ecn_state", "feature_state", ("network_ports",)),
    SemanticSpec("roce_mtu", "bytes", ("network_ports",)),
    SemanticSpec("ib_port_state", "ib_state", ("network_ports",)),
    SemanticSpec("ib_active_mtu", "bytes", ("network_ports",)),
    SemanticSpec("ib_subnet_manager_state", "feature_state", ("fabrics",)),
    SemanticSpec("dcqcn_state", "feature_state", ("network_ports",)),
    SemanticSpec("host_max_queue_occupancy_bytes", "bytes", ("network_ports",)),
    SemanticSpec("roce_ecn_marked_rate", "events/sec", ("network_ports",)),
    SemanticSpec("roce_cnp_ignored_rate", "events/sec", ("network_ports",)),
    SemanticSpec("roce_cnp_sent_rate", "events/sec", ("network_ports",)),
    SemanticSpec("roce_cnp_handled_rate", "events/sec", ("network_ports",)),
    SemanticSpec("interface_rx_drop_rate", "events/sec", ("network_ports",)),
    SemanticSpec("interface_tx_drop_rate", "events/sec", ("network_ports",)),
    SemanticSpec("ib_xmit_discard_rate", "events/sec", ("network_ports",)),
    SemanticSpec("ib_rcv_error_rate", "events/sec", ("network_ports",)),
)
_REGISTRY = {spec.attribute: spec for spec in _SPECS}
_ALIASES = {
    "network.link.operational_status": "link_operational_status",
    "network_link_speed": "negotiated_link_speed",
    "network.port.configured_speed_bps": "configured_link_speed",
    "network.port.negotiated_speed_bps": "negotiated_link_speed",
    "network.link.measured_throughput_bps": "measured_throughput",
}
_UNITS: dict[str, tuple[str, int | Decimal]] = {
    "bits/sec": ("bits/sec", 1),
    "GB/s": ("bits/sec", 8*1000**3),
    "C": ("C", 1),
    "count": ("count", 1),
    "lanes": ("lanes", 1),
    "GT/s": ("GT/s", 1),
    "events/sec": ("events/sec", 1),
    "Kbps": ("bits/sec", 1000),
    "Mbps": ("bits/sec", 1000**2),
    "Gbps": ("bits/sec", 1000**3),
    "bytes": ("bytes", 1),
    "KiB": ("bytes", 1024),
    "MiB": ("bytes", 1024**2),
    "GiB": ("bytes", 1024**3),
    "seconds": ("seconds", 1),
    "milliseconds": ("seconds", Decimal("0.001")),
}


def canonical_attribute(attribute: str) -> str:
    """Only documented aliases are recognized; no fuzzy matching."""
    return _ALIASES.get(attribute, attribute)


def semantic_spec(attribute: str) -> SemanticSpec:
    spec = _REGISTRY.get(canonical_attribute(attribute))
    if spec is None:
        raise ValueError(f"Unsupported attribute: {attribute!r}")
    return spec


def normalize_unit(value: object, unit: str | None, canonical_unit: str) -> Decimal:
    """Normalize nonnegative finite quantities; no implicit units or string coercion."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("Expected a numeric quantity (not bool or string)")  # noqa: TRY004
    if unit is None or unit not in _UNITS:
        raise ValueError(f"Unsupported or missing unit: {unit!r}")
    target, factor = _UNITS[unit]
    if target != canonical_unit:
        raise ValueError(f"Unit {unit!r} is incompatible with {canonical_unit!r}")
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        raise ValueError("Quantity must be finite and nonnegative")
    if len(number.as_tuple().digits) > 50 or abs(number.adjusted()) > 100:
        raise ValueError("Quantity exceeds supported numeric bounds")
    with localcontext() as ctx:
        ctx.prec = 80
        return (number * factor).normalize()


@dataclass(frozen=True, order=True)
class ClaimKey:
    resource_id: str
    attribute: str
    evidence_type: str
    canonical_unit: str
    measurement_method: str
    measurement_scope: str


def claim_key(record: Evidence) -> ClaimKey:
    spec = semantic_spec(record.attribute)
    return ClaimKey(
        record.resource_id, spec.attribute, record.evidence_type.value, spec.unit,
        record.measurement_method or "", record.measurement_scope or "",
    )


EvidenceValue = Decimal | Literal[
    "UP", "DOWN", "AVAILABLE", "UNAVAILABLE", "ENABLED", "DISABLED",
    "ACTIVE", "INIT", "ARMED",
]


def normalize_value(record: Evidence, canonical_unit: str) -> EvidenceValue:
    if canonical_unit == "numa_node":
        if record.unit != "numa_node" or type(record.value) is not int or not 0 <= record.value <= 2**31 - 1:
            raise ValueError("NUMA node requires a nonnegative integer with unit numa_node")
        return Decimal(record.value)
    if canonical_unit == "priority":
        if record.unit != "priority" or type(record.value) is not int or not 0 <= record.value <= 7:
            raise ValueError("Priority must be an integer in 0..7 with unit priority")
        return Decimal(record.value)
    if canonical_unit == "feature_state":
        if record.unit not in (None, "feature_state") or record.value not in ("ENABLED", "DISABLED"):
            raise ValueError("Feature state requires ENABLED or DISABLED")
        return record.value
    if canonical_unit == "ib_state":
        if record.unit not in (None, "ib_state") or record.value not in ("ACTIVE", "DOWN", "INIT", "ARMED"):
            raise ValueError("InfiniBand port state requires ACTIVE, DOWN, INIT or ARMED")
        return record.value
    if record.attribute in ("roce_mtu", "ib_active_mtu"):
        if record.unit != "bytes" or type(record.value) is not int or record.value <= 0:
            raise ValueError("MTU requires a positive integer in bytes")
        return Decimal(record.value)
    if canonical_unit == "availability":
        if record.unit not in (None, "availability") or record.value not in ("AVAILABLE", "UNAVAILABLE"):
            raise ValueError("GPU allocatability requires AVAILABLE or UNAVAILABLE and no unit (or availability)")
        return record.value
    if canonical_unit == "state":
        if record.unit not in (None, "state") or record.value not in ("UP", "DOWN"):
            raise ValueError("Operational link state requires UP or DOWN and no unit (or state)")
        return record.value
    result = normalize_unit(record.value, record.unit, canonical_unit)
    if canonical_attribute(record.attribute) == "host_max_queue_occupancy_bytes" and result != result.to_integral_value():
        raise ValueError("Queue occupancy must resolve to whole bytes")
    if canonical_unit in ("count", "lanes") and result != result.to_integral_value():
        raise ValueError("Count or lanes requires an integer")
    return result


def group_evidence(records: list[Evidence]) -> dict[ClaimKey, tuple[Evidence, ...]]:
    """Group recognized, unit-valid records. Invalid records raise ValueError."""
    groups: dict[ClaimKey, list[Evidence]] = {}
    for record in sorted(records, key=lambda item: item.id):
        key = claim_key(record)
        normalize_value(record, key.canonical_unit)
        groups.setdefault(key, []).append(record.model_copy(deep=True))
    return {key: tuple(groups[key]) for key in sorted(groups)}


def conflicting_ids(values: Mapping[str, Decimal | str]) -> list[str]:
    """Compare only values already selected into one applicable claim group."""
    return sorted(values) if len(set(values.values())) > 1 else []


def requires_context(record: Evidence) -> bool:
    return record.evidence_type == EvidenceType.TESTED
