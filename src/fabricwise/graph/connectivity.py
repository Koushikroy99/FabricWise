"""Bounded modeled physical connectivity, independent of inventory ownership."""

from datetime import datetime
from itertools import islice

import networkx as nx

from .builder import InfrastructureGraph, Vertex
from .results import (
    ConnectivityResult,
    GraphStatus,
    ModeledPath,
    OperationalStatus,
    analysis_id,
)

SOURCE = ("terminal", "source")
DESTINATION = ("terminal", "destination")
LIMITATIONS = [
    "Declared physical topology is not proof of packet delivery, routing, VLAN, ECMP, RDMA or GPU health.",
    "Endpoints select ports; NICs and hosts are not transit devices.",
]


def evaluation_time(model: InfrastructureGraph, as_of: datetime) -> datetime:
    from datetime import UTC

    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    stamp = as_of.astimezone(UTC)
    if model.evidence_report is not None and model.evidence_report.evaluated_at != stamp:
        raise ValueError("Rebuild the evidence overlay for a different evaluation timestamp")
    return stamp


def valid_endpoints(model: InfrastructureGraph, source: str, destination: str) -> bool:
    return (source != destination and source in model.endpoint_ports
            and destination in model.endpoint_ports
            and not set(model.endpoint_ports[source]).intersection(model.endpoint_ports[destination]))


def projection(model, source, destination, forwarding, removed=frozenset(), exclude_down=False):
    """A query-local projection with two virtual endpoint selectors."""
    graph: nx.Graph[Vertex] = nx.Graph()
    graph.add_nodes_from(sorted(v for v in model.physical if v[1] not in removed
                               and (forwarding or v[0] != "switch")
                               and not (exclude_down and v[0] == "link"
                                        and model.link_states[v[1]] == "DOWN")))
    graph.add_edges_from(sorted(tuple(sorted((a, b))) for a, b in model.physical.edges
                                if a in graph and b in graph))
    graph.add_nodes_from((SOURCE, DESTINATION))
    for terminal, endpoint in ((SOURCE, source), (DESTINATION, destination)):
        if endpoint not in removed:
            graph.add_edges_from((terminal, ("port", p)) for p in model.endpoint_ports[endpoint]
                                 if ("port", p) in graph)
    return graph


def sample_paths(graph: nx.Graph, limit: int):
    if not nx.has_path(graph, SOURCE, DESTINATION):
        return [], False
    paths = list(islice(nx.shortest_simple_paths(graph, SOURCE, DESTINATION), limit + 1))
    return paths[:limit], len(paths) > limit


def describe_path(model, vertices, source, destination):
    ports = [v[1] for v in vertices if v[0] == "port"]
    links = [v[1] for v in vertices if v[0] == "link"]
    switches = list(dict.fromkeys(v[1] for v in vertices if v[0] == "switch"))
    owners = {model.port_owners[p] for p in ports}
    adapters = sorted(o for o in owners if model.sections[o] == "network_adapters")
    components = set(ports + links + switches) | owners
    covered = components - {source, destination}
    domains = set().union(*(model.domains.by_resource.get(r, ()) for r in covered))
    uncovered = (covered - model.domains.coverage) | {
        r for r in covered if model.domains.by_resource.get(r, frozenset()) & model.domains.unresolved
    }
    return ModeledPath(port_ids=ports, link_ids=links, switch_ids=switches, adapter_ids=adapters,
                       failure_domain_ids=sorted(domains), uncovered_resource_ids=sorted(uncovered),
                       resource_ids=sorted(components | {source, destination}))


def analyze_connectivity(model: InfrastructureGraph, source: str, destination: str, *,
                         as_of: datetime, assume_switch_forwarding: bool = False,
                         max_paths: int = 8, removed: frozenset[str] = frozenset()) -> ConnectivityResult:
    stamp = evaluation_time(model, as_of)
    if not 1 <= max_paths <= 64:
        raise ValueError("max_paths must be between 1 and 64")
    assumptions = ["Switch ports within one modeled fabric may forward hypothetically."] if assume_switch_forwarding else [
        "Internal switch forwarding is unknown; only explicit cables are traversable without assumptions."]
    paths, truncated = [], False
    operational = OperationalStatus.OPERATIONAL_UNKNOWN
    blocked_ids = []
    if not valid_endpoints(model, source, destination):
        status = GraphStatus.INSUFFICIENT_DATA
        explanation = "Unknown, unsupported, identical or overlapping physical endpoints."
    else:
        graph = projection(model, source, destination, assume_switch_forwarding, removed)
        raw, truncated = sample_paths(graph, max_paths)
        status = GraphStatus.MODELED_CONNECTED if raw else GraphStatus.MODELED_DISCONNECTED
        explanation = "A declared physical path exists." if raw else "No path in the declared topology."
        if not raw and not assume_switch_forwarding:
            optimistic = projection(model, source, destination, True, removed)
            raw, truncated = sample_paths(optimistic, max_paths)
            if raw:
                status = GraphStatus.OPERATIONAL_UNKNOWN
                explanation = "Potential paths require unverified internal switch forwarding; listed paths are hypothetical."
        paths = [describe_path(model, p, source, destination) for p in raw]
        if status == GraphStatus.MODELED_CONNECTED:
            without_down = projection(model, source, destination, assume_switch_forwarding, removed, True)
            if not nx.has_path(without_down, SOURCE, DESTINATION):
                operational = OperationalStatus.MODELED_BLOCKED_BY_OBSERVED_DOWN
                blocked_ids = sorted(k for k, v in model.link_states.items() if v == "DOWN" and k not in removed)
    links = sorted({link for p in paths for link in p.link_ids})
    switches = sorted({switch for p in paths for switch in p.switch_ids})
    supporting = sorted({eid for k in set(links + blocked_ids) for eid in model.link_evidence_ids.get(k, ())}
                        | {eid for p in paths for port in p.port_ids for eid in model.port_evidence_ids.get(port, ())})
    return ConnectivityResult(
        analysis_id=analysis_id("connectivity", model.snapshot.snapshot.id, source, destination, stamp,
                                assume_switch_forwarding, max_paths, sorted(removed)),
        analysis_type="connectivity", resource_ids=[source, destination], source=source, destination=destination,
        status=status, paths=paths, relevant_link_ids=links, relevant_switch_ids=switches,
        paths_truncated=truncated, operational_status=operational,
        observed_down_link_ids=sorted(k for k in set(links + blocked_ids) if model.link_states[k] == "DOWN"),
        operational_unknown_link_ids=[k for k in links if model.link_states[k] == "UNKNOWN"],
        supporting_evidence_ids=supporting, assumptions=assumptions, limitations=LIMITATIONS,
        explanation=explanation, evaluated_at=stamp,
    )
