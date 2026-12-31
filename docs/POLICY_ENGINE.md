# Workload Policy Evaluation Engine

## Architecture

The bounded YAML/JSON loader is reused. The policy model adds optional scope,
QoS expectations, and per-requirement classifications. A detached
EvaluationContext revalidates the snapshot/policy, indexes the explicit
selection and canonical claims, resolves evidence with the existing resolver,
then obtains connectivity and redundancy from existing graph APIs. Graph
operational overlays are built only for an explicitly observed status
requirement. No graph algorithm, timestamp freshness test, conflict comparison
or domain algorithm is reimplemented.

A fixed registry of eight independently callable rules consumes this context.
Its definitions include IDs, requirement IDs, descriptions, evidence
dependencies, default classification and evaluation function. No policy code
execution or automatic plugin loading occurs. Results preserve evidence
provenance, graph results, evaluation timestamp and independent findings.
Timings are collected only by the benchmark, not inserted into deterministic
policy results.

## Quick start

```python
from datetime import UTC, datetime
from fabricwise.adapters.file_import import load_snapshot, load_evidence
from fabricwise.policies import load_policy, evaluate_policy

snapshot = load_snapshot("examples/clusters/policy_ready_cluster.yaml")
policy = load_policy("examples/policies/strict_roce_training.yaml")
records = load_evidence("examples/evidence/synthetic_policy_observations.yaml")
result = evaluate_policy(snapshot, policy, records,
                         as_of=datetime(2026, 12, 31, tzinfo=UTC))
print(result.model_dump_json(indent=2))
```

All sample observations are invented synthetic fixture inputs, not benchmark
results or real hardware measurements. The explicit time is a fixture date.

## Scope and classification

`workload.scope` selects Node IDs and GPU IDs (both optional, default all
documented nodes/GPUs; GPU IDs intersect the selected nodes), explicit physical
port IDs, physical link IDs, NIC adapter IDs (on selected nodes), and fabric
IDs. Network lists default empty, never silently all. Duplicate IDs and duplicate
endpoint pairs are rejected. Unknown/wrong-type resource references remain
unresolved; sufficient contradictions on valid selected resources may still
fail independent constraints. Endpoint pairs are explicit (source, destination);
switch forwarding must be explicitly enabled (false by default). The graph
may traverse modeled resources beyond the selected evidence/compute IDs:
scope is not a forwarding-corridor filter or job allocation.

Classifications map stable requirement IDs to MANDATORY or ADVISORY.
Defaults preserve old policies: active checks are mandatory except
`compute.memory_available` (advisory by default). Installed and allocatable
capacity are separate findings whenever required_gpu_count > 0. A configured
physical memory threshold also generates a separate available-memory finding;
set it mandatory if the workload explicitly requires available memory. An
endpoint pair or RDMA/redundancy requirement activates modeled and operational
connectivity findings. Missing endpoints yield UNKNOWN. A classification for
an unknown or inactive requirement is rejected by the policy API. A rule with
no active constraint returns no finding, never PASS for absence of a requirement.

| Status | Meaning |
|---|---|
| PASS | Applicable evidence supports the specific selected requirement |
| FAIL | Applicable evidence contradicts a mandatory requirement |
| WARNING | Demonstrated contradiction of an advisory requirement |
| UNKNOWN | Missing, stale, conflicting, unsupported or insufficient information |

An advisory UNKNOWN stays UNKNOWN; it is not automatically a warning or pass.
Summary includes counts for every state, mandatory failure/unknown requirement
IDs and advisory warning IDs. There is intentionally no overall_status.

## Rules and evidence

| Rule | Requirement IDs | Scope and meaning |
|---|---|---|
| FW-COMP-001 | compute.installed, compute.allocatable | Inventory count; separately, observed availability |
| FW-COMP-002 | compute.memory_capacity, compute.memory_available | Every selected GPU, physical and independently observed available bytes |
| FW-NET-001 | network.speed | Every explicitly selected physical port; observed negotiated bits/sec |
| FW-NET-002 | network.modeled_connectivity, network.operational_connectivity, network.fabric, network.rdma_protocol, network.rdma_capability | Endpoint pairs; selected fabric and adapter declarations |
| FW-NET-003 | network.redundancy | Graph witnesses and exact deficits for the selected diversity |
| FW-NET-004 | network.qos | Selected fabric's declared QoS profile against explicit expectations |
| FW-EVID-001 | evidence.freshness | Explicit semantic claims, resolver applicability/freshness results |
| FW-EVID-002 | evidence.conflicts | Explicit semantic claims, resolver comparability results |

Inventory count measures documented eligible GPU count; undocumented hardware
is not inferred. Allocatable capacity requires an explicit observed
`gpu_allocatable` evidence requirement, with exact AVAILABLE/UNAVAILABLE
values and absent or availability unit. A sufficient observed AVAILABLE lower
bound supports the requirement, not a reservation. A documented upper bound
below requested count contradicts it; otherwise missing availability remains
UNKNOWN. `gpu_memory_available` is observed bytes (same supported binary-unit
normalization as capacity). Physical memory uses inventory unless explicit
`gpu_memory_capacity` evidence is requested, in which case the resolver's
applicable result is used. This does not reconcile conflicting inventory and
telemetry representations or establish that allocatable GPUs and sufficient
memory refer to the same possible job placement; The assessment engine must handle cross-rule
correlation. Empty selected GPU set cannot establish a positive per-GPU
memory requirement. A known per-GPU violation is not hidden by unknowns.

Speed accepts only consistent observed negotiated link speed; no configured-speed,
capability or benchmark-throughput fallback. Explicit evidence policy controls
source, context, freshness threshold and evidence type. Omitting a claim policy
does not silently supply a universal age or trust rule.

Connectivity preserves graph assumptions and separate operational status. A
declared connected projection can PASS modeled connectivity; operational delivery
remains UNKNOWN even if all links report UP. If the graph reports
MODELED_BLOCKED_BY_OBSERVED_DOWN, the operational requirement is contradicted
within that model, not a measured real outage. Disconnected declared topology
FAILs the modeled requirement but does not prove actual live reachability.
Fabric type/protocol and RDMA-capability checks describe declarations, not a
working transport. RDMA required implies an explicitly declared RDMA protocol
(other than none) and capable selected NICs; without a more specific protocol
list, either modeled RDMA protocol is acceptable. Unsupported requested fabric
or protocol vocabulary yields UNKNOWN.

Redundancy consumes the graph result. A sufficient witnessed lower bound
supports the modeled requirement, only an exact deficit FAILs, and an
insufficient lower bound remains UNKNOWN. Existing schema's node diversity
is unsupported and returns UNKNOWN. No operational redundancy is inferred.

QoS checks compare the selected fabric's profile mode and traffic classes,
matched by exact DSCP set. Overlap or unequal matching set contradicts the
policy; absent class/profile or required nullable settings remain UNKNOWN.
PFC/ECN are compared only where explicitly requested. No universal lossless
or lossy recommendation, live QoS verification or performance inference.

Freshness/conflicts consume ResolutionStatus, applicable/excluded/conflicting
IDs and exclusion reasons. A currently applicable conflicting record group can
PASS the freshness check while conflict checking returns UNKNOWN. Existing
resolver decisions retain future, stale, missing and unsupported results.
All original records with source and collection timestamps remain in the
resolution report. Unselected claims are not assessed, except the graph's
explicit link-status overlay uses the entire graph under the same specified
status policy. No policy source preference is invented. An age limit of None
uses the existing no-expiry-window contract; set a concrete age when required.

## Examples (actual local evaluations)

Use the synthetic policy-ready cluster and observation file at
2026-12-31T00:00:00Z; hpc_mpi intentionally supplies no evidence.

| Policy | PASS | FAIL | WARNING | UNKNOWN |
|---|---:|---:|---:|---:|
| single_node_inference | 6 | 0 | 0 | 0 |
| distributed_training | 9 | 2 | 1 | 1 |
| hpc_mpi | 4 | 0 | 0 | 1 |
| strict_roce_training | 13 | 0 | 0 | 1 |

Distributed training requests 16 GPUs from four documented devices and also
requests 80 GiB while only 64 GiB available is observed; the advisory memory
requirement is a WARNING. The strict example has matching declared lossless QoS
but operational packet delivery is still UNKNOWN, even with synthetic UP
records. The inference example has no network requirement, so no operational
network verdict is produced.

## Limitations

The assessment engine now orchestrates integrated readiness for explicit candidate allocations,
requirements across selected paths, and overall verdict. No scheduler
integration, reservation, actual operational reachability PASS, GPU health,
driver compatibility, live RDMA, fabric performance or hardware validation is
implemented. No aggregation across all job participants or inference of
unselected path port speeds is performed. The caller must select relevant
network resources; selected fabric, ports, adapters and endpoint pairs are
independent input dimensions and not proof they constitute one workload path.
Topology and evidence algorithms remain the existing graph engine implementations.
See [Assessment Engine](ASSESSMENT_ENGINE.md) for how The assessment engine uses candidate scope,
correlates explicit PCIe dependencies and produces overall readiness while
retaining every independent The policy engine finding. This document describes The policy engine alone.
