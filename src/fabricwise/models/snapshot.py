from collections.abc import Sequence
from typing import Literal, Self, TypeVar

from pydantic import Field, model_validator

from .common import Resource, SnapshotMetadata, StrictModel
from .compute import CPU, Cluster, Node, Rack, SoftwareInstallation
from .failure_domain import FailureDomain
from .gpu import GPU
from .network import (
    NetworkAdapter,
    NetworkFabric,
    NetworkLink,
    NetworkPort,
    QoSProfile,
    Switch,
)
from .topology import TopologyConnection

_ResourceT = TypeVar("_ResourceT", bound=Resource)


class InfrastructureSnapshot(StrictModel):
    schema_version: Literal["0.2"]
    snapshot: SnapshotMetadata
    clusters: list[Cluster] = Field(default_factory=list)
    racks: list[Rack] = Field(default_factory=list)
    nodes: list[Node] = Field(default_factory=list)
    cpus: list[CPU] = Field(default_factory=list)
    gpus: list[GPU] = Field(default_factory=list)
    software_installations: list[SoftwareInstallation] = Field(default_factory=list)
    network_adapters: list[NetworkAdapter] = Field(default_factory=list)
    network_ports: list[NetworkPort] = Field(default_factory=list)
    switches: list[Switch] = Field(default_factory=list)
    network_links: list[NetworkLink] = Field(default_factory=list)
    fabrics: list[NetworkFabric] = Field(default_factory=list)
    qos_profiles: list[QoSProfile] = Field(default_factory=list)
    topology_connections: list[TopologyConnection] = Field(default_factory=list)
    failure_domains: list[FailureDomain] = Field(default_factory=list)
    failure_domain_coverage: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        groups: list[Sequence[Resource]] = [
            self.clusters, self.racks, self.nodes, self.cpus, self.gpus,
            self.software_installations, self.network_adapters, self.network_ports,
            self.switches, self.network_links, self.fabrics, self.qos_profiles,
            self.topology_connections, self.failure_domains,
        ]
        resources = [obj for group in groups for obj in group]
        # Nested traffic classes have Resource IDs too, but are not graph endpoints.
        nested = [tc for profile in self.qos_profiles for tc in profile.traffic_classes]
        ids = [obj.id for obj in [*resources, *nested]]
        if any(not value or value != value.strip() for value in ids):
            raise ValueError("Resource IDs must be nonblank and trimmed")
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate resource IDs are forbidden across all types")
        lookup = {obj.id: obj for obj in resources}

        def ref(target: str, cls: type[_ResourceT] | tuple[type[_ResourceT], ...], label: str) -> _ResourceT:
            item = lookup.get(target)
            if not isinstance(item, cls):
                raise ValueError(f"{label}: unknown or incorrect resource reference {target!r}")  # noqa: TRY004
            return item

        for rack in self.racks:
            ref(rack.cluster_id, Cluster, rack.id)
        for node in self.nodes:
            ref(node.cluster_id, Cluster, node.id)
            if node.rack_id is not None:
                rack = ref(node.rack_id, Rack, node.id)
                if rack.cluster_id != node.cluster_id:
                    raise ValueError(f"{node.id}: rack belongs to another cluster")
        for group in (self.cpus, self.gpus, self.software_installations, self.network_adapters):
            for obj in group:
                if not isinstance(obj, (CPU, GPU, SoftwareInstallation, NetworkAdapter)):
                    raise TypeError("Unsupported node-owned resource")
                ref(obj.node_id, Node, obj.id)
        for switch in self.switches:
            if switch.fabric_id is not None:
                ref(switch.fabric_id, NetworkFabric, switch.id)

        port_labels: set[tuple[str, str, str]] = set()
        for port in self.network_ports:
            owner_class = NetworkAdapter if port.owner_type == "network_adapter" else Switch
            ref(port.owner_id, owner_class, port.id)
            key = (port.owner_id, port.port_kind, port.port_number)
            if not port.port_number or port.port_number != port.port_number.strip():
                raise ValueError(f"{port.id}: port number must be nonblank and trimmed")
            if key in port_labels:
                raise ValueError(
                    f"{port.id}: duplicate {port.port_kind} port number "
                    f"{port.port_number!r} on owner {port.owner_id!r}"
                )
            port_labels.add(key)

        for port in self.network_ports:
            if port.fabric_id is not None:
                ref(port.fabric_id, NetworkFabric, port.id)
            owner = lookup[port.owner_id]
            if isinstance(owner, Switch) and owner.fabric_id and port.fabric_id and owner.fabric_id != port.fabric_id:
                raise ValueError(f"{port.id}: port and switch fabric declarations disagree")
        for link in self.network_links:
            if link.fabric_id is not None:
                ref(link.fabric_id, NetworkFabric, link.id)
        self._validate_physical_links(lookup)
        for link in self.network_links:
            declarations = {link.fabric_id}
            for endpoint in (link.endpoint_a, link.endpoint_b):
                port = ref(endpoint, NetworkPort, link.id)
                declarations.add(port.fabric_id)
                owner = lookup[port.owner_id]
                if isinstance(owner, Switch):
                    declarations.add(owner.fabric_id)
            if len(declarations - {None}) > 1:
                raise ValueError(f"{link.id}: conflicting fabric declarations on physical link")
        supported_members = (Cluster, Rack, Node, CPU, GPU, NetworkAdapter, NetworkPort, NetworkLink, Switch, NetworkFabric)
        for domain in self.failure_domains:
            for member in domain.member_ids:
                ref(member, supported_members, domain.id)
        if len(self.failure_domain_coverage) != len(set(self.failure_domain_coverage)):
            raise ValueError("Duplicate failure-domain coverage IDs")
        for member in self.failure_domain_coverage:
            ref(member, supported_members, "failure_domain_coverage")
        for switch in self.switches:
            if len(switch.failure_domain_ids) != len(set(switch.failure_domain_ids)):
                raise ValueError(f"{switch.id}: duplicate failure-domain IDs")
            for domain_id in switch.failure_domain_ids:
                if not domain_id or domain_id != domain_id.strip():
                    raise ValueError(f"{switch.id}: invalid failure-domain ID")
                if self.failure_domains or domain_id in lookup:
                    ref(domain_id, FailureDomain, switch.id)
        for fabric in self.fabrics:
            if fabric.qos_profile_id is not None:
                ref(fabric.qos_profile_id, QoSProfile, fabric.id)
        for connection in self.topology_connections:
            source = ref(connection.source_id, Resource, connection.id)
            target = ref(connection.target_id, Resource, connection.id)
            connection.validate_endpoints(source, target)
        return self

    def _validate_physical_links(self, lookup: dict[str, Resource]) -> None:
        used_ports: dict[str, str] = {}
        endpoint_pairs: dict[tuple[str, str], str] = {}
        for link in self.network_links:
            a = lookup.get(link.endpoint_a)
            b = lookup.get(link.endpoint_b)
            if not isinstance(a, NetworkPort) or not isinstance(b, NetworkPort):
                raise ValueError(  # noqa: TRY004
                    f"{link.id}: both endpoints must reference existing NetworkPorts"
                )
            if a.id == b.id:
                raise ValueError(f"{link.id}: link cannot connect a port to itself")
            for port in (a, b):
                if port.port_kind != "physical":
                    raise ValueError(
                        f"{link.id}: port {port.id!r} is {port.port_kind}, not physical"
                    )

            pair = (min(a.id, b.id), max(a.id, b.id))
            if pair in endpoint_pairs:
                raise ValueError(
                    f"{link.id}: duplicate physical link with {endpoint_pairs[pair]!r} "
                    f"between ports {pair[0]!r} and {pair[1]!r}"
                )
            for port in (a, b):
                if port.id in used_ports:
                    raise ValueError(
                        f"{link.id}: physical port {port.id!r} is already connected "
                        f"by link {used_ports[port.id]!r}"
                    )
            endpoint_pairs[pair] = link.id
            used_ports[a.id] = link.id
            used_ports[b.id] = link.id
