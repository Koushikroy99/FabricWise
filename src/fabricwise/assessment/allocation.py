"""Explicit proposed allocations, never inferred running jobs or reservations."""
from pydantic import Field, model_validator

from fabricwise.models.common import Resource
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import EndpointPair


class CandidateAllocation(Resource):
    workload_id: str = Field(min_length=1)
    gpu_ids: list[str]
    node_ids: list[str]
    nic_ids: list[str]
    fabric_ids: list[str]
    endpoints: list[EndpointPair] = Field(max_length=64)

    @model_validator(mode="after")
    def validate_selection(self):
        if self.id != self.id.strip() or not self.id.strip() or self.workload_id != self.workload_id.strip() or not self.workload_id.strip():
            raise ValueError("Allocation and workload IDs must be nonblank and trimmed")
        for name in ("gpu_ids", "node_ids", "nic_ids", "fabric_ids"):
            ids = getattr(self, name)
            if len(set(ids)) != len(ids) or any(not i.strip() or i != i.strip() for i in ids):
                raise ValueError(f"{name} must contain unique nonblank trimmed IDs")
        pairs = [tuple(sorted((p.source, p.destination))) for p in self.endpoints]
        if len(set(pairs)) != len(pairs):
            raise ValueError("Duplicate endpoint pair")
        return self


def validate_allocation(snapshot: InfrastructureSnapshot, allocation: CandidateAllocation,
                        *, workload_id: str) -> CandidateAllocation:
    """Return canonical detached selection; invalid explicit references are input errors."""
    snapshot = InfrastructureSnapshot.model_validate(snapshot.model_dump(mode="python"))
    a = CandidateAllocation.model_validate(allocation.model_dump(mode="python"))
    if a.workload_id != workload_id:
        raise ValueError("Allocation workload ID does not match policy")
    nodes = {n.id for n in snapshot.nodes}
    gpus = {g.id: g.node_id for g in snapshot.gpus}
    nics = {n.id: n.node_id for n in snapshot.network_adapters}
    fabrics = {f.id for f in snapshot.fabrics}
    ports = {p.id: p.owner_id for p in snapshot.network_ports if p.port_kind == "physical"
             and p.owner_type == "network_adapter"}
    for label, ids, inventory in (("node", a.node_ids, nodes), ("GPU", a.gpu_ids, gpus),
                                  ("NIC", a.nic_ids, nics), ("fabric", a.fabric_ids, fabrics)):
        if missing := set(ids) - set(inventory):
            raise ValueError(f"Unknown {label} IDs: {sorted(missing)}")
    for label, ids, inventory in (("GPU", a.gpu_ids, gpus), ("NIC", a.nic_ids, nics)):
        if outside := {i for i in ids if inventory[i] not in a.node_ids}:
            raise ValueError(f"{label} resources belong to unselected nodes: {sorted(outside)}")
    endpoints = set(a.node_ids) | set(a.nic_ids) | {p for p, owner in ports.items() if owner in a.nic_ids}
    for pair in a.endpoints:
        if missing := {pair.source, pair.destination} - endpoints:
            raise ValueError(f"Unknown or unselected network endpoints: {sorted(missing)}")
        def endpoint_ports(endpoint):
            if endpoint in ports:
                return {endpoint}
            return {p for p, nic in ports.items() if nic in a.nic_ids and
                    (nic == endpoint or nics[nic] == endpoint)}
        if endpoint_ports(pair.source) & endpoint_ports(pair.destination):
            raise ValueError("Endpoint selectors overlap on candidate physical ports")
    return CandidateAllocation(id=a.id, workload_id=a.workload_id, gpu_ids=sorted(a.gpu_ids),
                               node_ids=sorted(a.node_ids), nic_ids=sorted(a.nic_ids),
                               fabric_ids=sorted(a.fabric_ids),
                               endpoints=[EndpointPair(source=x, destination=y)
                                          for x, y in sorted(tuple(sorted((p.source, p.destination))) for p in a.endpoints)])
