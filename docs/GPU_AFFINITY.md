# GPU-to-NIC NUMA locality

Opt in under `workload.network`. Existing policies omit this block and do
not evaluate the new rule.

```yaml
network:
  affinity:
    require_same_numa: true
    max_age_seconds: 300
    measurement_method: linux_pci_sysfs
classifications:
  network.affinity.same_numa: ADVISORY
```

The classification is under `workload.classifications`, not under network.
Omit the classification to use MANDATORY. An advisory mismatch produces
WARNING. Missing/stale/conflicting evidence produces UNKNOWN. An implicit
locality claim is evaluated by the locality rule alone, not duplicated by
the generic mandatory evidence rules; explicitly configured evidence
requirements remain independent and cannot weaken locality requirements.

Each selected GPU and NIC must participate in at least one explicit local
PCIe pair. Every declared selected pair is checked; this is not a scheduler's
GPU-to-NIC selection algorithm. Host-local observed NUMA identifiers are
compared only within the same node. The same numeric identifier on different
hosts cannot establish locality. A conflicting or ambiguous explicitly
declared CPU/NUMA association is indeterminate.

Supply one observation per relevant GPU or network adapter, for example:

```yaml
id: example-numa-gpu
resource_id: gpu-0-0
attribute: device_numa_node
value: 0
unit: numa_node
evidence_type: observed
source_id: authorized-host-inventory
observed_at: "2027-01-02T00:00:00Z"
collected_at: "2027-01-02T00:00:00Z"
measurement_method: linux_pci_sysfs
measurement_scope: host-device
```

NUMA IDs must be nonnegative integers; Linux's -1 sentinel means unknown and
is excluded. Use the read-only Linux collector to obtain a NUMA observation
for an explicitly mapped PCI GPU or NIC. It does not discover PCIe bridges
or execute RDMA diagnostics. Same NUMA
does not prove optimal communication, throughput or GPUDirect RDMA readiness.

Collect a single observation on an authorized Linux host (replace the PCI
address and resource ID with the verified inventory mapping):

```bash
fabricwise collect --resource-id gpu-0-0 --source-id host-01-pci --pci-device 0000:65:00.0 --output gpu-numa.json
fabricwise collect --resource-id nic-0-0 --source-id host-01-pci --pci-device 0000:af:00.0 --output nic-numa.json
```

Merge the evidence arrays after checking the explicit resource mappings.
An unavailable NUMA ID emits no observation; it cannot be mistaken for zero.
The sysfs observation method is `linux_pci_sysfs` with scope `host-device`.
Set the policy's optional `measurement_method` to match the observation method.
Other sources can supply their own explicit method; when the field is
omitted, records must omit the method as well. This preserves the resolver's
exact measurement-context contract.

Example repository requests (synthetic only):

```bash
fabricwise assess --request examples/assessments/numa_affinity_local.yaml
fabricwise assess --request examples/assessments/numa_affinity_cross.yaml
fabricwise assess --request examples/assessments/numa_affinity_missing.yaml
```

Expected locality findings: PASS, FAIL, UNKNOWN respectively. The existing console
findings list and investigation panel consume the engine finding. The examples select four GPUs and four
NICs across two synthetic hosts. Operational connectivity is explicitly
ADVISORY because the example isolates locality; READY supports only mandatory
requirements, not packet delivery. All twelve portable reports are generated
from the engine. To regenerate them:

```bash
python console/tools/generate_data.py
npm --prefix console run build
python console/tools/portable.py
python -m pytest -q console/tools/test_adapter.py
```

Do not claim a validated public release before full regression, wheel
installation and console parity gates pass on the actual candidate.
