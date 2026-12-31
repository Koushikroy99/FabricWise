# Evidence Resolution Engine

FabricWise resolves explicitly requested claims using locally provided
infrastructure snapshots, evidence and workload evidence requirements. It is a
Python API, not a monitor, hardware diagnostic, scheduler or workload policy
evaluator. It never executes network or GPU tests, contacts external services,
or modifies infrastructure. All four examples are synthetic.

## Quick start

From the repository root with Python 3.12+ and dependencies installed:

```python
from datetime import UTC, datetime
from fabricwise.adapters.file_import import load_snapshot, load_policy, load_evidence
from fabricwise.evidence import ClaimRequest, resolve_evidence

snapshot = load_snapshot("examples/clusters/small_cluster.yaml")
policy = load_policy("examples/policies/distributed_training.yaml")
request = ClaimRequest(
    resource_id="nic-port-01",
    attribute="network_link_speed",
    requirement=policy.workload.evidence_requirements["network_link_speed"],
)
report = resolve_evidence(
    snapshot,
    load_evidence("examples/evidence/conflicting_evidence.yaml"),
    [request],
    as_of=datetime(2026, 12, 30, 8, 10, tzinfo=UTC),
)
print(report.model_dump_json(indent=2))
```

The as_of timestamp is mandatory and explicit. Resource selection is done by the
caller; the engine does not infer which nodes a workload will use. The existing
workload policy provides the evidence requirement; GPU count, minimum link
speed and other readiness constraints are not evaluated by this engine.

## Pipeline and interfaces

- file_import.py: bounded UTF-8 YAML/JSON documents, safe YAML loader, duplicate
  key rejection, no aliases, validated evidence envelope. The 2 MiB file limit
  and YAML depth limit of 64 are defensive bounds, not a full hostile-input
  sandbox. JSON parser recursion errors are reported as input errors.
- consistency.py: registered semantic attributes, explicit unit conversions,
  ClaimKey and group_evidence(), conflict detection for already comparable
  normalized values.
- freshness.py: evaluate_freshness() returns CURRENT, STALE, FUTURE or
  MISSING_TIMESTAMP. utc_time() validates and normalizes the evaluation instant.
- provenance.py: normalize_record() associates raw record with canonical
  value/unit and issues. unique_records() revalidates records and handles IDs.
- resolver.py: validates the snapshot again at entry, indexes registered resource
  sections, resolves requests, returns structured ResolutionReport.

The ClaimKey includes resource ID, canonical attribute, evidence type, canonical
unit, method and scope. group_evidence() exposes the structural grouping;
resolve_evidence() independently selects the same key dimensions plus source
and time applicability. Unknown attributes and incompatible units are excluded
rather than guessed. Different properties are not comparable. Evidence identity
is explicit; no aliases between different physical resource IDs are inferred.

### Registered attributes

| Canonical attribute | Canonical unit | Resource |
| --- | --- | --- |
| configured_link_speed | bits/sec | network port |
| negotiated_link_speed | bits/sec | network port |
| measured_throughput | bits/sec | network port or physical link |
| gpu_memory_capacity | bytes | GPU |
| gpu_memory_utilization | bytes | GPU (used memory in bytes, not percent) |
| measured_latency | seconds | network port or physical link |

Explicit aliases:
- network_link_speed and network.port.negotiated_speed_bps → negotiated_link_speed
- network.port.configured_speed_bps → configured_link_speed
- network.link.measured_throughput_bps → measured_throughput

No case folding, fuzzy matching or implicit semantic conversion is used.
A recognized alias does not erase the original attribute.

### Units

| Input | Canonical | Factor |
| --- | --- | --- |
| bits/sec, Kbps, Mbps, Gbps | bits/sec | 1, 10³, 10⁶, 10⁹ |
| bytes, KiB, MiB, GiB | bytes | 1, 1024, 1024², 1024³ |
| seconds, milliseconds | seconds | 1, 0.001 |

Units are case-sensitive, and distinct dimensions cannot mix. For example,
Gbps is not GBps. Numeric booleans, strings, negative and nonfinite quantities,
ambiguous and missing units are invalid. Normalization uses Decimal arithmetic
on parsed numeric values (not an implicit floating-point tolerance). Numeric
bounds are 50 significant digits and adjusted exponent magnitude at most 100.
YAML/JSON floating point inputs have already been parsed as Python floats;
precision that was lost during parsing cannot be reconstructed. JSON output
serializes normalized Decimal quantities as strings to avoid further precision
loss. Exact comparison is used; measurement tolerance is not yet supported.

## Freshness and comparability

- All timestamps must be timezone-aware; UTC is used for comparisons. Numeric
  epoch inputs and numeric strings are rejected; use explicit ISO 8601.
- collected_at later than as_of yields FUTURE even if observed_at is earlier.
  An observation later than collection is invalid at input.
- Observed and tested records must have observed_at; a recent collection time
  is not a replacement. Declared records can use collected_at if observation
  time is unavailable.
- A record is stale only when age is strictly greater than the policy
  max_age_seconds (exactly at the threshold is current).
- An omitted max_age_seconds sets no expiry cutoff, not infinite confidence.
  In that case records from different observation/reference times are not
  compared and the claim is INSUFFICIENT. With an explicit age threshold, current
  records inside the window are treated as comparable; a disagreement is a
  snapshot-window inconsistency, not proof that either source is erroneous.
  Rapidly changing metrics may require a tighter policy window or future
  time-series correlation.
- Evidence type and context must match the policy exactly. Tested evidence
  requires both measurement_method and measurement_scope. A benchmark of a
  different peer/direction/message size is not comparable; encode its full
  comparison scope explicitly in measurement_scope. Context-free observed and
  declared scalar records are supported for the narrow registered vocabulary.
- allowed_source_ids is an optional exact allowlist on EvidenceRequirement;
  absent means unrestricted, an empty list means no sources allowed. A source
  is not authenticated by having its name on the allowlist. There is no source
  ranking and no newest-record-wins rule.

Example policy requirement for a synthetic benchmark:

```yaml
required_type: tested
max_age_seconds: 900
measurement_method: rdma-test
measurement_scope: synthetic-port-a/b
allowed_source_ids: [synthetic-collector]
```

## Resolution results

| Status | Meaning |
| --- | --- |
| CONSISTENT | At least one applicable record, and all applicable normalized values agree. This is not proof of truth, performance or readiness. |
| CONFLICTING | Applicable, comparable values differ; every participating ID is listed and no winner is chosen. |
| STALE | All matching records are otherwise applicable but outside the age limit. |
| MISSING | No record exists for the requested recognized resource/attribute. |
| INSUFFICIENT | Invalid resource/attribute, unsupported units, wrong evidence type/context/source, missing/future timestamps, mixed exclusion causes or no comparable time window. |

Records unrelated to a requested resource/attribute are not considered
exclusions for that claim; they remain in report provenance. Excluded records
do not veto genuine applicable records, but their reasons remain visible.
Missing requirements are reported for missing, stale or insufficient results.
Invalid duplicate IDs with different record contents cause a clear input error,
never a result that selects one conflicting version.

Provenance stores a deep copy of each distinct original validated record
(including ID, resource, attribute, type, original value/unit, source IDs,
timestamp instants and context), normalization and validation issues. Object
keys are canonicalized and timestamp offsets converted to UTC; the original
source file is never modified. Identical duplicate records collapse to one
record; conflicting reuse fails rather than overwriting. This is not an
evidence signing or archival/raw-byte preservation system. All comparisons are
deterministically ordered by IDs and requested claim keys.

A conflicting example result excerpt (full report contains provenance):

```json
{
  "resource_id": "nic-port-01",
  "attribute": "negotiated_link_speed",
  "status": "CONFLICTING",
  "applicable_evidence_ids": ["synthetic-conflict", "synthetic-observed-1"],
  "excluded_evidence_ids": [],
  "exclusion_reasons": {},
  "conflicting_evidence_ids": ["synthetic-conflict", "synthetic-observed-1"],
  "missing_requirements": [],
  "explanation": "Comparable applicable evidence disagrees; no source was preferred.",
  "evaluated_at": "2026-12-30T08:10:00Z"
}
```

The fixture matrix, using the quick-start evaluation time and policy:

| File | Negotiated speed status |
| --- | --- |
| consistent_evidence.yaml | CONSISTENT (200 Gbps and 200000 Mbps) |
| conflicting_evidence.yaml | CONFLICTING (200 and 100 Gbps) |
| stale_evidence.yaml | STALE |
| missing_evidence.yaml | MISSING (only configured speed and throughput) |

In the consistent fixture, configured speed is 400 Gbps, observed negotiated
speed is 200 Gbps, and tested throughput is 190 Gbps. With explicit individual
claim requests, all three remain distinct facts; the engine cannot decide
whether the 200 Gbps speed is adequate for a workload.

## Limitations

- Fixed narrow attribute registry; no automatic adapter mapping, alias discovery,
  tolerance, statistical analysis, temporal-series tracking or trust scoring.
- A string test context is an explicit caller-supplied protocol identifier,
  not validation of benchmark methodology.
- Synthetic records may contain false statements. Consistency is not accuracy.
- No network path construction, packet reachability, topology failure-domain
  analysis, live GPU/RDMA diagnostics, or workload-readiness evaluation.
- Structural validation hardens topology references and physical-link cardinality without
  changing this engine; see [Topology validation](TOPOLOGY_VALIDATION.md).
  Full fabric membership, failure-domain and QoS validation remain separate work.
  Incomplete inventory remains unknown, not a claim of zero available GPUs.
- The alpha package retains schema 0.2. Local checks do not establish hosted CI or hardware readiness.

The graph engine adds a separate graph consumer. See [Graph Engine](GRAPH_ENGINE.md).
The registry supports link_operational_status on NetworkLink with exact UP/DOWN
values and absent or state unit. Negotiated speed remains port-scoped.
Observed operational state is not a topology mutation.
