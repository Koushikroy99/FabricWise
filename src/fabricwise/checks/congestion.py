"""Host-NIC-scoped DCQCN and sampled congestion evidence checks."""
from dataclasses import dataclass
from decimal import Decimal

from fabricwise.checks import combine, finding
from fabricwise.models.enums import EvidenceType
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import EvidenceRequirement, NetworkRequirements


@dataclass(frozen=True)
class Metric:
    attribute: str
    field: str
    method: str = "counter_delta_rate"


METRICS = (
    Metric("roce_ecn_marked_rate", "max_ecn_marked_per_second"),
    Metric("roce_cnp_ignored_rate", "max_cnp_ignored_per_second"),
    Metric("interface_rx_drop_rate", "max_rx_drops_per_second"),
    Metric("roce_cnp_sent_rate", "max_cnp_sent_per_second"),
    Metric("roce_cnp_handled_rate", "max_cnp_handled_per_second"),
    Metric("host_max_queue_occupancy_bytes", "max_queue_occupancy_bytes", "queue_snapshot_max"),
)
HOST_ATTRIBUTES = frozenset(["dcqcn_state", *(m.attribute for m in METRICS)])


def thresholds(net: NetworkRequirements) -> dict[str, int | str]:
    if (p := net.congestion) is None:
        return {}
    result: dict[str, int | str] = {}
    if p.require_dcqcn:
        result["dcqcn_state"] = "ENABLED"
    for metric in METRICS:
        if (value := getattr(p, metric.field)) is not None:
            result[metric.attribute] = value
    return result


def evidence_requirements(net: NetworkRequirements) -> dict[str, EvidenceRequirement]:
    if (p := net.congestion) is None:
        return {}
    return {
        attr: EvidenceRequirement(
            required_type=EvidenceType.OBSERVED, max_age_seconds=p.max_age_seconds,
            measurement_method=next((m.method for m in METRICS if m.attribute == attr), None),
            measurement_scope="host-port",
        )
        for attr in thresholds(net)
    }


def evaluate(ctx):
    net = ctx.policy.workload.network
    wanted = thresholds(net)
    if not wanted:
        return []
    ids, invalid = ctx.selected["host_network_ports"], ctx.invalid["host_network_ports"]
    ports = {p.id: p for p in ctx.snapshot.network_ports}
    fabrics = {f.id: f for f in ctx.snapshot.fabrics}
    selected_fabrics = set(ctx.selected["fabrics"])
    states = []
    for i in ids:
        fabric_id = ports[i].fabric_id
        if fabric_id is None:
            states.append(S.UNKNOWN)
        else:
            fabric = fabrics[fabric_id]
            states.append(S.PASS if fabric_id in selected_fabrics and
                          fabric.technology.value == "ethernet" and fabric.rdma_protocol == "roce_v2" else S.FAIL)
    if invalid or not selected_fabrics or ctx.invalid["fabrics"]:
        states.append(S.UNKNOWN)
    # Do not silently ignore candidate NICs without a selected physical port.
    covered = {ports[i].owner_id for i in ids}
    if set(ctx.selected["network_adapters"]) - covered or ctx.invalid["network_adapters"]:
        states.append(S.UNKNOWN)
    scope = combine(states)
    result = [finding(ctx, "FW-NET-007", "network.congestion.scope", scope,
                      f"Selected host NIC ports={list(ids)}, unresolved={list(invalid)}.",
                      resources=ids + invalid, limitations=["Host ports only; not switch queues or all fabric paths."])]
    for attr, target in wanted.items():
        values = {i: ctx.value(i, attr, observed=True) for i in ids}
        outcomes = []
        for value in values.values():
            if scope != S.PASS or value is None:
                outcomes.append(S.UNKNOWN)
            elif isinstance(target, int):
                outcomes.append(S.PASS if isinstance(value, Decimal) and value <= target else S.FAIL)
            else:
                outcomes.append(S.PASS if value == target else S.FAIL)
        if not ids or invalid:
            outcomes.append(S.UNKNOWN)
        result.append(finding(ctx, "FW-NET-007", f"network.congestion.{attr}", combine(outcomes),
                              f"Policy limit/state={target}; observed host ports={values}.",
                              resources=ids + invalid, evidence=ctx.evidence_ids(ids + invalid, attr),
                              limitations=(["Maximum supplied queue occupancy at a host-port snapshot; not switch queues, "
                                            "continuous utilization or workload performance."]
                                           if attr == "host_max_queue_occupancy_bytes" else
                                           ["Sampled host-port counters, not a proof of DCQCN algorithm behavior, load, "
                                            "end-to-end congestion absence, or switch queue health."])))
    return result
