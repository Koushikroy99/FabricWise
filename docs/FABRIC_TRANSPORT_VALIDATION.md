# RoCEv2 and InfiniBand transport validation

FabricWise evaluates explicitly scoped, imported operational observations
against workload-defined transport policies. This is offline validation,
not hardware testing or live device configuration. It does not establish
end-to-end RDMA, traffic delivery, congestion behavior, or performance.

## RoCEv2

Add this optional block under `policy.workload.network`:

```yaml
roce_v2:
  dscp: 26
  priority: 3
  pfc_enabled: true
  ecn_enabled: true
  min_mtu_bytes: 9000
  max_age_seconds: 900
```

These are illustrative, workload-selected values, not universal network
settings or deployment recommendations. The policy can explicitly require
PFC or ECN enabled or disabled. MTU is a per-port observed value; use the
same MTU semantics across the selected inventory.

| Observed attribute | Resource | Unit | Measurement scope | Expected value |
|---|---|---|---|---|
| roce_dscp_priority | Physical network port | priority | dscp:26 | Integer 0–7 matching policy priority |
| roce_pfc_state | Physical network port | feature_state | priority:3 | ENABLED or DISABLED |
| roce_ecn_state | Physical network port | feature_state | dscp:26 | ENABLED or DISABLED |
| roce_mtu | Physical network port | bytes | omitted | Positive integer, at least the required MTU |

## InfiniBand

```yaml
infiniband:
  min_active_mtu_bytes: 4096
  require_subnet_manager: true
  max_age_seconds: 900
```

| Observed attribute | Resource | Unit | Measurement scope | Expected value |
|---|---|---|---|---|
| ib_port_state | Physical network port | ib_state | omitted | ACTIVE (DOWN, INIT and ARMED fail) |
| ib_active_mtu | Physical network port | bytes | omitted | Positive integer, at least the required active MTU |
| ib_subnet_manager_state | Fabric | feature_state | omitted | ENABLED; required only if configured |

Subnet-manager ENABLED means an observation reporting the fabric's subnet
manager presence/operating status under the source's documented semantics;
FabricWise does not discover, elect or verify the subnet manager itself.

## Evidence contract

All active checks automatically request observed evidence with the profile's
maximum age and the exact measurement scope listed above. Supply source and
timestamps. For example:

```yaml
- id: synthetic-pfc-port-1
  resource_id: nic-0-0-p-0
  attribute: roce_pfc_state
  value: ENABLED
  unit: feature_state
  evidence_type: observed
  source_id: synthetic-fixture
  observed_at: "2026-12-31T00:00:00Z"
  collected_at: "2026-12-31T00:00:00Z"
  measurement_scope: "priority:3"
```

Optional explicit evidence_requirements may restrict sources, require a
specific measurement method or shorten the maximum age. They cannot weaken
the evidence type, freshness window or class scope of these checks.

Missing, stale, conflicting, mis-scoped or malformed evidence stays UNKNOWN.
Applicable contrary evidence results in FAIL, subject to explicit policy
classification. The new requirements are mandatory by default. Evidence
records are retained in report provenance.

Select physical ports with explicit fabric IDs and matching declared
fabric technology/protocol. Empty or unresolved scopes are UNKNOWN, and
a contradictory declared transport or membership is FAIL. Assess RoCEv2
and native InfiniBand in separate requests. Integrated assessments derive
port scope from selected NICs and bounded modeled paths; these checks do
not certify all routes, queues, rails, or forwarding behavior.

## Reproducible synthetic requests

From the repository root with the CLI installed:

```bash
fabricwise assess --request examples/assessments/roce_v2_pfc_mismatch.yaml
fabricwise assess --request examples/assessments/infiniband_active_ports.yaml
```

| Scenario | Overall readiness | Transport findings |
|---|---|---|
| RoCEv2 PFC mismatch | NOT_READY | One scoped PFC state violates policy; other transport requirements pass |
| InfiniBand active ports | INDETERMINATE | Transport requirements pass, but existing end-to-end operational evidence remains unestablished |

These requests are included in the twelve-scenario CLI catalog and portable
console. Select them in either console or run them using the CLI. They use synthetic data, not measurements
of a real GPU cluster.

The profile fields and evidence vocabulary are additive to the alpha
schema 0.2; older strict parsers may reject new fields/normalized values.
Existing input requests without transport blocks continue to use existing
policy checks. Regenerate reports with the updated engine before comparing
assessment identities across versions.

## Not implemented

Continuous or remote collectors, PFC counters and pause-storm analysis, DCQCN tuning,
InfiniBand P_Key/SL and routing verification, NCCL performance testing,
physical certification, provisioning, and automated remediation remain
outside this implementation.

For optional host congestion thresholds and local evidence collection,
see [local hardware telemetry](LOCAL_TELEMETRY.md).

### Optional observed queue occupancy

The RoCEv2 congestion policy accepts `max_queue_occupancy_bytes` (nonnegative integer).
When enabled, every selected host NIC port in scope needs a fresh observed
`host_max_queue_occupancy_bytes` record with a supported byte unit, method
`queue_snapshot_max`, and scope `host-port`. The input is the maximum occupancy
of the sampled queues at that mapped host port, not a switch queue measurement.
The source must provide the precomputed maximum; no queue telemetry collector is
implied. Whole normalized bytes at or below the workload maximum pass.
Missing, stale, conflicting, nonintegral, or wrong-context evidence is unresolved.
Omission preserves previous reports and assessment identities.
The synthetic `roce_v2_queue_congestion` example illustrates an ECN-rate and queue
occupancy failure together. It makes no claim of observed production congestion,
root cause, or NCCL/collective performance.
