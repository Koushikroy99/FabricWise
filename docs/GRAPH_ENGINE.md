# Infrastructure Graph Engine

## Architecture

`build_graph(snapshot)` revalidates a detached snapshot and builds three graphs:

- A NetworkX **MultiDiGraph** of resources, keyed by stable IDs. Ownership is
  directed parent → child; explicitly declared physical, accelerator and NUMA
  connections are represented by reciprocal directed edges with stable keys.
  Physical links and topology connections retain their original IDs and are
  also addressable inventory resources. Fabric and failure-domain membership
  are separate edge types. A single simple graph would lose parallel and
  semantically different relations. Nested QoS classes are not path vertices.
- A directed ownership index for inventory dependencies and explicit domain
  membership expansion.
- A separate undirected physical projection: physical port vertices, one cable
  vertex per physical link, and one hypothetical forwarding hub per switch and
  fabric scope. Separate cables on distinct ports are never collapsed. The
  original graphs are structurally frozen; treat attributes as read-only.

No ownership, PCIe, NVLink, NUMA, logical interface, or LAG edge participates in
the physical projection. A Node or NIC selects its physical ports at a query
endpoint only, never as a transit device. A GPU is not a network endpoint:
its explicit PCIe relation is a dependency, not proof of a transport path.

### Forwarding assumptions and fabric boundaries

Default: no switch forwarding is assumed. A physically direct cable can be
modeled as connected, but a path requiring internal switch forwarding is
`OPERATIONAL_UNKNOWN`. Potential paths returned in this case are hypothetical.
Only with `assume_switch_forwarding=True` can ports sharing a switch and modeled
fabric scope use its internal hub. Undeclared scope is a separate unknown group;
the opt-in also hypothesizes forwarding within that group, not across known
fabric boundaries. This models a switching adjacency, NOT VLAN membership,
routing, ECMP, InfiniBand forwarding, packet delivery, or RDMA readiness.
The snapshot's absence of a modeled path does not prove no physical path exists.

An optional declared fabric on a cable or endpoint is associated with both ends
of that cable for modeled scope. Contradictory explicit declarations are rejected.
No inter-fabric routing is inferred.

## API example

```python
from datetime import UTC, datetime
from fabricwise.adapters.file_import import load_snapshot
from fabricwise.graph import (
    build_graph, analyze_connectivity, analyze_redundancy,
    analyze_failure, analyze_dependencies,
)

snapshot = load_snapshot("examples/clusters/redundant_leaf_spine.yaml")
model = build_graph(snapshot)
stamp = datetime(2026, 12, 31, tzinfo=UTC)
options = dict(as_of=stamp, assume_switch_forwarding=True)

connectivity = analyze_connectivity(model, "node-0", "node-1", **options)
redundancy = analyze_redundancy(
    model, "node-0", "node-1", path_diversity="switch",
    minimum_independent_paths=2, **options
)
impact = analyze_failure(model, "switch", "spine-0",
                         "node-0", "node-1", **options)
nics = analyze_dependencies(model, "gpu_nics", "gpu-0-0", as_of=stamp)
print(connectivity.model_dump_json(indent=2))
```

Results expose analysis IDs (stable query identifiers, not content signatures),
analysis types, selected resources, path witnesses, evidence IDs, assumptions,
limitations, explanation, and explicit UTC evaluation time. Unknown or
overlapping endpoint sets return `INSUFFICIENT_DATA`. Supported physical
endpoints are Node, NIC, Switch and physical NetworkPort.

## Connectivity and redundancy

Connectivity uses deterministic sorted graph insertion and bounded shortest
simple paths: at most 8 results by default, configurable 1–64. One additional
candidate establishes truncation. It does not enumerate every simple path.

Link-disjoint analysis uses an integral max-flow network with vertex splitting:
each physical cable has unit capacity. Switch-disjoint analysis also assigns
unit capacity to intermediate switch hubs, ensuring distinct cables as well.
With one hub per switch this gives an exact maximum count using Edmonds–Karp;
up to 64 witnesses are returned. Node and NIC endpoints may be shared by
definition. Intermediate switches, not endpoint ownership, constrain switch
diversity. A switch with multiple scoped hubs is a shared physical resource:
in that case switch diversity uses the bounded packing algorithm instead.

Failure-domain diversity requires explicit coverage for each path component
(ports, cables, switches, NICs; selected endpoint IDs themselves are excluded).
It is a set-packing problem: pairwise disjoint domain IDs **and** cable IDs.
The algorithm enumerates up to 32 candidate paths (configurable to 64) and
performs at most 20,000 branch search steps. Paths with uncovered or unresolved
membership cannot witness independence. A demonstrated policy threshold is
valid even when the total maximum is unknown. If bounded search or coverage
cannot establish a deficit, the status is `INSUFFICIENT_DATA` rather than a
false negative. `count_is_exact=False` means a lower bound, not a maximum.
With forwarding unknown, a deficit is conservatively indeterminate when
optimistic switching could allow paths.

`analyze_policy_redundancy` maps the existing NetworkRequirements
`min_independent_paths` and `path_diversity` fields, requiring both explicitly.
The supported diversity values are link, switch, failure_domain; the legacy
schema value node is not implemented by this graph API. No workload placement
is inferred. Redundancy statuses are MODELED_DIVERSITY_MET,
MODELED_DIVERSITY_NOT_MET, or INSUFFICIENT_DATA.

## Failure domains and hypothetical failures

Optional `failure_domains` entries have a globally unique ID, a kind (rack,
switch, network_adapter, power, fabric, other), and explicit member IDs.
Domain membership propagates through resource containment and declared fabric
membership. A domain kind is a label, not an automatic grouping rule.
`failure_domain_coverage` explicitly attests which resources have complete
modeled domain membership; an empty list means unknown. Membership lists alone
do not prove independence, and distinct racks do not prove distinct power.
Legacy switch domain labels without a domain roster are preserved but unresolved;
they cannot prove independence or be simulated as declared domains.

`analyze_failure` accepts link, nic, switch (leaf or spine), and failure_domain.
It safely projects away failed resources, contained ports, incident cables,
and explicitly affected topology connections. It compares before/after
connectivity and redundancy for **the selected endpoint pair**; it is not a
cluster-wide outage forecast. Lost path witnesses are baseline sampled paths
touching a removed component. Remaining witnesses are recomputed, not obtained
by merely filtering the baseline sample. Unknown failure targets raise an
actionable ValueError. Affected GPU relationships identify documented potential
dependencies; a failed cable does not itself prove a failed PCIe connection.

## Dependency queries

`analyze_dependencies(model, query, resource_id, as_of=...)` supports:
node_gpus, gpu_nics (documented PCIe), nic_ports (all inventory ports),
nic_switches (direct cables), resources_links (provide other_id; direct
cables), switch_dependencies (direct attachments and owning nodes),
link_paths (pass bounded path witnesses), gpu_relationships (explicit edges),
workload_allocation (NOT_APPLICABLE; there are no actual job allocations).
GraphStatus MODELED_CONNECTED/DISCONNECTED in dependency results means
documented relationships found/not found, not operational network status.

## Evidence integration

```python
from fabricwise.adapters.file_import import load_evidence
from fabricwise.models.workload import EvidenceRequirement

# Explicit policy, not a universal freshness requirement:
req = EvidenceRequirement(required_type="observed", max_age_seconds=60)
model = build_graph(snapshot, evidence=load_evidence("examples/evidence/synthetic_graph_status.yaml"),
                    as_of=stamp, status_requirement=req, speed_requirement=req)
```

The existing resolver now recognizes link_operational_status (NetworkLink
resource, exact UP/DOWN, unit absent or state). The existing negotiated_link_speed
attribute is still NetworkPort-scoped and normalized in bits/sec, independent
of configured speed and throughput. The complete resolution report preserves
the original evidence, conflicts, timestamps and excluded IDs. Overlay state
and negotiated speed are exposed separately from the inventory graph.
Only CONSISTENT observed values satisfying caller-specified policy enter the
overlay. Missing, stale, conflicting, invalid or otherwise insufficient evidence
becomes UNKNOWN/None. Rebuild the overlay to change evaluation time.

Connectivity never silently removes declared cables. Operational status is
OPERATIONAL_UNKNOWN unless excluding applicable observed DOWN links makes an
otherwise modeled-connected pair disconnected; then
MODELED_BLOCKED_BY_OBSERVED_DOWN is a modeled constraint, not a real outage.
Even all-UP cables do not prove packet reachability. Down links may be listed
from the global exclusion set in a blocked result; not all are necessarily causal.
Redundancy and failure analyses are structural; they do not count live
operational paths. Evidence IDs are carried with witnesses, not treated as proof.

## Synthetic examples

| Example | Selected endpoints | Modeled link diversity | Switch diversity |
|---|---|---:|---:|
| single_node_gpu | node-0, leaf-0-0 | 1 | 1 |
| two_node_roce | node-0, node-1 | 1 | 1 |
| redundant_leaf_spine | node-0, node-1 | 2 | 2 |
| shared_failure_domain | node-0, node-1 | 2 | 2 |
| disconnected_cluster | node-0, node-1 | 0 | 0 |

With explicit forwarding enabled, the shared-domain example demonstrates
only one failure-domain-independent path. The disconnected example is not
a prediction of any real outage. Removing either rail's spine in the
redundant example leaves one modeled link-disjoint path.

## Performance

Graph query cost depends on graph density, path bounds and failure-domain membership. Use the synthetic benchmark scripts to measure software performance on a controlled host; these are not network throughput tests.

## Compatibility and limitations

Input schema 0.2 includes additive optional fields. Explicit inconsistent fabric/domain references now fail
validation. Mixed legacy unresolved labels and a new declared domain roster
must be corrected. NetworkX is the only new dependency. No actual workload scheduling, LAG, VLAN, routing, switch pipeline, NVSwitch, dynamic telemetry collection, database or automated remediation.
