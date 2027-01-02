# Evidence onboarding and workload qualification

## Engineering workflow
1. Validate an existing embedded assessment request, including explicit allocation and an evaluation time.
2. Map source identifiers to existing snapshot resource IDs. Keep synthetic and local observations separate.
3. Create a version 1.0 mapped evidence packet; validate and merge, without changing the original request or device configuration.
4. Select optional qualification thresholds in an operator-defined policy; no universal threshold is asserted.
5. Evaluate with the regular engine and inspect each finding, evidence coverage and exclusions.
6. Compare two imported or packaged candidate reports; export the requirement-level difference. Different policies are descriptive comparisons only.

## CLI

```bash
fabricwise onboard --request examples/assessments/numa_affinity_local.yaml --packet examples/onboarding/temperature_packet.json --dry-run
fabricwise onboard --request examples/assessments/numa_affinity_local.yaml --packet examples/onboarding/temperature_packet.json --output merged.json
fabricwise assess --request merged.json --format json
fabricwise prometheus-export --input examples/onboarding/prometheus_pair.json --output counters.json
```

Input is bounded by the existing document loader; API input is capped at 2 MiB.
Mappings reference exact inventory IDs and a named source. Source-record identity is
deterministic; repeating the same export is idempotent, conflicting reuse is rejected.
Unspecified or missing observations are never zeros. Counter resets are unavailable.
The original request and packet cannot be overwritten by this CLI command.

## Supported qualification evidence

| Attribute | Unit | Context |
|---|---|---|
| gpu_temperature_c | C | nvidia_smi / host-device |
| gpu_uncorrectable_ecc_total | count | nvidia_smi / host-device |
| gpu_xid_events | count | driver_log_window / host-device-log-window |
| gpu_pcie_link_width, nic_pcie_link_width | lanes | linux_pci_sysfs / host-device |
| gpu_pcie_link_speed, nic_pcie_link_speed | GT/s | linux_pci_sysfs / host-device |
| rdma_test_bandwidth | bits/sec; Gbps; GB/s | rdma_bandwidth_test / workload:ID:candidate:ID |
| nccl_allreduce_bus_bandwidth | bits/sec; Gbps; GB/s | nccl_allreduce_test / workload:ID:candidate:ID |

Use an independently authorized test export, a source record ID, actual measurement
timestamps and exact workload/candidate scope. A result must apply to the mapped
selected node. RDMA and NCCL adapters accept normalized records, not arbitrary raw
tool stdout. NCCL bus bandwidth is not the same as algorithm bandwidth; do not
substitute one for the other. Record tested message size, rank placement, transport,
run parameters and environment in the originating export and follow the same test
method for comparisons. FabricWise does not execute benchmarks. It cannot verify
the truth of supplied external evidence or infer complete application performance.
XID is a supplied bounded log-window count; operator must use a consistent defined
window (not a lifetime count). No XID log collector or DCGM agent is included.
Absolute ECC aggregate is not an error rate; compare against your own policy.

### Optional local read-only collectors
```bash
fabricwise collect --resource-id gpu-0-0 --source-id node-0 --gpu-uuid GPU-REPLACE-WITH-ACTUAL-UUID --gpu-health --output gpu-health.json
fabricwise collect --resource-id gpu-0-0 --source-id node-0 --pci-device 0000:01:00.0 --pci-kind gpu --output pcie.json
fabricwise pci-inspect --resource-id gpu-0-0 --source-id node-0 --pci-device 0000:01:00.0 --output pci-path.json
```

Health collector requires NVIDIA driver utilities; PCI queries require Linux sysfs.
PCI ancestry inventory is an explicit read-only observation, not an inferred
GPU-to-NIC connection. Existing collector JSON can be integrated through ordinary
request evidence import. The mapped onboarding packet also accepts normalized rows
from externally exported DCGM or device logs with exactly matching policy context.
Validate collector output on the authorized target hardware before relying on it.

### Presets
The console onboarding page supports versioned GPU health, accelerator fabric,
distributed training and full qualification templates. Values are supplied by the
operator. Choose mandatory/advisory classification. To avoid silently changing an
existing qualification policy, applying a preset to a request that already has one
is rejected. Missing or conflicting evidence remains UNKNOWN. The existing
evidence checks continue to govern explicitly required legacy observations.

### Prometheus
`prometheus-export` reads two saved instant-vector API responses. The operator
supplies full series labels, an approved counter attribute and resource mapping.
Integer raw samples are converted to rate only after validating timestamps, units and
counter continuity in onboarding. Missing series are omitted (not zero); a decrease
is explicitly unavailable, since reset/wrap cannot be inferred. No scraping, credentials,
remote queries, unsupported vendor metrics or switch configuration changes are involved.

## Pilot gate (not completed on production hardware)
- Obtain authorized test source and explicit inventory scope; sanitize exports.
- Confirm mapped UUID/BDF/port identity; confirm units, sample windows and source clocks.
- Run independent change-controlled hardware checks outside FabricWise; verify results.
- Compare expected policy outcomes against actual engineer-reviewed observations.
- Record false positives, missing input, portability and scale findings; do not label system certified.
- Verify checksums and CI on target OS; use organizational signing only with an approved key.
