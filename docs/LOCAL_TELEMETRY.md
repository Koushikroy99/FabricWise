# Local hardware telemetry and congestion observations

FabricWise assessment remains offline and deterministic. The optional
`collect` command reads selected local device values and writes a separate
evidence document. It does not change an interface, driver, GPU, switch,
or scheduler and never connects to a remote device.

## Map a resource explicitly

Identify the matching physical port or GPU in your snapshot before
collecting. Supply the exact resource ID and an operator-defined source ID.
The collector does not discover or verify inventory identity, authorize
hardware access, or infer mappings. Run as an ordinary authorized user;
do not elevate privileges just to obtain unavailable observations.

### Ethernet interface (Linux)

```bash
fabricwise collect --resource-id nic-0-0-p-0 --source-id host-01-net \
  --interface eth0 --sample-seconds 5 --output ethernet-evidence.json
```

This reads interface MTU, current positive link speed when carrier is up,
and RX/TX drop counter rates when available. Use an explicitly mapped
RoCE host interface for the `roce_mtu` observation; an OS MTU does not
establish a switch or end-to-end MTU.

### RDMA port (Linux)

```bash
fabricwise collect --resource-id nic-0-0-p-0 --source-id host-01-rdma \
  --rdma-device mlx5_0 --rdma-port 1 --sample-seconds 5 --output rdma-evidence.json
```

The reported RDMA link layer selects native InfiniBand or Ethernet/RoCE
counter paths. On supported drivers, RoCE reads ECN-marked packets and
CNP sent, handled and ignored counters from the port's hw_counters
directory. Native InfiniBand reads port state, active MTU if exposed,
transmit discards and receive errors. Missing, unreadable or decreasing
counters are omitted and reported to stderr; they are never fabricated as
zero. A counter reset that cannot be recognized, driver caching, per-port
aggregation and inactive traffic can affect observations. The collection
window is 1–60 seconds, and rates use elapsed monotonic time.

### NVIDIA GPU memory

```bash
fabricwise collect --resource-id gpu-0-0 --source-id host-01-gpu \
  --gpu-uuid GPU-REPLACE-WITH-ACTUAL-UUID --output gpu-evidence.json
```

Use a real GPU UUID with an installed NVIDIA driver and nvidia-smi. The
command queries framebuffer total and free memory and emits MiB values.
This is not scheduler availability, physical memory certification or a
GPU stress test. No GPU allocation or operational health claim is inferred.
The subprocess is bounded to 10 seconds and executes only query options.

### GPU/NIC PCI NUMA locality (Linux)

```bash
fabricwise collect --resource-id nic-0-0 --source-id host-01-pci \
  --pci-device 0000:af:00.0 --output nic-numa.json
```

Use the full PCI address (domain:bus:device.function) for the actual GPU or
NIC mapped in your inventory. This reads one `numa_node` sysfs attribute,
emitting an observed `device_numa_node` record scoped to `host-device`.
Missing, unreadable or negative values (including -1) produce no record
and an unsuccessful collection, not a fabricated zero. No topology or
performance inference is performed. See [GPU locality](GPU_AFFINITY.md).

The four modes are mutually exclusive. Combine evidence arrays only after
reviewing the resource mappings, source, timestamps and measurement semantics.
Use the resulting evidence document with the separate-input assessment
command or embed its evidence list in your request. Set an explicit
evaluation timestamp at or after observation and collection. Different
sources can legitimately conflict; the assessor preserves those conflicts.

The local console accepts **embedded JSON assessment requests**. Convert
the provided YAML requests to JSON before importing. The portable HTML
does not collect or assess new hardware data.

## DCQCN and congestion policy

Under workload.network, add a RoCEv2 transport profile and an optional
congestion block:

```yaml
roce_v2:
  dscp: 26
  priority: 3
  pfc_enabled: true
  ecn_enabled: true
  min_mtu_bytes: 9000
  max_age_seconds: 900
congestion:
  require_dcqcn: true
  max_cnp_ignored_per_second: 0
  max_ecn_marked_per_second: 100
  max_rx_drops_per_second: 0
  max_age_seconds: 900
```

The thresholds are **illustrative only**, not universal readiness or tuning
recommendations. Optional maximums also exist for CNP sent and handled.
Only selected, explicitly mapped host NIC ports are evaluated; switch queue
metrics are not inferred. A configured threshold is mandatory unless
explicitly classified advisory.

| Attribute | Unit | Method | Scope |
|---|---|---|---|
| dcqcn_state | feature_state | omitted or explicitly required policy method | host-port |
| roce_ecn_marked_rate | events/sec | counter_delta_rate | host-port |
| roce_cnp_ignored_rate | events/sec | counter_delta_rate | host-port |
| roce_cnp_sent_rate | events/sec | counter_delta_rate | host-port |
| roce_cnp_handled_rate | events/sec | counter_delta_rate | host-port |
| interface_rx_drop_rate | events/sec | counter_delta_rate | host-port |

DCQCN ENABLED or DISABLED is an explicitly supplied observed configuration
fact from a trusted, supported device-management source. The collector
does **not** infer it from CNP or ECN counters. No universally portable
DCQCN enablement or parameter query is assumed. A low counter rate, even
zero, does not demonstrate correct congestion control, lack of congestion,
or end-to-end throughput. Missing/stale/conflicting observations remain
UNKNOWN; an applicable value exceeding a selected limit fails the check.

Run a synthetic example (no hardware required):

```bash
fabricwise assess --request examples/assessments/roce_v2_congestion.yaml
```

The example is NOT_READY because one host's ignored-CNP rate exceeds the
illustrative policy limit. It does not demonstrate physical hardware
behavior.

## References and validation boundaries

- [Linux kernel network statistics ABI](https://docs.kernel.org/admin-guide/abi-testing.html)
- [NVIDIA MLNX_OFED documentation: RoCE counters](https://docs.nvidia.com/nvidia-mlnx-ofed-documentation-v5-8-5-1-1-2-lts.pdf)
- [NVIDIA DOCA counter documentation](https://docs.nvidia.com/doca/sdk/doca-sdk-v2-8-0.0.pdf)
- [NVIDIA nvidia-smi query reference](https://docs.nvidia.com/deploy/nvidia-smi/)

The collector is one-shot local software, not a continuously running
monitoring service, remote collector, hardware certification tool or
automated remediation system. Collection logic is tested against controlled
sysfs fixtures and mocked GPU command output; actual GPU/RDMA hardware
interoperability still needs validation on authorized equipment.
