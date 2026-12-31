"""Protocol-specific checks of scoped, current observations; no live diagnostics."""

from dataclasses import dataclass
from decimal import Decimal

from fabricwise.checks import combine, finding
from fabricwise.models.enums import EvidenceType
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import EvidenceRequirement, NetworkRequirements


@dataclass(frozen=True)
class TransportCheck:
    attribute: str
    section: str
    expected: int | str
    minimum: bool = False
    measurement_scope: str | None = None


def checks(network: NetworkRequirements) -> tuple[TransportCheck, ...]:
    if (r := network.roce_v2) is not None:
        return (
            TransportCheck("roce_dscp_priority", "network_ports", r.priority, measurement_scope=f"dscp:{r.dscp}"),
            TransportCheck("roce_pfc_state", "network_ports", "ENABLED" if r.pfc_enabled else "DISABLED",
                           measurement_scope=f"priority:{r.priority}"),
            TransportCheck("roce_ecn_state", "network_ports", "ENABLED" if r.ecn_enabled else "DISABLED",
                           measurement_scope=f"dscp:{r.dscp}"),
            TransportCheck("roce_mtu", "network_ports", r.min_mtu_bytes, minimum=True),
        )
    if (ib := network.infiniband) is not None:
        result = [
            TransportCheck("ib_port_state", "network_ports", "ACTIVE"),
            TransportCheck("ib_active_mtu", "network_ports", ib.min_active_mtu_bytes, minimum=True),
        ]
        if ib.require_subnet_manager:
            result.append(TransportCheck("ib_subnet_manager_state", "fabrics", "ENABLED"))
        return tuple(result)
    return ()


def evidence_requirements(network: NetworkRequirements) -> dict[str, EvidenceRequirement]:
    profile = network.roce_v2 or network.infiniband
    if profile is None:
        return {}
    return {
        check.attribute: EvidenceRequirement(
            required_type=EvidenceType.OBSERVED,
            max_age_seconds=profile.max_age_seconds,
            measurement_scope=check.measurement_scope,
        )
        for check in checks(network)
    }


def evaluate(ctx):
    network = ctx.policy.workload.network
    if network.roce_v2 is None and network.infiniband is None:
        return []
    is_roce = network.roce_v2 is not None
    rule = "FW-NET-005" if is_roce else "FW-NET-006"
    prefix = "network.roce_v2" if is_roce else "network.infiniband"
    technology, protocol = ("ethernet", "roce_v2") if is_roce else ("infiniband", "native_infiniband")
    fabrics = {f.id: f for f in ctx.snapshot.fabrics}
    ports = {p.id: p for p in ctx.snapshot.network_ports}
    fabric_ids, invalid_fabrics = ctx.selected["fabrics"], ctx.invalid["fabrics"]
    port_ids, invalid_ports = ctx.selected["network_ports"], ctx.invalid["network_ports"]
    states = [
        S.PASS if (fabrics[i].technology.value, fabrics[i].rdma_protocol) == (technology, protocol) else S.FAIL
        for i in fabric_ids
    ]
    if not fabric_ids or not port_ids or invalid_fabrics or invalid_ports:
        states.append(S.UNKNOWN)
    for port_id in port_ids:
        membership = ports[port_id].fabric_id
        states.append(S.UNKNOWN if membership is None else S.PASS if membership in fabric_ids else S.FAIL)
    scope_status = combine(states)
    findings = [finding(ctx, rule, f"{prefix}.scope", scope_status,
                        f"Expected {technology}/{protocol}; selected fabrics={list(fabric_ids)}, "
                        f"ports={list(port_ids)}, unresolved={list(invalid_fabrics + invalid_ports)}.",
                        resources=fabric_ids + invalid_fabrics + port_ids + invalid_ports,
                        limitations=["Explicit scoped port membership only; not all possible forwarding paths."])]
    for check in checks(network):
        ids, invalid = ctx.selected[check.section], ctx.invalid[check.section]
        values = {i: ctx.value(i, check.attribute, observed=True) for i in ids}
        outcomes = []
        for value in values.values():
            if scope_status != S.PASS or value is None:
                outcomes.append(S.UNKNOWN)
            elif check.minimum:
                outcomes.append(S.PASS if isinstance(value, Decimal) and isinstance(check.expected, int) and value >= check.expected else S.FAIL)
            else:
                outcomes.append(S.PASS if value == check.expected else S.FAIL)
        if invalid or not ids:
            outcomes.append(S.UNKNOWN)
        relation = "minimum" if check.minimum else "expected"
        findings.append(finding(ctx, rule, f"{prefix}.{check.attribute}", combine(outcomes),
                                f"{relation}={check.expected}; observed={values}; unresolved={list(invalid)}.",
                                resources=ids + invalid, evidence=ctx.evidence_ids(ids + invalid, check.attribute),
                                limitations=["Scoped observed configuration/state; not end-to-end RDMA, congestion or packet-delivery proof."]))
    return findings


def evaluate_roce(ctx):
    return evaluate(ctx) if ctx.policy.workload.network.roce_v2 is not None else []


def evaluate_ib(ctx):
    return evaluate(ctx) if ctx.policy.workload.network.infiniband is not None else []
