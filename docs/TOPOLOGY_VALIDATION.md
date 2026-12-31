# Topology validation

## Purpose and scope

Topology validation enforces typed endpoints, point-to-point cable cardinality, optional references, unique physical port identities and nested resource IDs.

Input is a declared inventory model, not proof of hardware reality. All
examples below are synthetic. No network access, GPU diagnostics, graph
analysis, routing inference or readiness verdict is implemented.

## Invalid topology examples

Validation rejects:

- A Cluster used as a PCIe endpoint.
- GPU-to-NIC NVLink and GPU-to-NIC NUMA edges.
- An NVSwitch connection without an NVSwitch resource.
- Duplicate cables with distinct IDs, reversed duplicates, and one port
  connected to multiple peers.
- A second record with the same owner and physical port number.
- An empty optional rack ID.

Missing GPU/NIC node references, incorrect port owner types, self-links,
self-topology edges and duplicate top-level IDs were already rejected.
The existing checks remain; additional tests make them explicit.

## Supported relationship matrix

Pairs are unordered for validation. Their source/target fields are preserved
as supplied. Both endpoints must resolve to existing top-level resources, be
distinct and satisfy the following narrow schema contract.

| Type | Accepted endpoint classes | Scope |
| --- | --- | --- |
| nvlink | GPU ↔ GPU | Explicit only; may span Nodes. No physical path, model compatibility or NVSwitch fabric inferred. |
| pcie | GPU ↔ GPU; GPU ↔ NetworkAdapter | Same Node; represents a declared local PCIe relationship, not proof of a direct physical wire. |
| numa_affinity | GPU ↔ CPU; NetworkAdapter ↔ CPU | Same Node; CPU endpoint represents declared NUMA affinity, not a measured NUMA distance. |
| nvswitch | None currently supported | Enum retained; validation rejects until explicit NVSwitch endpoints are modeled. |

Other pairings are invalid, including Cluster, Rack, Switch, fabric, port,
link, other topology edge, and software records as accelerator endpoints.
PCIe-to-CPU, NIC-to-NIC, CPU-to-CPU relations and disaggregated PCIe fabrics
are not presently represented by this narrow contract. They require explicit
future schema design rather than arbitrary endpoint acceptance. A GPU-to-GPU
NVLink relation across Nodes is not rejected merely for crossing a Node
boundary; it remains a declared relationship and cannot establish actual
cross-node transport, fabric scope or topology.

Example given GPU gpu-001 and adapter nic-001 on the same Node:

```yaml
topology_connections:
  - id: gpu-nic-relationship
    source_id: gpu-001
    target_id: nic-001
    connection_type: pcie
```

This is invalid with connection_type nvlink because a NIC is not a GPU. A
CPU must be explicitly inventoried for a NUMA affinity edge. The absence of
an edge is not proof that two resources are disconnected or incapable.

## Physical-port identity and cardinality

NetworkPort is an explicitly declared inventory object. Its owner_type is
network_adapter or switch, and owner_id must refer to the matching class.
Its resource ID must be globally unique. Each (owner_id, port_kind,
port_number) tuple is unique. Different owners may use the same port label,
and different ports on one adapter/switch may have independent cables.

port_kind values:

| Value | Can terminate NetworkLink? |
| --- | --- |
| physical (default) | Yes |
| logical | No |
| lag | No |
| virtual | No |

NetworkLink always represents an ordinary point-to-point physical cable.
It must connect two distinct existing physical ports, and no physical
port can be reused by another NetworkLink. Duplicates are detected using an
unordered pair of endpoint IDs. A distinct cable ID or reversing the endpoint
order does not make a duplicate valid.

### Valid dual-homed server

The following abbreviated topology assumes both NICs belong to Node node-001
and both switches exist.

```text
nic-01/port-1  -------- leaf-01/port-12
nic-02/port-1  -------- leaf-02/port-12
```

```yaml
network_ports:
  - {id: nic1-p1, owner_id: nic-01, owner_type: network_adapter, port_number: "1"}
  - {id: nic2-p1, owner_id: nic-02, owner_type: network_adapter, port_number: "1"}
  - {id: leaf1-p12, owner_id: leaf-01, owner_type: switch, port_number: "12"}
  - {id: leaf2-p12, owner_id: leaf-02, owner_type: switch, port_number: "12"}
network_links:
  - {id: cable-1, endpoint_a: nic1-p1, endpoint_b: leaf1-p12, media: ethernet}
  - {id: cable-2, endpoint_a: nic2-p1, endpoint_b: leaf2-p12, media: ethernet}
```

A dual-port NIC with distinct port_number values is also valid. A leaf-spine
fabric can have several independent cables between switches if every cable
has its own physical endpoints. This does not establish failure independence
or traffic reachability.

### Invalid cable examples

Given the valid dual-homed example, all these individual extra links would
be rejected:

```yaml
# Duplicate: same endpoint pair under a new ID.
- {id: duplicate, endpoint_a: nic1-p1, endpoint_b: leaf1-p12, media: ethernet}
# Reversed duplicate: same cable despite reversed endpoint order.
- {id: reversed, endpoint_a: leaf1-p12, endpoint_b: nic1-p1, media: ethernet}
# Port already occupied (even with a different peer).
- {id: reuse, endpoint_a: nic1-p1, endpoint_b: leaf2-p12, media: ethernet}
# Self-connected port.
- {id: self, endpoint_a: nic1-p1, endpoint_b: nic1-p1, media: ethernet}
```

A logical/LAG/virtual port may exist in inventory without any cable. Example:

```yaml
- id: leaf1-bond
  owner_id: leaf-01
  owner_type: switch
  port_number: Port-Channel1
  port_kind: lag
```

Do not add a NetworkLink terminating at leaf1-bond; encode only actual
physical member cables as NetworkLinks. LAG membership itself has no model
yet. Similarly, represent breakout connectivity only as independently
inventoried physical lanes/ports with unique identities; a single parent
connector cannot terminate several ordinary cables in this schema.

## Compatibility decisions

- schema_version stays "0.2"; existing valid physical-port YAML/JSON without
  port_kind continues to load as physical. Newly serialized snapshots include
  port_kind, which older strict readers may reject. This is backward-reading
  compatibility, not forward compatibility with older software.
- Existing inputs using NetworkPort for a logical interface must explicitly
  set the correct kind and remove physical cable records ending at it. Inputs
  previously accepted despite invalid endpoint types, duplicate port labels,
  duplicate resource IDs or cable reuse are now intentionally rejected.
- The NVSwitch enum is retained for vocabulary compatibility, but relationships
  using it no longer silently validate without a supported endpoint resource.
- Nested traffic classes have unique Resource IDs, not graph vertices.
  Snapshot metadata has a separate identity domain.
- Null optional references remain accepted. Empty values are errors.
- The Evidence Resolution Engine implementation is unchanged. Its existing
  boundary revalidation automatically benefits from these structural checks.
- No new dependency or distribution version change was introduced.

## Validation boundary and limitations

Resource IDs and port labels are exact, trimmed strings. Distinct spellings
of the same actual hardware connector are not automatically resolved; adapters
must supply canonical identities. The model cannot independently detect
incorrectly labeled logical interfaces, actual cable placement, breakout
mapping, chassis/line-card identity or real link state. Failure domains, full
fabric/port membership, NVSwitch, PCIe switch hierarchy, NUMA domain objects,
cross-fabric scope, QoS and numeric validation are not fully modeled. Multiple
explicit accelerator edge records between the same endpoints are not collapsed
or interpreted as independent bandwidth; The graph retains parallel accelerator relations without inferring redundancy.

Pydantic models and lists are mutable. validate_assignment does not
automatically revalidate all parent relations on nested mutations. Before
graph construction or other trust boundaries, reconstruct via
InfrastructureSnapshot.model_validate(snapshot.model_dump(mode="python")).
The resolver already uses this pattern. Revalidation rejects stale invalid
topology rather than repairing it.

## Regression and readiness

Run from the repository root:

```bash
python -m pytest -q tests/models/test_topology_validation.py
python -m pytest -q
ruff check .
```

The added suite verifies both positive and negative cases, including
typed resource references, supported endpoint pairs in either orientation,
locality, duplicate/reversed/self/multi-peer physical links, duplicate port
identity, nonphysical endpoints, schema defaults, mutation revalidation,
explicit-only topology, multiple ports, dual-homed servers and leaf-spine
topologies. Existing model/evidence tests are preserved.

The typed graph retains physical links, ownership and affinity as distinct edge classes. Modeled path redundancy does not prove actual forwarding or hardware health.
