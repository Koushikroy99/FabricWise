# Evidence model (schema 0.2)

An Evidence record describes a fact independently of infrastructure resources,
relationships, and workload requirements. It retains the source, ID, resource,
original attribute, original value and unit, evidence type (declared, observed,
tested), optional source record ID, observation and collection times. The
optional measurement_method and measurement_scope fields make context explicit.
The schema version remains 0.2; old valid examples still load.

Timestamps must be aware. Supply ISO 8601 date-times with explicit offsets or
Z; results normalize these instants to UTC. Observation must precede or equal
collection. Missing observed_at is retained, not invented. For observed or
tested evidence it is insufficient for freshness; declared evidence may use
collected_at as its documented reference time. The legacy is_stale boolean
helper is conservative: non-current records return True; new code uses the
typed freshness states instead.

Values must be finite JSON-compatible data, not executable objects. The
resolver only normalizes registered numeric attributes, and reports other
attributes or incompatible units as insufficient while retaining provenance.
Evidence IDs are unique; identical repetitions are idempotent, conflicting
reuse of an ID is rejected. Source IDs identify provenance, not authenticated
trust. Snapshot target validation occurs at resolution.

Evidence types are not interchangeable. Declared 400 Gbps does not establish
observed 400 Gbps, and benchmark throughput is a different metric. Policy
determines evidence type, age and optional source/context restrictions. No
arbitrary confidence score or hardware-readiness verdict is produced.

See [Evidence resolution](EVIDENCE_RESOLUTION.md) for the API and examples.

## The graph engine operational evidence

The link_operational_status attribute applies to a NetworkLink ID, with exact
UP/DOWN value and absent or state unit. A graph overlay requires an explicit
observed evidence policy and evaluation timestamp. See [Graph Engine](GRAPH_ENGINE.md).

## The policy engine GPU availability observations

The resolver additionally recognizes gpu_allocatable (exact AVAILABLE or
UNAVAILABLE; unit absent or availability) and gpu_memory_available (bytes,
existing binary unit conversions). Both use GPU resource IDs. The policy layer
requires observed evidence for these operational attributes. These are not
reservations or live hardware diagnostics. See [Policy Engine](POLICY_ENGINE.md).
