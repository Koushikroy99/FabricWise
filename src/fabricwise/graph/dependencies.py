"""Explicit ownership and documented connectivity queries."""

from datetime import datetime

from .builder import InfrastructureGraph
from .connectivity import evaluation_time
from .results import DependencyResult, GraphStatus, ModeledPath, analysis_id


def analyze_dependencies(model: InfrastructureGraph, query: str, resource_id: str, *,
                         as_of: datetime, other_id: str | None = None,
                         paths: list[ModeledPath] | None = None) -> DependencyResult:
    timestamp = evaluation_time(model, as_of)
    related = set()
    relationships = set()
    selected = []
    expected = {"node_gpus": "nodes", "gpu_nics": "gpus", "nic_ports": "network_adapters",
                "nic_switches": "network_adapters", "switch_dependencies": "switches",
                "link_paths": "network_links", "gpu_relationships": "gpus"}
    status = GraphStatus.MODELED_DISCONNECTED
    if query == "workload_allocation":
        status = GraphStatus.NOT_APPLICABLE
    elif query not in expected and query != "resources_links":
        raise ValueError(f"Unsupported dependency query: {query}")
    elif (query in expected and model.sections.get(resource_id) != expected[query]) or (
            query == "resources_links" and (resource_id not in model.endpoint_ports or other_id not in model.endpoint_ports)):
        status = GraphStatus.INSUFFICIENT_DATA
    elif query in ("node_gpus", "nic_ports"):
        section = "gpus" if query == "node_gpus" else "network_ports"
        related = {r for r in model.ownership.successors(resource_id) if model.sections[r] == section}
    elif query in ("gpu_nics", "gpu_relationships"):
        for edge in model.snapshot.topology_connections:
            endpoints = {edge.source_id, edge.target_id}
            if resource_id not in endpoints:
                continue
            other = next(iter(endpoints - {resource_id}))
            if query == "gpu_relationships" or (edge.connection_type.value == "pcie" and
                                                 model.sections[other] == "network_adapters"):
                related.add(other)
                relationships.add(edge.id)
    elif query == "link_paths":
        if paths is None:
            status = GraphStatus.INSUFFICIENT_DATA
        else:
            selected = [p for p in paths if resource_id in p.link_ids]
            related.update(r for p in selected for r in p.resource_ids if r != resource_id)
            if selected:
                relationships.add(resource_id)
    else:
        ports = set(model.endpoint_ports[resource_id])
        other_ports = set(model.endpoint_ports[other_id]) if other_id in model.endpoint_ports else set()
        for link in model.snapshot.network_links:
            for a, b in ((link.endpoint_a, link.endpoint_b), (link.endpoint_b, link.endpoint_a)):
                if a not in ports:
                    continue
                owner = model.port_owners[b]
                if query == "resources_links" and b in other_ports:
                    related.add(link.id)
                elif query == "nic_switches" and model.sections[owner] == "switches":
                    related.add(owner)
                elif query == "switch_dependencies":
                    related.update((a, b, owner))
                    if model.sections[owner] == "network_adapters":
                        related.update(model.ownership.predecessors(owner))
                else:
                    continue
                relationships.add(link.id)
    if related or relationships:
        status = GraphStatus.MODELED_CONNECTED
    explanation = ("No actual job allocation model is available." if status == GraphStatus.NOT_APPLICABLE else
                   "Explicit documented dependencies only; absence is not proof of physical independence.")
    return DependencyResult(
        analysis_id=analysis_id("dependency", model.snapshot.snapshot.id, query, resource_id, other_id,
                                timestamp, [p.model_dump() for p in paths or []]),
        analysis_type="dependency", resource_ids=[r for r in (resource_id, other_id) if r is not None],
        query=query, status=status, related_resource_ids=sorted(related), relationship_ids=sorted(relationships),
        paths=selected, supporting_evidence_ids=sorted({eid for p in selected for link in p.link_ids
                                                       for eid in model.link_evidence_ids.get(link, ())}),
        explanation=explanation, evaluated_at=timestamp,
        limitations=["Switch dependencies are directly attached modeled resources, not inferred downstream jobs.",
                     "Path dependency queries concern only supplied path witnesses."],
    )
