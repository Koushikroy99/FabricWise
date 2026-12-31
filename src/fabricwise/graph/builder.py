"""Typed inventory graph and separate cable/switch forwarding projection."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import networkx as nx

from fabricwise.evidence import ClaimRequest, ResolutionReport, resolve_evidence
from fabricwise.models.common import Resource
from fabricwise.models.compute import CPU, SoftwareInstallation
from fabricwise.models.evidence import Evidence
from fabricwise.models.gpu import GPU
from fabricwise.models.network import NetworkAdapter
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import EvidenceRequirement

from .failure_domains import DomainIndex, build_domain_index

Vertex = tuple[str, ...]


@dataclass(frozen=True)
class InfrastructureGraph:
    snapshot: InfrastructureSnapshot
    graph: nx.MultiDiGraph
    ownership: nx.DiGraph
    physical: nx.Graph
    sections: dict[str, str]
    endpoint_ports: dict[str, tuple[str, ...]]
    port_owners: dict[str, str]
    domains: DomainIndex
    evidence_report: ResolutionReport | None
    link_states: dict[str, str]
    link_evidence_ids: dict[str, tuple[str, ...]]
    negotiated_speed_bps: dict[str, Decimal | None]
    port_evidence_ids: dict[str, tuple[str, ...]]


def build_graph(
    snapshot: InfrastructureSnapshot, *,
    evidence: list[Evidence] | None = None,
    as_of: datetime | None = None,
    status_requirement: EvidenceRequirement | None = None,
    speed_requirement: EvidenceRequirement | None = None,
) -> InfrastructureGraph:
    """Build once from a detached, validated snapshot. Evidence is an optional overlay."""
    snapshot = InfrastructureSnapshot.model_validate(snapshot.model_dump(mode="python"))
    graph: nx.MultiDiGraph[str] = nx.MultiDiGraph()
    ownership: nx.DiGraph[str] = nx.DiGraph()
    physical: nx.Graph[Vertex] = nx.Graph()
    sections = {}
    resources: list[tuple[str, str, Resource]] = []
    for section in InfrastructureSnapshot.model_fields:
        items = getattr(snapshot, section)
        if section == "failure_domain_coverage" or not isinstance(items, list):
            continue
        resources.extend((item.id, section, item) for item in items)
    for resource_id, section, item in sorted(resources, key=lambda entry: entry[0]):
        sections[resource_id] = section
        graph.add_node(resource_id, resource_type=type(item).__name__, attributes=item.model_dump(mode="json"))
        ownership.add_node(resource_id)

    def owns(parent: str, child: str) -> None:
        graph.add_edge(parent, child, key=("ownership", parent, child), relationship="ownership")
        ownership.add_edge(parent, child)

    for rack in sorted(snapshot.racks, key=lambda r: r.id):
        owns(rack.cluster_id, rack.id)
    for node in sorted(snapshot.nodes, key=lambda r: r.id):
        owns(node.cluster_id, node.id)
        if node.rack_id:
            owns(node.rack_id, node.id)
    for group in (snapshot.cpus, snapshot.gpus, snapshot.software_installations, snapshot.network_adapters):
        for resource in sorted(group, key=lambda r: r.id):
            if not isinstance(resource, (CPU, GPU, SoftwareInstallation, NetworkAdapter)):
                raise TypeError("Unsupported node-owned resource type")
            owns(resource.node_id, resource.id)
    switches = {switch.id: switch for switch in snapshot.switches}
    effective_fabric = {
        p.id: p.fabric_id or (switches[p.owner_id].fabric_id if p.owner_id in switches else None)
        for p in snapshot.network_ports
    }
    # Carry a single explicit cable/endpoint fabric declaration to the two cable
    # ends as modeled scope; do not infer routing or merge different fabrics.
    link_fabric = {}
    for link in sorted(snapshot.network_links, key=lambda r: r.id):
        fabric = link.fabric_id or effective_fabric[link.endpoint_a] or effective_fabric[link.endpoint_b]
        link_fabric[link.id] = fabric
        if fabric:
            effective_fabric[link.endpoint_a] = fabric
            effective_fabric[link.endpoint_b] = fabric

    fabric_members: dict[str, set[str]] = defaultdict(set)
    for switch in snapshot.switches:
        if switch.fabric_id:
            fabric_members[switch.fabric_id].add(switch.id)
    endpoint_ports: dict[str, list[str]] = defaultdict(list)
    adapters = {a.id: a for a in snapshot.network_adapters}
    port_owners = {}
    for port in sorted(snapshot.network_ports, key=lambda r: r.id):
        owns(port.owner_id, port.id)
        port_owners[port.id] = port.owner_id
        fabric = effective_fabric[port.id]
        if fabric:
            fabric_members[fabric].add(port.id)
        if port.port_kind != "physical":
            continue
        vertex = ("port", port.id)
        physical.add_node(vertex)
        endpoint_ports[port.id].append(port.id)
        endpoint_ports[port.owner_id].append(port.id)
        if port.owner_id in adapters:
            endpoint_ports[adapters[port.owner_id].node_id].append(port.id)
        else:
            # A hub per modeled fabric, including a separate unknown group.
            # Switch transit edges are conditional on the query assumption.
            hub = ("switch", port.owner_id, fabric or "")
            physical.add_edge(vertex, hub)
    for link in sorted(snapshot.network_links, key=lambda r: r.id):
        a, b = link.endpoint_a, link.endpoint_b
        cable = ("link", link.id)
        physical.add_edge(("port", a), cable)
        physical.add_edge(cable, ("port", b))
        if (fabric := link_fabric[link.id]) is not None:
            fabric_members[fabric].add(link.id)
        for left, right in ((a, b), (b, a)):
            graph.add_edge(left, right, key=("physical", link.id),
                           relationship="physical", link_id=link.id, fabric_id=link_fabric[link.id])
    for edge in sorted(snapshot.topology_connections, key=lambda r: r.id):
        relationship = "affinity" if edge.connection_type.value == "numa_affinity" else "accelerator"
        for left, right in ((edge.source_id, edge.target_id), (edge.target_id, edge.source_id)):
            graph.add_edge(left, right, key=(relationship, edge.id), relationship=relationship,
                           connection_id=edge.id, connection_type=edge.connection_type.value)
    for fabric_id, member_ids in sorted(fabric_members.items()):
        for member in sorted(member_ids):
            graph.add_edge(fabric_id, member, key=("fabric", member), relationship="fabric_membership")
    domains = build_domain_index(snapshot, ownership, fabric_members)
    for domain_id, domain_members in sorted(domains.members.items()):
        if domain_id not in graph:
            # Legacy labels are not resource declarations; preserve on members,
            # but do not invent graph resource IDs.
            continue
        for member in sorted(domain_members):
            graph.add_edge(domain_id, member, key=("domain", member), relationship="failure_domain_membership")
    for node_id in graph:
        graph.nodes[node_id]["failure_domain_ids"] = sorted(domains.by_resource.get(node_id, frozenset()))
    for node in snapshot.nodes:
        endpoint_ports.setdefault(node.id, [])
    for adapter in snapshot.network_adapters:
        endpoint_ports.setdefault(adapter.id, [])
    for switch in snapshot.switches:
        endpoint_ports.setdefault(switch.id, [])
    # Logical ports are not valid physical endpoints.
    report = None
    states = {link.id: "UNKNOWN" for link in snapshot.network_links}
    evidence_ids = {}
    port_evidence_ids = {}
    speeds: dict[str, Decimal | None] = {port.id: None for port in snapshot.network_ports}
    if evidence is not None:
        if as_of is None or status_requirement is None:
            raise ValueError("Evidence requires explicit as_of and an observed status requirement")
        if status_requirement.required_type.value != "observed" or (
            speed_requirement is not None and speed_requirement.required_type.value != "observed"
        ):
            raise ValueError("Operational overlay requires observed evidence")
        requests = [ClaimRequest(resource_id=link.id, attribute="link_operational_status",
                                 requirement=status_requirement) for link in snapshot.network_links]
        if speed_requirement is not None:
            requests.extend(ClaimRequest(resource_id=p.id, attribute="negotiated_link_speed",
                                         requirement=speed_requirement) for p in snapshot.network_ports)
        report = resolve_evidence(snapshot, evidence, requests, as_of=as_of)
        by_id = {p.original.id: p for p in report.provenance}
        for result in report.results:
            if result.attribute == "negotiated_link_speed":
                port_evidence_ids[result.resource_id] = tuple(sorted(set(result.applicable_evidence_ids + result.excluded_evidence_ids)))
                if result.status.value == "CONSISTENT" and result.applicable_evidence_ids:
                    value = by_id[result.applicable_evidence_ids[0]].normalized_value
                    if isinstance(value, Decimal):
                        speeds[result.resource_id] = value
                continue
            evidence_ids[result.resource_id] = tuple(sorted(set(result.applicable_evidence_ids + result.excluded_evidence_ids)))
            if result.status.value == "CONSISTENT" and result.applicable_evidence_ids:
                states[result.resource_id] = str(by_id[result.applicable_evidence_ids[0]].normalized_value)
    return InfrastructureGraph(
        snapshot, nx.freeze(graph), nx.freeze(ownership), nx.freeze(physical),
        sections, {key: tuple(sorted(value)) for key, value in endpoint_ports.items()},
        port_owners, domains, report, states, evidence_ids, speeds, port_evidence_ids,
    )
