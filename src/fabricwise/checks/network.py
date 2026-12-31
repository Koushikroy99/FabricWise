"""Consume graph and observed evidence; no graph algorithms in policy rules."""
from fabricwise.checks import combine, finding
from fabricwise.graph.results import GraphStatus, OperationalStatus, RedundancyStatus
from fabricwise.models.enums import ResultStatus as S


def speed(ctx):
    minimum = ctx.policy.workload.network.min_link_speed_bps
    if minimum is None:
        return []
    ids, invalid = ctx.selected["network_ports"], ctx.invalid["network_ports"]
    values = {i: ctx.value(i, "negotiated_link_speed", observed=True) for i in ids}
    states = [S.UNKNOWN if v is None else S.PASS if v >= minimum else S.FAIL for v in values.values()]
    if invalid:
        states.append(S.UNKNOWN)
    return [finding(ctx, "FW-NET-001", "network.speed", combine(states),
                    f"Required negotiated speed {minimum} bits/sec; resolved ports: {values}; unresolved: {list(invalid)}.",
                    resources=ids + invalid, evidence=ctx.evidence_ids(ids + invalid, "negotiated_link_speed"),
                    limitations=["Configured speed and measured throughput are not negotiated speed."])]


def _graph_details(results):
    return dict(resources=[r for item in results for r in item.resource_ids],
                evidence=[e for item in results for e in item.supporting_evidence_ids],
                assumptions=[a for item in results for a in item.assumptions],
                limitations=[a for item in results for a in item.limitations])


def connectivity(ctx):
    net = ctx.policy.workload.network
    results = []
    if ctx.scope.endpoints or net.min_independent_paths is not None or net.rdma_required:
        graph = ctx.connectivity
        model = {GraphStatus.MODELED_CONNECTED: S.PASS, GraphStatus.MODELED_DISCONNECTED: S.FAIL}
        modeled = combine(model.get(r.status, S.UNKNOWN) for r in graph)
        operational = combine(S.FAIL if r.operational_status == OperationalStatus.MODELED_BLOCKED_BY_OBSERVED_DOWN
                              else S.UNKNOWN for r in graph)
        details = _graph_details(graph)
        summary = "; ".join(f"{r.source} -> {r.destination}: {r.status.value}, {r.operational_status.value}"
                            for r in graph) or "No endpoint pair selected."
        results.extend([
            finding(ctx, "FW-NET-002", "network.modeled_connectivity", modeled, summary, **details),
            finding(ctx, "FW-NET-002", "network.operational_connectivity", operational,
                    summary + " No packet-delivery evidence is established.", **details)])
    fabrics = {f.id: f for f in ctx.snapshot.fabrics}
    for req, allowed, accessor in (
        ("network.fabric", net.allowed_fabrics, lambda f: f.technology.value),
        ("network.rdma_protocol", net.required_rdma_protocols or (["roce_v2", "native_infiniband"] if net.rdma_required else []),
         lambda f: f.rdma_protocol),
    ):
        if allowed:
            ids, invalid = ctx.selected["fabrics"], ctx.invalid["fabrics"]
            values = {i: accessor(fabrics[i]) for i in ids}
            supported = {"ethernet", "infiniband"} if req == "network.fabric" else {"roce_v2", "native_infiniband", "none"}
            if req == "network.rdma_protocol" and net.rdma_required:
                supported -= {"none"}
            states = [S.UNKNOWN if set(allowed) - supported else S.PASS if v in allowed else S.FAIL
                      for v in values.values()]
            if invalid:
                states.append(S.UNKNOWN)
            results.append(finding(ctx, "FW-NET-002", req, combine(states),
                                   f"Allowed {allowed}; selected declared values {values}; unresolved {list(invalid)}.",
                                   resources=ids + invalid, limitations=["Declared fabric attributes only."]))
    if net.rdma_required:
        ids, invalid = ctx.selected["network_adapters"], ctx.invalid["network_adapters"]
        adapters = {a.id: a for a in ctx.snapshot.network_adapters}
        values = {i: adapters[i].rdma_capable for i in ids}
        states = [S.UNKNOWN if v is None else S.PASS if v else S.FAIL for v in values.values()]
        if invalid:
            states.append(S.UNKNOWN)
        results.append(finding(ctx, "FW-NET-002", "network.rdma_capability", combine(states),
                               f"Declared adapter RDMA capability: {values}; unresolved {list(invalid)}.",
                               resources=ids + invalid, limitations=["Declared capability is not functioning RDMA transport."]))
    return results


def redundancy(ctx):
    net = ctx.policy.workload.network
    if net.min_independent_paths is None and net.path_diversity is None:
        return []
    graph = ctx.redundancy
    states = [S.PASS if r.status == RedundancyStatus.MODELED_DIVERSITY_MET else
              S.FAIL if r.status == RedundancyStatus.MODELED_DIVERSITY_NOT_MET and r.count_is_exact else S.UNKNOWN
              for r in graph]
    summary = "; ".join(f"{r.source} -> {r.destination}: {r.independent_path_count} "
                        f"({'exact' if r.count_is_exact else 'lower bound'}), {r.status.value}" for r in graph)
    return [finding(ctx, "FW-NET-003", "network.redundancy", combine(states),
                    f"Required {net.min_independent_paths} {net.path_diversity} paths. " +
                    (summary or "No valid pair or supported complete diversity requirement."),
                    **_graph_details(graph))]
