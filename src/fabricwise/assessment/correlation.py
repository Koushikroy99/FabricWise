"""Candidate-scoped graph views and cross-layer dependency findings."""
from dataclasses import dataclass, replace
from datetime import datetime

import networkx as nx

from fabricwise.checks import finding
from fabricwise.graph import (
    InfrastructureGraph,
    analyze_connectivity,
    analyze_policy_redundancy,
)
from fabricwise.graph.results import GraphStatus, RedundancyStatus
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import AssessmentScope, Classification, WorkloadPolicy
from fabricwise.policies.context import EvaluationContext

from .allocation import CandidateAllocation


@dataclass(frozen=True)
class CandidateNetwork:
    graph: InfrastructureGraph
    ports: tuple[str, ...]
    unknown_scope: bool
    nic_ports: dict[str, tuple[str, ...]]
    fabric_by_port: dict[str, str]


def network_required(policy: WorkloadPolicy, a: CandidateAllocation) -> bool:
    n = policy.workload.network
    return bool(a.nic_ids or a.fabric_ids or a.endpoints or n.rdma_required or n.allowed_fabrics
                or n.required_rdma_protocols or n.min_link_speed_bps is not None
                or n.min_independent_paths is not None or n.path_diversity or n.qos or n.roce_v2 or n.infiniband)


def candidate_network(model: InfrastructureGraph, a: CandidateAllocation) -> CandidateNetwork:
    """Filter existing graph physical vertices, not graph algorithms or inventory."""
    fabrics = set(a.fabric_ids)
    nics = set(a.nic_ids)
    members = {member: f for f in sorted(model.graph) if model.sections[f] == "fabrics"
               for _, member, edge in model.graph.out_edges(f, data=True)
               if edge.get("relationship") == "fabric_membership"}
    ports = {p.id for p in model.snapshot.network_ports if p.port_kind == "physical"}
    cable_ids = {link.id for link in model.snapshot.network_links}
    keep = {v for v in model.physical if (
        (v[0] == "link" and members.get(v[1]) in fabrics) or
        (v[0] == "switch" and v[2] in fabrics) or
        (v[0] == "port" and members.get(v[1]) in fabrics and
         (model.sections[model.port_owners[v[1]]] == "switches" or model.port_owners[v[1]] in nics)))}
    keep -= {("link", link.id) for link in model.snapshot.network_links
             if ("port", link.endpoint_a) not in keep or ("port", link.endpoint_b) not in keep}
    physical = nx.freeze(model.physical.subgraph(keep).copy())
    endpoint_ports = {e: tuple(p for p in ids if ("port", p) in keep)
                      for e, ids in model.endpoint_ports.items()}
    nic_ports = {n: endpoint_ports[n] for n in a.nic_ids}
    local_ports = {p for p in ports if model.port_owners[p] in nics}
    scoped_ports = {p for p in local_ports if ("port", p) in keep}
    # A missing declaration might change an otherwise negative modeled result.
    # Conservative: no claim that absence of membership means absence of cabling.
    unknown_scope = not fabrics or bool((ports | cable_ids) - members.keys())
    return CandidateNetwork(replace(model, physical=physical, endpoint_ports=endpoint_ports),
                            tuple(sorted(scoped_ports)), unknown_scope, nic_ports,
                            {p: members[p] for p in local_ports if p in members})


def query_network(network: CandidateNetwork, a: CandidateAllocation, policy: WorkloadPolicy, as_of: datetime):
    conns = []
    reds = []
    net = policy.workload.network
    for pair in a.endpoints:
        conn = analyze_connectivity(network.graph, pair.source, pair.destination, as_of=as_of, assume_switch_forwarding=policy.workload.scope.assume_switch_forwarding)
        if network.unknown_scope and conn.status == GraphStatus.MODELED_DISCONNECTED:
            conn = conn.model_copy(update={"status": GraphStatus.INSUFFICIENT_DATA,
                                          "explanation": "Candidate fabric membership is incomplete; absence of a scoped path is inconclusive."})
        conns.append(conn)
        if net.min_independent_paths is not None and net.path_diversity in ("link", "switch", "failure_domain"):
            red = analyze_policy_redundancy(network.graph, pair.source, pair.destination, net, as_of=as_of, assume_switch_forwarding=policy.workload.scope.assume_switch_forwarding)
            if network.unknown_scope and red.status == RedundancyStatus.MODELED_DIVERSITY_NOT_MET:
                red = red.model_copy(update={"status": RedundancyStatus.INSUFFICIENT_DATA, "count_is_exact": False,
                                            "explanation": "Incomplete candidate fabric membership prevents an exact deficit."})
            reds.append(red)
    return tuple(conns), tuple(reds)


def scope_from_witnesses(model: InfrastructureGraph, network: CandidateNetwork, a: CandidateAllocation,
                         policy: WorkloadPolicy, conns, reds):
    paths = [p for r in (*conns, *reds) for p in r.paths]
    ports = set(network.ports) | {p for path in paths for p in path.port_ids}
    links = {link for path in paths for link in path.link_ids}
    # Attach incident physical cables to scoped host ports even if no end-to-end witness.
    for link in model.snapshot.network_links:
        if ("link", link.id) in network.graph.physical and {link.endpoint_a, link.endpoint_b} & set(network.ports):
            links.add(link.id)
            ports.update((link.endpoint_a, link.endpoint_b))
    return AssessmentScope(node_ids=a.node_ids, gpu_ids=a.gpu_ids, adapter_ids=a.nic_ids,
                           fabric_ids=a.fabric_ids, port_ids=sorted(ports), link_ids=sorted(links),
                           endpoints=a.endpoints, assume_switch_forwarding=policy.workload.scope.assume_switch_forwarding)


def correlate(ctx: EvaluationContext, a: CandidateAllocation, network: CandidateNetwork):
    results = []
    if a.gpu_ids or ctx.policy.workload.compute.required_gpu_count > 0:
        # Every explicitly proposed GPU must be allocatable; M4 counts availability
        # independently, so surplus unavailable proposed GPUs cannot hide in the count.
        unavailable = [i for i in a.gpu_ids if ctx.value(i, "gpu_allocatable", observed=True) == "UNAVAILABLE"]
        unknown = [i for i in a.gpu_ids if ctx.value(i, "gpu_allocatable", observed=True) is None]
        status = S.FAIL if unavailable else S.UNKNOWN if unknown or not a.gpu_ids else S.PASS
        results.append(finding(ctx, "FW-X-COMP-001", "cross.selected_gpu_availability", status,
                               f"All proposed GPUs checked together: unavailable={unavailable}; unknown={unknown}.",
                               resources=a.gpu_ids, evidence=ctx.evidence_ids(a.gpu_ids, "gpu_allocatable"),
                               default=ctx.policy.workload.classifications.get("compute.allocatable", Classification.MANDATORY),
                               limitations=["Candidate availability is not a reservation."]))
    if ctx.policy.workload.compute.min_gpu_memory_bytes is not None:
        inventory = {g.id: g.memory_bytes for g in ctx.snapshot.gpus}
        mismatches = []
        for gpu in a.gpu_ids:
            declared = inventory[gpu]
            resolved = ctx.value(gpu, "gpu_memory_capacity")
            available = ctx.value(gpu, "gpu_memory_available", observed=True)
            if declared is not None and resolved is not None and declared != resolved:
                mismatches.append(gpu)
            elif available is not None and (capacity := resolved if resolved is not None else declared) is not None and available > capacity:
                mismatches.append(gpu)
        if mismatches:
            results.append(finding(ctx, "FW-X-COMP-002", "cross.memory_consistency", S.UNKNOWN,
                                   f"Inventory/resolved physical memory disagrees or observed available memory exceeds known capacity: {mismatches}.",
                                   resources=mismatches,
                                   evidence=ctx.evidence_ids(mismatches, "gpu_memory_capacity") +
                                            ctx.evidence_ids(mismatches, "gpu_memory_available"),
                                   limitations=["No source is arbitrarily preferred when capacity representations disagree."]))
    if not network_required(ctx.policy, a):
        return results
    # Explicit PCIe relationships only. Snapshot validation rejects cross-node edges.
    gpu_set, nic_set = set(a.gpu_ids), set(a.nic_ids)
    pairs = set()
    edge_ids = []
    for edge in ctx.snapshot.topology_connections:
        endpoints = {edge.source_id, edge.target_id}
        if edge.connection_type.value == "pcie" and endpoints & gpu_set and endpoints & nic_set:
            pairs.add((next(iter(endpoints & gpu_set)), next(iter(endpoints & nic_set))))
            edge_ids.append(edge.id)
    missing_gpus = gpu_set - {g for g, _ in pairs}
    missing_nics = nic_set - {n for _, n in pairs} if gpu_set else set()
    status = S.UNKNOWN if missing_gpus or missing_nics or not nic_set else S.PASS
    results.append(finding(ctx, "FW-X-NET-001", "cross.gpu_nic", status,
                           f"Explicit selected PCIe pairs: {sorted(pairs)}; GPUs without selected NIC: {sorted(missing_gpus)}; "
                           f"NICs without selected GPU: {sorted(missing_nics)}.",
                           resources=[*a.gpu_ids, *a.nic_ids, *edge_ids],
                           limitations=["Shared node ownership does not prove PCIe affinity; PCIe is not RDMA readiness."]))
    absent = [n for n, ports in network.nic_ports.items() if not ports]
    unknown_nics, wrong_nics = [], []
    for n in absent:
        listed = [p.id for p in ctx.snapshot.network_ports if p.owner_id == n and p.port_kind == "physical"]
        if not listed or any(p not in network.fabric_by_port for p in listed) or not a.fabric_ids:
            unknown_nics.append(n)
        else:
            wrong_nics.append(n)
    status = S.FAIL if wrong_nics else S.UNKNOWN if unknown_nics or not a.nic_ids or not a.fabric_ids else S.PASS
    results.append(finding(ctx, "FW-X-NET-002", "cross.fabric_membership", status,
                           f"Candidate NIC ports on selected fabrics: {network.nic_ports}; "
                           f"missing membership={unknown_nics}; documented outside selection={wrong_nics}.",
                           resources=[*a.nic_ids, *a.fabric_ids, *network.ports]))
    nics = {n.id: n.node_id for n in ctx.snapshot.network_adapters}
    gpus = {g.id: g.node_id for g in ctx.snapshot.gpus}
    represented = set()
    for pair in a.endpoints:
        for endpoint in (pair.source, pair.destination):
            if endpoint in a.node_ids:
                represented.add(endpoint)
            elif (owner := network.graph.port_owners.get(endpoint, endpoint)) in nics:
                represented.add(nics[owner])
    expected = {gpus[g] for g in a.gpu_ids} | {nics[n] for n in a.nic_ids}
    uncovered = expected - represented
    witnessed = {nic for res in (*ctx.connectivity, *ctx.redundancy) for p in res.paths for nic in p.adapter_ids}
    unused_nics = nic_set - witnessed
    status = S.UNKNOWN if not a.endpoints or uncovered or unused_nics else S.PASS
    results.append(finding(ctx, "FW-X-NET-003", "cross.endpoint_coverage", status,
                           f"Candidate nodes without endpoint selection={sorted(uncovered)}; "
                           f"selected NICs without a modeled path witness={sorted(unused_nics)}.",
                           resources=[*a.node_ids, *a.nic_ids],
                           limitations=["Bounded path witnesses do not prove all-pairs connectivity or packet delivery."]))
    down = sorted(link for link in ctx.scope.link_ids if ctx.graph.link_states.get(link) == "DOWN")
    if down:
        results.append(finding(ctx, "FW-X-NET-005", "cross.observed_link_down", S.FAIL,
                               f"Applicable observed DOWN status on scoped physical links: {down}.",
                               resources=down, evidence=[eid for link in down for eid in ctx.graph.link_evidence_ids.get(link, ())],
                               default=Classification.ADVISORY,
                               limitations=["Observed DOWN on a link does not alone prove end-to-end outage."]))
    if ctx.policy.workload.network.min_link_speed_bps is not None and (
        any(r.paths_truncated for r in ctx.connectivity) or any(not r.count_is_exact for r in ctx.redundancy)
    ):
        results.append(finding(ctx, "FW-X-NET-004", "cross.speed_path_coverage", S.UNKNOWN,
                               "Bounded path search cannot establish complete negotiated-speed coverage.",
                               resources=ctx.scope.port_ids,
                               default=ctx.policy.workload.classifications.get("network.speed", Classification.MANDATORY)))
    return results
