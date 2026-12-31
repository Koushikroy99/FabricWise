"""Exact cable/switch capacity flow and bounded explicit-domain set packing."""

from datetime import datetime
from typing import TYPE_CHECKING

import networkx as nx

from .builder import InfrastructureGraph, Vertex
from .connectivity import (
    DESTINATION,
    SOURCE,
    analyze_connectivity,
    describe_path,
    projection,
    sample_paths,
    valid_endpoints,
)
from .results import (
    GraphStatus,
    PathDiversity,
    RedundancyResult,
    RedundancyStatus,
    analysis_id,
)

if TYPE_CHECKING:
    from fabricwise.models.workload import NetworkRequirements


def flow_paths(graph, diversity):
    """Split vertices; physical cable capacity is always one."""
    flow_graph: nx.DiGraph[tuple[Vertex, int]] = nx.DiGraph()
    infinite = graph.number_of_nodes() + 1
    for v in sorted(graph):
        capacity = 1 if v[0] == "link" or (diversity == PathDiversity.SWITCH and v[0] == "switch") else infinite
        flow_graph.add_edge((v, 0), (v, 1), capacity=capacity)
    for a, b in sorted(tuple(sorted(edge)) for edge in graph.edges):
        flow_graph.add_edge((a, 1), (b, 0), capacity=infinite)
        flow_graph.add_edge((b, 1), (a, 0), capacity=infinite)
    start, stop = (SOURCE, 1), (DESTINATION, 0)
    count, flow = nx.maximum_flow(flow_graph, start, stop, flow_func=nx.algorithms.flow.edmonds_karp)
    positive: nx.DiGraph[tuple[Vertex, int]] = nx.DiGraph()
    for u, destinations in flow.items():
        for v, amount in destinations.items():
            if amount > 0:
                positive.add_edge(u, v, amount=amount)
    paths = []
    count = int(count)  # Integer capacities imply integer flow.
    for _ in range(min(count, 64)):
        path = nx.shortest_path(positive, start, stop)
        paths.append(list(dict.fromkeys(v[0] for v in path)))
        for a, b in zip(path, path[1:], strict=False):
            positive[a][b]["amount"] -= 1
            if positive[a][b]["amount"] == 0:
                positive.remove_edge(a, b)
    return count, paths


def packing(paths, diversity, minimum, budget=20000):
    """Bounded branch search; never interpret a truncated search as an exact upper bound."""
    signatures = []
    for path in paths:
        extra = path.failure_domain_ids if diversity == PathDiversity.FAILURE_DOMAIN else path.switch_ids
        signatures.append({("link", k) for k in path.link_ids} | {("diversity", k) for k in extra})
    best: list[int] = []
    stack: list[tuple[int, frozenset[tuple[str, str]], list[int]]] = [(0, frozenset(), [])]
    steps = 0
    while stack and steps < budget:
        index, used, selected = stack.pop()
        steps += 1
        if len(selected) > len(best):
            best = selected
        if len(best) >= minimum:
            return [paths[i] for i in best], False
        if index == len(paths) or len(selected) + len(paths) - index <= len(best):
            continue
        stack.append((index + 1, used, selected))
        if not used.intersection(signatures[index]):
            stack.append((index + 1, used | signatures[index], [*selected, index]))
    return [paths[i] for i in best], not stack


def analyze_redundancy(model: InfrastructureGraph, source: str, destination: str, *,
                       as_of: datetime, minimum_independent_paths: int = 2,
                       path_diversity: PathDiversity | str = PathDiversity.LINK,
                       assume_switch_forwarding: bool = False, max_candidates: int = 32,
                       removed: frozenset[str] = frozenset()) -> RedundancyResult:
    if not 1 <= minimum_independent_paths or not 1 <= max_candidates <= 64:
        raise ValueError("Require positive independent path count and 1..64 candidates")
    diversity = PathDiversity(path_diversity)
    conn = analyze_connectivity(model, source, destination, as_of=as_of,
                                assume_switch_forwarding=assume_switch_forwarding, removed=removed)
    exact, count, witnesses = False, 0, []
    if valid_endpoints(model, source, destination) and conn.status != GraphStatus.OPERATIONAL_UNKNOWN:
        graph = projection(model, source, destination, assume_switch_forwarding, removed)
        hubs = [v[1] for v in graph if v[0] == "switch"]
        if not nx.has_path(graph, SOURCE, DESTINATION):
            exact = True
        elif diversity == PathDiversity.LINK or (diversity == PathDiversity.SWITCH and len(hubs) == len(set(hubs))):
            count, raw = flow_paths(graph, diversity)
            witnesses = [describe_path(model, p, source, destination) for p in raw]
            exact = True
        else:
            raw, truncated = sample_paths(graph, max_candidates)
            paths = [describe_path(model, p, source, destination) for p in raw]
            eligible = [p for p in paths if not p.uncovered_resource_ids] if diversity == PathDiversity.FAILURE_DOMAIN else paths
            witnesses, complete = packing(eligible, diversity, minimum_independent_paths)
            count = len(witnesses)
            exact = complete and not truncated and len(eligible) == len(paths)
        if not assume_switch_forwarding and count < minimum_independent_paths:
            optimistic = projection(model, source, destination, True, removed)
            if any(v[0] == "switch" for v in optimistic) and nx.has_path(optimistic, SOURCE, DESTINATION):
                exact = False
    status = (RedundancyStatus.MODELED_DIVERSITY_MET if count >= minimum_independent_paths else
              RedundancyStatus.MODELED_DIVERSITY_NOT_MET if exact else RedundancyStatus.INSUFFICIENT_DATA)
    return RedundancyResult(
        analysis_id=analysis_id("redundancy", conn.analysis_id, diversity, minimum_independent_paths, max_candidates),
        analysis_type="redundancy", source=source, destination=destination, resource_ids=[source, destination],
        status=status, path_diversity=diversity, independent_path_count=count, count_is_exact=exact,
        minimum_independent_paths=minimum_independent_paths, paths=witnesses,
        supporting_evidence_ids=sorted({eid for p in witnesses for link in p.link_ids
                                        for eid in model.link_evidence_ids.get(link, ())}
                                       | {eid for p in witnesses for port in p.port_ids
                                          for eid in model.port_evidence_ids.get(port, ())}),
        assumptions=conn.assumptions, limitations=[*conn.limitations,
            "Domain and multi-fabric switch packing is bounded; incomplete counts are lower bounds.",
            "At most 64 flow witnesses are returned. Redundancy is modeled, not operational."],
        explanation=f"{count} {'exact' if exact else 'witnessed'} independent modeled paths; requested {minimum_independent_paths}.",
        evaluated_at=conn.evaluated_at,
    )


def analyze_policy_redundancy(model: InfrastructureGraph, source: str, destination: str,
                              requirements: "NetworkRequirements", *, as_of: datetime,
                              assume_switch_forwarding: bool = False) -> RedundancyResult:
    """Map the existing workload network fields without inventing allocations."""
    if requirements.min_independent_paths is None or requirements.path_diversity is None:
        raise ValueError("Specify both min_independent_paths and path_diversity")
    return analyze_redundancy(
        model, source, destination, as_of=as_of, assume_switch_forwarding=assume_switch_forwarding,
        minimum_independent_paths=requirements.min_independent_paths, path_diversity=requirements.path_diversity,
    )
