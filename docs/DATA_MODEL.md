# FabricWise data model — schema 0.2

Resources, explicit relationships, evidence, workload policies and assessment
outputs remain separate. GPU memory is optional and never defaulted to zero.
NIC RDMA capability is tri-state (true/false/unknown). Link operational speed
belongs in observed evidence rather than declared capability.

## Resource references

InfrastructureSnapshot validates IDs globally across top-level resources and
nested traffic classes (snapshot metadata is a separate identity domain).
Resource IDs must be nonblank, trimmed and unique. Optional references may be
null, but an empty string is not a valid foreign key. Nodes must reference
their cluster; a rack, if supplied, must belong to the same cluster. CPUs,
GPUs, software installations and network adapters must reference a Node.
Switch fabrics and fabric QoS profiles, if supplied, must exist.

NetworkPort.owner_id must refer to a NetworkAdapter or Switch matching
owner_type. Within the same owner and port_kind, port_number must be nonblank,
trimmed and unique. This prevents two exact physical port labels on a device
from masquerading as different endpoints. Labels are opaque and case-sensitive;
vendor aliases and distinct spellings such as "Eth1" and "Ethernet1" require
upstream normalization, not implicit matching.

## Physical versus logical interfaces

NetworkPort.port_kind is optional and defaults to physical for existing schema
0.2 inputs. Values: physical, logical, lag, virtual. NetworkLink represents an
ordinary point-to-point physical cable only. Each link terminates in two
different existing physical ports; each physical port may terminate at most
one ordinary cable in the snapshot. Duplicate and reversed duplicate links
are rejected. Multiple ports on one adapter or switch are supported.

Logical, LAG and virtual interface inventory is representable, but those
interfaces cannot be endpoints of NetworkLink. There is no logical adjacency
or LAG-membership model yet; do not encode them as physical cables.

## Accelerator relationships

TopologyConnection has explicit source_id, target_id and connection_type.
The snapshot validates both endpoint types and the supported relationship
matrix. PCIe and NUMA affinity are local to one Node in this schema; NVLink
requires two distinct GPU resources. No edge is inferred from shared device
ownership. NVSwitch is a recognized enum value but is rejected for now because
there is no explicit NVSwitch resource model.

See [Topology validation](TOPOLOGY_VALIDATION.md) for exact supported pairs,
examples and compatibility limits. The example topology is synthetic. The graph and workload policy engines consume this model.

## Additive graph schema fields

NetworkPort.fabric_id and NetworkLink.fabric_id are optional; if present
they must reference an existing NetworkFabric and agree with explicit
endpoint and switch declarations. Absence is not proof of fabric membership.

InfrastructureSnapshot.failure_domains contains explicit FailureDomain
resources (id, kind, member_ids). Supported member types: Cluster, Rack, Node,
CPU, GPU, NetworkAdapter, NetworkPort, NetworkLink, Switch, NetworkFabric.
IDs are global, lists are unique, unknown references are rejected. Nested
domain membership is unsupported. Membership propagates through ownership
and declared fabric scope in graph analysis. No power topology is inferred.

InfrastructureSnapshot.failure_domain_coverage is an optional list of unique
existing supported resources whose domain membership is explicitly attested
complete for the modeled analysis. Default empty means unknown. Existing
Switch.failure_domain_ids remain supported as legacy unresolved labels when
there is no explicit domain roster; with a roster, labels must reference it.
There is no inference of domain completeness from resource placement.

See [Graph Engine](GRAPH_ENGINE.md) for typed result contracts, forwarding
assumptions, bounded redundancy and evidence-overlay semantics.
