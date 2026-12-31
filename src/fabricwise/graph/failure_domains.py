"""Explicit failure-domain scope expansion and hypothetical failure analysis."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import networkx as nx

from fabricwise.models.snapshot import InfrastructureSnapshot

if TYPE_CHECKING:
    from .builder import InfrastructureGraph


@dataclass(frozen=True)
class DomainIndex:
    members: Mapping[str, frozenset[str]]
    by_resource: Mapping[str, frozenset[str]]
    coverage: frozenset[str]
    unresolved: frozenset[str]


def build_domain_index(
    snapshot: InfrastructureSnapshot, ownership: nx.DiGraph, fabric_members: dict[str, set[str]],
) -> DomainIndex:
    """Propagate declared domains through containment and declared fabric scope."""
    direct = {domain.id: set(domain.member_ids) for domain in snapshot.failure_domains}
    unresolved = set()
    for switch in snapshot.switches:
        for domain_id in switch.failure_domain_ids:
            if domain_id not in direct:
                unresolved.add(domain_id)
                direct[domain_id] = set()
            direct[domain_id].add(switch.id)
    expanded = {}
    expanded_count = 0
    by_resource: dict[str, set[str]] = defaultdict(set)
    for domain_id, member_ids in sorted(direct.items()):
        members = set(member_ids)
        for resource_id in member_ids:
            members.update(fabric_members.get(resource_id, set()))
        for resource_id in tuple(members):
            if resource_id in ownership:
                members.update(nx.descendants(ownership, resource_id))
        expanded_count += len(members)
        if expanded_count > 250_000:
            raise ValueError("Expanded failure-domain membership exceeds analysis budget")
        expanded[domain_id] = frozenset(members)
        for resource_id in members:
            by_resource[resource_id].add(domain_id)
    return DomainIndex(
        expanded, {key: frozenset(value) for key, value in by_resource.items()},
        frozenset(snapshot.failure_domain_coverage), frozenset(unresolved),
    )


def affected_resources(
    model: "InfrastructureGraph", failure_type: Literal["link", "nic", "switch", "failure_domain"],
    resource_id: str,
) -> frozenset[str]:
    """Return removed declared resources; never edit the inventory graph."""
    expected = {"link": "network_links", "nic": "network_adapters", "switch": "switches"}
    if failure_type == "failure_domain":
        if resource_id not in model.domains.members or resource_id in model.domains.unresolved:
            raise ValueError(f"Unknown or undeclared failure domain: {resource_id}")
        removed = set(model.domains.members[resource_id])
    elif failure_type in expected and model.sections.get(resource_id) == expected[failure_type]:
        removed = {resource_id}
    else:
        raise ValueError(f"Unknown or incompatible failure target: {failure_type}/{resource_id}")
    for resource in tuple(removed):
        if resource in model.ownership:
            removed.update(nx.descendants(model.ownership, resource))
    for link in model.snapshot.network_links:
        if link.endpoint_a in removed or link.endpoint_b in removed:
            removed.add(link.id)
    for edge in model.snapshot.topology_connections:
        if edge.source_id in removed or edge.target_id in removed:
            removed.add(edge.id)
    return frozenset(removed)


def analyze_failure(model: "InfrastructureGraph", failure_type: Literal["link", "nic", "switch", "failure_domain"],
                    resource_id: str, source: str, destination: str, *, as_of,
                    assume_switch_forwarding=False, minimum_independent_paths=2, path_diversity="link"):
    """Compare a selected endpoint pair before and after a hypothetical failure."""
    from .connectivity import analyze_connectivity
    from .redundancy import analyze_redundancy
    from .results import FailureImpactResult, analysis_id

    removed = affected_resources(model, failure_type, resource_id)
    kwargs = dict(as_of=as_of, assume_switch_forwarding=assume_switch_forwarding)
    before = analyze_connectivity(model, source, destination, **kwargs)
    after = analyze_connectivity(model, source, destination, removed=removed, **kwargs)
    policy = dict(minimum_independent_paths=minimum_independent_paths, path_diversity=path_diversity)
    red_before = analyze_redundancy(model, source, destination, **kwargs, **policy)
    red_after = analyze_redundancy(model, source, destination, removed=removed, **kwargs, **policy)
    lost = [p for p in before.paths if removed.intersection(p.resource_ids)]
    changed = (lost or before.status != after.status or
               red_before.independent_path_count != red_after.independent_path_count or
               red_before.status != red_after.status)
    affected = sorted({source, destination} if changed else {source, destination} & removed)
    impacted_nics = {model.port_owners[p] for link in model.snapshot.network_links if link.id in removed
                     for p in (link.endpoint_a, link.endpoint_b)
                     if model.sections[model.port_owners[p]] == "network_adapters"}
    relations = sorted(edge.id for edge in model.snapshot.topology_connections
                       if edge.id in removed or {edge.source_id, edge.target_id} & impacted_nics)
    return FailureImpactResult(
        analysis_id=analysis_id("failure", before.analysis_id, failure_type, resource_id, red_before.analysis_id),
        analysis_type="failure_impact", resource_ids=sorted({source, destination, resource_id}),
        status=after.status, failed_resource_id=resource_id, failure_type=failure_type,
        removed_resource_ids=sorted(removed), affected_endpoint_ids=affected,
        potentially_affected_gpu_relationship_ids=relations, lost_paths=lost,
        remaining_paths=after.paths, paths=after.paths, before=before, after=after,
        redundancy_before=red_before, redundancy_after=red_after,
        supporting_evidence_ids=sorted(set(before.supporting_evidence_ids + after.supporting_evidence_ids)),
        assumptions=before.assumptions, limitations=[*before.limitations,
            "Only the selected endpoint pair is assessed; lost/remaining paths are bounded witnesses.",
            "GPU relationships are potentially affected dependencies, not measured hardware failures."],
        explanation=f"Hypothetical removal of {resource_id}: {before.status} -> {after.status}; "
                    f"independent paths {red_before.independent_path_count} -> {red_after.independent_path_count}.",
        evaluated_at=before.evaluated_at,
    )
