# Workload policy schema 0.2 — The policy engine

Existing workload fields remain valid: id, name, type, compute, network and
evidence_requirements. The policy evaluation API additionally accepts optional
scope and classifications; network accepts optional qos. No universal
GPU, bandwidth, RoCE or PFC requirements are implied.

```yaml
schema_version: "0.2"
workload:
  id: example
  name: Synthetic example
  type: distributed_training
  compute:
    required_gpu_count: 4
    min_gpu_memory_bytes: 68719476736
  network:
    rdma_required: true
    allowed_fabrics: [ethernet]
    required_rdma_protocols: [roce_v2]
    min_link_speed_bps: 200000000000
    min_independent_paths: 2
    path_diversity: switch
    qos:
      roce_mode: lossless
      traffic_classes:
        - dscp_values: [26]
          pfc_enabled: true
          ecn_enabled: true
  scope:
    node_ids: [node-0, node-1]
    port_ids: [nic-0-0-p-0, nic-1-0-p-0]
    link_ids: [access-0-0, access-1-0]
    adapter_ids: [nic-0-0, nic-1-0]
    fabric_ids: [fabric]
    endpoints:
      - source: node-0
        destination: node-1
    assume_switch_forwarding: true
  evidence_requirements:
    negotiated_link_speed:
      required_type: observed
      max_age_seconds: 900
    gpu_allocatable:
      required_type: observed
      max_age_seconds: 60
  classifications:
    compute.installed: MANDATORY
    compute.allocatable: MANDATORY
    compute.memory_available: ADVISORY
    network.operational_connectivity: MANDATORY
```

Evidence claims support existing source and measurement context restrictions.
Use canonical attributes or one recognized alias, not duplicate aliases for
the same claim. Unknown attribute or unsupported node-diversity remains
UNKNOWN. Invalid typed policy inputs, duplicate keys, conflicting aliases,
unknown classification IDs and inactive classification overrides are rejected.
Use lists of explicit IDs for network checks; absent network selection is not
an implicit cluster-wide selection. All configured checks are mandatory by
default except the separate available-memory observation check (advisory).
The old adapter remains schema-only; the policy loader/evaluator enforces
classification semantics. See [Policy Engine](POLICY_ENGINE.md) for exact
requirement IDs, defaults, examples and status semantics.
