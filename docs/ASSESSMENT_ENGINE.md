# Cross-Layer Assessment Engine

## Standalone API

```python
from fabricwise.assessment import assess, load_assessment_request

request = load_assessment_request("examples/assessments/ready_workload.yaml")
result = assess(request.snapshot, request.policy, request.evidence,
                request.allocation, as_of=request.as_of,
                risk_policy=request.risk_policy)
print(result.model_dump_json(indent=2))
```

The six YAML requests embed their synthetic snapshot, policy, original
evidence, candidate, explicit timestamp and risk policy. JSON of identical shape
also works. The assessment engine itself collects no live external data; an optional local collector exports separate evidence.

## CandidateAllocation

Example (required lists, even if empty):

```yaml
id: candidate-01
workload_id: strict-roce-synthetic
gpu_ids: [gpu-0-0, gpu-0-1, gpu-1-0, gpu-1-1]
node_ids: [node-0, node-1]
nic_ids: [nic-0-0, nic-0-1, nic-1-0, nic-1-1]
fabric_ids: [fabric]
endpoints:
  - source: node-0
    destination: node-1
```

The candidate is **proposed**, not an actual running job or reservation.
Explicit IDs must exist with correct types. GPU and NIC owners must be selected
nodes; physical endpoint selectors must be selected node, selected NIC or
physical port of a selected NIC, with nonoverlapping port sets. Duplicate
resources and symmetric duplicate endpoint pairs are rejected. Wrong workload
ID and cross-node PCIe declarations are rejected. Unknown explicit IDs are input
errors (not an invented hardware failure); omitted required fields are errors.
Explicit empty selections remain empty; absence of relevant network data is
UNKNOWN, not implicitly replaced with all resources. The candidate overrides
legacy The policy engine policy resource scope for assessment only. The policy's explicit
assume_switch_forwarding flag is retained. Input objects are detached and
revalidated; no infrastructure modifications occur.

## Architecture and compute correlation

prepare_assessment validates the candidate, builds a detached graph, obtains
candidate-scoped modeled path witnesses, and derives evidence scope from
selected host NIC ports and the witnessed paths. Existing build_context
normalizes scoped evidence through the resolver, and creates the observed-status
overlay only under the explicit observed link-status policy. Existing graph
analyses are called again on the overlay when present. The policy engine registry evaluates
the resulting scope. The assessment correlates selected availability, memory,
explicit PCIe dependencies, fabric membership and endpoint coverage, then
identifies supported exposures and summarizes all findings.

GPU capacity and memory use exactly the same selected GPU IDs. Count and
physical capacity use The policy engine's rules, not duplicate algorithms. All selected GPUs
must be observed AVAILABLE for the cross-layer availability finding (a
candidate can contain more GPUs than required, but unavailable selected
GPUs cannot be hidden behind an adequate independent count). This finding
inherits the classification of compute.allocatable. Available memory is never
inferred from installed capacity. A known disagreement between resolved physical
capacity and inventory, or available memory exceeding known physical capacity,
adds UNKNOWN for cross.memory_consistency without discarding existing findings.
The policy engine's advisory default for free memory is preserved. No source is ranked or
chosen arbitrarily.

## Network correlation

The graph is filtered to explicit candidate fabric memberships (already
normalized by the graph builder), eligible switch ports, physical cables
with admitted endpoints, and selected NIC ports. Unselected NICs and explicitly
out-of-scope fabrics cannot provide a path. This is a read-only NetworkX
subgraph, not a separate path algorithm. Queries use existing connectivity,
redundancy and failure impact functions. Missing membership prevents a
conclusive modeled deficit when an eligible route may have been excluded.
Selected NICs must have applicable ports; a documented NIC entirely outside
selected fabrics contradicts membership; missing membership is UNKNOWN.

Only explicitly documented PCIe GPU/NIC pairs count, and both endpoints must
belong to the candidate. Missing selected GPU-to-NIC or selected NIC-to-GPU
relationships remain UNKNOWN, not hardware failure. Shared node ownership is
not a connection. Structural PCIe does not establish working RDMA; The policy engine
continues to check declared RDMA protocol/capability independently.

Explicit endpoint pairs must cover the selected GPU/NIC-owning nodes and
selected NICs must appear in bounded path witnesses. No unsupplied all-pairs
connectivity requirement is inferred. Negotiated speed is evaluated over
scoped selected NIC ports, their admitted incident cables, and the union of
bounded connectivity / redundancy witnesses. Both ends of relevant cables
are checked. Incomplete witness search with a speed requirement is UNKNOWN
for cross.speed_path_coverage (inherits network.speed classification).
A slow scoped witness contradicts this policy scope; it does not prove all
possible routes are slow. Observed DOWN on a relevant link generates an
advisory warning even when another possible modeled route remains. The policy
operational-connectivity result remains UNKNOWN unless applicable DOWN
evidence blocks modeled connectivity. No packet delivery, RoCE/InfiniBand
performance, routing, VLAN, ECMP or NCCL claim is made.

## Findings and risk policy

The policy engine's existing Finding model is reused unchanged. Requirement IDs are stable
finding IDs. Cross-layer IDs include:

- cross.selected_gpu_availability, cross.memory_consistency
- cross.gpu_nic, cross.fabric_membership, cross.endpoint_coverage,
  cross.speed_path_coverage, cross.observed_link_down
- cross.failure_domain_coverage, cross.blocking_risk_coverage
- cross.risk.* (a supported scoped exposure with component/endpoint identity)

All The policy engine findings remain visible. InfrastructureRisk includes supporting
finding ID(s), affected resource IDs, evidence IDs, explanation and semantics:
SUPPORTED_FINDING, EVIDENCE_GAP, or HYPOTHETICAL. Missing/stale/conflicting/
insufficient claim risks retain original evidence IDs; original source and
timestamps are in the attached policy evidence reports.

Rack sharing is based only on explicit rack_id. Domain sharing uses the
existing graph domain index and explicit declared domains; legacy unresolved
labels are not treated as proven common power membership. Sampled path sharing
of switches, cables or domain IDs is an exposure, not proof that all paths use
that component. Bounded single-component probes call analyze_failure; its
after-connectivity and exact before/after diversity results distinguish
hypothetical disconnection from reduced diversity with connectivity remaining.
When fabric membership is incomplete, negative probe conclusions are not
promoted to failure-exposure findings. The result retains full modeled impacts,
including inventory-level relationship IDs that may extend beyond the proposed
allocation. Risks identify selected endpoints and affected components, and
the original candidate IDs are retained for tracing.

RiskPolicy is optional: max_failure_probes defaults to 12 (0..64), with
deterministic ordering, explicit limit, and no all-components guarantee.
blocking_kinds may name shared_failure_domain, shared_rack, shared_switch,
shared_link, single_point_of_failure, reduced_redundancy. Supported exposure
warnings become mandatory failures only when their kind is explicitly blocked.
Incomplete review of blocking risks (e.g. limited probe budget or missing
declared domain/route coverage) stays UNKNOWN. The absence of detected risks
is never proof of independent power or no single points of failure. No
failure probability, financial impact or predicted hardware failure is supplied.

## Aggregation and investigation

NOT_READY if any mandatory finding FAILs; INDETERMINATE if no mandatory failure
but one or more mandatory findings are not PASS (or there are no mandatory
findings); READY only if every configured mandatory finding passes. All unknown
findings are retained even if another mandatory finding fails. Advisory warnings
and advisory unknowns alone do not block readiness. Recommendations are
deterministic finding-linked investigation instructions, ordered by mandatory
failure, mandatory unknown, advisory warning, then advisory unknown; stable
finding ID breaks ties. No automatic actions are executed.

The result includes deterministic assessment ID, explicit time, allocation
and workload IDs, summary counts, mandatory failures/unknowns, policy and
cross-layer findings, risks, recommendations, assumptions, limitations,
relevant resource/evidence IDs, full policy/evidence reports and modeled
failure impacts. READY is a workload-policy-scoped decision, not a physical
health certification.

## Example results

All six examples are synthetic. Inference READY is compute-only, not a live
network readiness claim. Strict training retains operational connectivity
UNKNOWN even with synthetic link-UP evidence. The shared-domain example explicitly
blocks shared failure domain risk. See the actual test results below.

| Example | Readiness | PASS | FAIL | WARNING | UNKNOWN |
|---|---|---:|---:|---:|---:|
| degraded_network_link | NOT_READY | 16 | 1 | 12 | 1 |
| incomplete_evidence | INDETERMINATE | 11 | 0 | 12 | 7 |
| insufficient_gpu_memory | NOT_READY | 16 | 1 | 12 | 2 |
| missing_gpu_nic_relationship | INDETERMINATE | 16 | 0 | 12 | 2 |
| ready_workload | READY | 7 | 0 | 0 | 0 |
| shared_failure_domain | NOT_READY | 17 | 1 | 12 | 1 |

## Compatibility and limitations

Model schema 0.2 and the policy, graph and evidence interfaces are retained. The assessment API supports a typed request and result. No external service,
database, scheduling, reservation or performance diagnosis. No operational
packet-delivery PASS exists in the current evidence contract: network policies
that require it retain mandatory UNKNOWN unless contradicted by applicable
DOWN evidence. The ready example is explicitly compute-only. Endpoint coverage
is not proof of all-to-all routing, and bounded search cannot certify every
alternative or every failure scenario. CLI integration implemented CLI/reporting as
described below; The alpha release does not change these contracts.

## CLI integration
The assessment engine APIs and input models are unchanged. The CLI supports embedded and
file-referencing requests and separate explicit input files. It binds the
same candidate and timestamp to the existing assess call. See
[CLI reference](CLI_REFERENCE.md) and [report formats](REPORT_FORMATS.md).
The independent report envelope omits raw payloads; the in-memory assessment
continues to preserve the original evidence.
