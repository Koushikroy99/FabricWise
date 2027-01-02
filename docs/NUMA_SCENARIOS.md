# NUMA locality examples

All observations here are fictional demonstration fixtures. These counts are GPU-to-NIC pair classifications, not measured traffic, bandwidth, or physical validation. Unavailable evidence is not inferred from a device ID or layout.

| Scenario | Same NUMA | Cross NUMA | Unresolved pairs | Screenshot |
|---|---:|---:|---:|---|
| `atlas_roce` | 3 | 1 | 0 | [View](../console/screenshots/numa-scenarios/atlas_roce.png) |
| `orion_hpc` | 4 | 0 | 0 | [View](../console/screenshots/numa-scenarios/orion_hpc.png) |
| `meridian_ai` | 1 | 1 | 0 | [View](../console/screenshots/numa-scenarios/meridian_ai.png) |
| `qualification_pass` | 4 | 0 | 0 | [View](../console/screenshots/numa-scenarios/qualification_pass.png) |
| `qualification_fail` | 4 | 0 | 0 | [View](../console/screenshots/numa-scenarios/qualification_fail.png) |
| `qualification_missing` | 4 | 0 | 0 | [View](../console/screenshots/numa-scenarios/qualification_missing.png) |
| `ready_workload` | 0 | 0 | 0 | [View](../console/screenshots/numa-scenarios/ready_workload.png) |
| `insufficient_gpu_memory` | 0 | 0 | 4 | [View](../console/screenshots/numa-scenarios/insufficient_gpu_memory.png) |
| `missing_gpu_nic_relationship` | 0 | 0 | 3 | [View](../console/screenshots/numa-scenarios/missing_gpu_nic_relationship.png) |
| `degraded_network_link` | 0 | 0 | 4 | [View](../console/screenshots/numa-scenarios/degraded_network_link.png) |
| `shared_failure_domain` | 0 | 0 | 4 | [View](../console/screenshots/numa-scenarios/shared_failure_domain.png) |
| `incomplete_evidence` | 0 | 0 | 4 | [View](../console/screenshots/numa-scenarios/incomplete_evidence.png) |
| `roce_v2_pfc_mismatch` | 0 | 0 | 4 | [View](../console/screenshots/numa-scenarios/roce_v2_pfc_mismatch.png) |
| `infiniband_active_ports` | 0 | 0 | 4 | [View](../console/screenshots/numa-scenarios/infiniband_active_ports.png) |
| `roce_v2_queue_congestion` | 0 | 0 | 4 | [View](../console/screenshots/numa-scenarios/roce_v2_queue_congestion.png) |
| `roce_v2_congestion` | 0 | 0 | 4 | [View](../console/screenshots/numa-scenarios/roce_v2_congestion.png) |
| `numa_affinity_local` | 4 | 0 | 0 | [View](../console/screenshots/numa-scenarios/numa_affinity_local.png) |
| `numa_affinity_cross` | 3 | 1 | 0 | [View](../console/screenshots/numa-scenarios/numa_affinity_cross.png) |
| `numa_affinity_missing` | 3 | 0 | 1 | [View](../console/screenshots/numa-scenarios/numa_affinity_missing.png) |

## Reading the topology

- Green paths show same-NUMA locality; amber paths show cross-NUMA locality.
- Neutral dashed paths indicate unresolved evidence and do not animate.
- Select a device or connection to inspect declared attributes, associated
  findings and evidence. Motion is optional and illustrative.

The examples do not establish physical hardware performance. See
[GPU affinity](GPU_AFFINITY.md) for evidence and policy requirements.
