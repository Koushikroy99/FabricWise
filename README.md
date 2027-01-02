<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="console/brand/FabricWise_Wordmark_For_Dark_Backgrounds.png">
    <img src="console/brand/FabricWise_Wordmark_For_Light_Backgrounds.png" alt="FabricWise" width="340">
  </picture>

  **Infrastructure Intelligence for AI, GPU & HPC Environments**

  [![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
  [![Python](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](docs/INSTALLATION.md)
  [![Stage](https://img.shields.io/badge/Stage-beta_candidate-orange.svg)](CHANGELOG.md)

  [Quickstart](docs/QUICKSTART.md) · [Documentation](docs/INDEX.md) · [Releases](https://github.com/Koushikroy99/FabricWise/releases) · [Contributing](CONTRIBUTING.md)
</div>

FabricWise is an open-source, vendor-neutral infrastructure validation framework
for AI infrastructure, GPU clusters and high-performance computing (HPC).
It combines infrastructure inventory, modeled topology, operational evidence
and workload-specific policies to assess whether a proposed resource
allocation meets declared workload requirements.

The assessment engine is offline-first. An optional local collector exports
hardware observations for subsequent assessment.

## Engineering Console — Overview

Explore workload readiness, the modeled fabric, GPU-to-NIC locality, candidate
allocation, and policy findings from one local workspace.

![FabricWise main Engineering Console dashboard](console/screenshots/overview-desktop.png)

## Quick preview

Clone or download the repository, extract it, and open either of these HTML
files directly in your browser. No Python or Node.js installation is required
for the offline demonstrations.

| Workspace | File path from the repository root |
|---|---|
| Engineering Console | [`console/FabricWise_Console_Preview.html`](console/FabricWise_Console_Preview.html) |
| Integration workspace | [`console/demo/FabricWise_Integration_Preview.html`](console/demo/FabricWise_Integration_Preview.html) |

```text
FabricWise/
└── console/
    ├── FabricWise_Console_Preview.html
    └── demo/
        └── FabricWise_Integration_Preview.html
```

GitHub displays HTML source rather than running these previews; download and
open the files locally. The preview uses synthetic, engine-generated assessment
data. Importing and re-evaluating new assessments requires the
[full local console](console/README.md). The integration demo simulates
connector workflows without live connections or credentials.

## Releases

**Current version: `v0.9.0-beta.5`** · Python distribution: `0.9.0b5`

- [Releases](https://github.com/Koushikroy99/FabricWise/releases) — published packages and tags.
- [Changelog](CHANGELOG.md) — version history and changes.
- [Versioning policy](docs/VERSIONING_POLICY.md) — API and schema compatibility.

This is beta software. Physical hardware validation, enterprise hosting and
independent security review remain outstanding.

## Fabric topology

Model GPU, NIC, switch and fabric relationships, physical connectivity,
resource affinity, bounded path redundancy and hypothetical failure impact.

![Fabric topology inspection](console/screenshots/topology-desktop.png)

Modeled connectivity is not proof of operational routing or packet delivery.
See [graph engine documentation](docs/GRAPH_ENGINE.md).

## Industry demonstration projects

Each project is a separate engine-validated infrastructure model; the legacy
diagnostic cases intentionally reuse a baseline to isolate individual failures.

| Project | Modeled architecture | Inventory | Example verdict |
|---|---|---|---|
| Atlas AI Training | Fully meshed 2-spine / 4-leaf Ethernet Clos | 4 GPUs, 4 NICs, 12 cables | NOT_READY |
| Orion HPC | Independent single-tier InfiniBand rails | 4 GPUs, 4 NICs, 4 cables | INDETERMINATE |
| Meridian AI Inference | Single spine / 2 leaves, RoCEv2 | 2 GPUs, 2 NICs, 4 cables | NOT_READY |

![Orion dual-rail InfiniBand topology](console/screenshots/orion-hpc.png)

![Meridian inference pod topology](console/screenshots/meridian-ai.png)

## NUMA and GPU-to-NIC locality

Inspect host-local GPU-to-NIC relationships using observed NUMA evidence.
Green paths indicate same-NUMA locality, amber paths indicate cross-NUMA
locality, and neutral dashed paths indicate unresolved evidence.

![Atlas NUMA topology and locality assessment](console/screenshots/numa-atlas_roce.png)

See [NUMA examples](docs/NUMA_SCENARIOS.md) and [GPU affinity](docs/GPU_AFFINITY.md).

## Accelerators and interconnects

![Modeled GPU, NIC, accelerator and ownership relationships](console/screenshots/accelerators-desktop.png)

Inspect explicit accelerator connections, GPU-to-NIC affinity and device
ownership. Cable colors distinguish declared fabric links (blue),
referenced link issues (red), accelerator connections (green) and
affinity (amber). Hover or keyboard-focus a cable to trace the modeled
relationship; animation is illustrative, not live packet traffic.

## GPU and workload validation

Evaluate proposed resource allocations against compute, GPU capacity and memory,
negotiated link speed, fabric requirements, QoS and current evidence.

![Workload assessment workspace](console/screenshots/assessments-desktop.png)

Workload-specific requirements and classifications define the checks applied
by the engine. A proposed allocation is not a resource reservation.

## Candidate allocation

![Candidate allocation of compute nodes and GPU resources](console/screenshots/allocation-desktop.png)

Inspect the selected GPU and node resources separately from the complete
infrastructure topology.

## RoCEv2 and InfiniBand

Protocol-specific checks use current, scoped observed configuration and
state evidence rather than assuming that declared settings are operational.

| RoCEv2 | Native InfiniBand |
|---|---|
| DSCP-to-priority mapping | Active port state |
| PFC state by configured priority | Active MTU |
| ECN state by configured DSCP | Subnet-manager state |
| Observed interface MTU | Declared native fabric/protocol scope |

Both transports also use the existing GPU, evidence, negotiated-speed,
connectivity and redundancy checks where requested by the workload.
Assess the two transport types separately.

### RoCEv2 configuration assessment

![Synthetic RoCEv2 assessment showing a PFC mismatch](console/screenshots/roce-v2-validation.png)

The synthetic example exposes inconsistent PFC configuration for the workload's selected priority.

### Native InfiniBand assessment

![Synthetic InfiniBand port and fabric checks](console/screenshots/infiniband-validation.png)

The synthetic example passes the transport-specific checks but remains indeterminate overall when other required evidence is missing.

### DCQCN and congestion diagnostics

Specify workload-selected limits for sampled rates of ECN-marked RoCE
packets, CNP sent/handled/ignored, and interface RX drops. Evaluate observed
DCQCN enablement state separately from congestion counters.

The checks target selected host NIC ports and preserve missing, stale,
conflicting or mis-scoped evidence as UNKNOWN. Counter activity does not
prove DCQCN algorithm behavior, load, end-to-end congestion absence or
fabric-wide packet delivery. Automatic tuning is not implemented.

![Synthetic RoCEv2 congestion assessment with ignored CNP finding](console/screenshots/congestion-diagnostics.png)

The synthetic congestion example demonstrates a failed workload-specific ignored-CNP rate limit.

See [transport validation](docs/FABRIC_TRANSPORT_VALIDATION.md) and
[local telemetry and congestion diagnostics](docs/LOCAL_TELEMETRY.md).

## Local hardware telemetry

Collect explicit, local hardware evidence independently of assessment:

- **Linux interfaces:** MTU, carrier-qualified link speed and RX/TX drop rates.
- **Linux RDMA ports:** Supported RoCE ECN/CNP rates; native InfiniBand port
  state, active MTU when exposed, and discard/error rates.
- **NVIDIA GPUs:** Framebuffer total and free memory via nvidia-smi.

The collector takes an explicit inventory resource mapping and source ID.
It emits a separate timestamped evidence document without modifying devices
or connecting to remote hardware. Unsupported or unreadable values are
omitted, not treated as zero. DCQCN configuration must be supplied as
separate observed evidence from a supported management source.

![Evidence resolution workspace with synthetic observations](console/screenshots/evidence-desktop.png)

This is one-shot local collection, not continuous or remote monitoring.
No physical GPU/RDMA hardware validation has been established.

## Workload policies

Define the compute, fabric, transport, congestion, evidence and classification
requirements applicable to a workload.

![Workload policy inspection](console/screenshots/policies-desktop.png)

See the [policy engine](docs/POLICY_ENGINE.md) and
[policy reference](docs/POLICY_REFERENCE.md).

## Why FabricWise?

GPU inventory, network configuration and diagnostic evidence often exist
across separate systems. A healthy server inventory alone cannot establish
whether a distributed workload has sufficient GPU memory, suitable link
speeds, redundant paths or relevant operational evidence.

FabricWise identifies which requirements are satisfied, contradicted or
unverified, and which infrastructure dependencies require investigation.
It is designed to complement tools such as NetBox, NVIDIA DCGM, NCCL,
NVIDIA Cluster Readiness Engine, Slurm, Kubernetes and Prometheus. These
include native NetBox and Prometheus adapters, compatible DCGM exporter paths,
and normalized imports for other sources; see the integration setup for limits.

## Private local operation

The offline Engineering Console does not require a FabricWise cloud account, API key or upload service. Imported
requests are processed in memory by the loopback-only adapter, and the offline
preview cannot make network requests. Likely credential fields and common
secret formats are rejected, with generic errors. Saved views are session-only.
Full reports and drafts can still contain private infrastructure metadata; use
the aggregate-only **Shareable summary** export when appropriate and review
even that summary before sharing. Run under a trusted OS account; do not expose
the service publicly or include real inputs in Git commits. See
[Security policy](SECURITY.md) and [Beta privacy model](docs/PRIVACY.md).

## Architecture

```mermaid
flowchart LR
    T[Optional local collector] --> E[Imported evidence]
    A[Snapshot and allocation] --> C[Assessment engine]
    B[Workload policy] --> C
    E --> C
    C --> D[Evidence resolution]
    C --> G[Topology graph]
    D --> F[Policy checks]
    G --> F
    F --> H[Readiness and risks]
    H --> I[CLI / JSON / Markdown / Console]
```

| Readiness | Meaning |
|---|---|
| READY | Mandatory requirements are supported by evidence. |
| NOT_READY | At least one mandatory requirement is contradicted. |
| INDETERMINATE | Required evidence is insufficient without a mandatory failure. |

Advisory warnings are not automatically blocking. Missing evidence never
becomes PASS.

## Installation and quick start

Python 3.12+ is required. Dependencies must be installed or cached before
offline assessment. Physical GPU or network hardware is not required for
the synthetic examples.

```bash
git clone https://github.com/Koushikroy99/FabricWise.git
cd FabricWise
```

### Linux and macOS

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/fabricwise examples
.venv/bin/fabricwise examples run ready_workload
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\fabricwise.exe examples
.\.venv\Scripts\fabricwise.exe examples run ready_workload
```

With the FabricWise CLI on PATH, validate and assess a request:

```bash
fabricwise validate --type request examples/assessments/ready_workload.yaml
fabricwise assess --request examples/assessments/degraded_network_link.yaml
```

### Collect local observations

On Linux, map the actual interface to an existing inventory port ID:

```bash
fabricwise collect --resource-id nic-0-0-p-0 --source-id host-01-net --interface eth0 --sample-seconds 5 --output ethernet-evidence.json
```

For a supported RDMA device, specify its actual local name and port:

```bash
fabricwise collect --resource-id nic-0-0-p-0 --source-id host-01-rdma --rdma-device mlx5_0 --rdma-port 1 --sample-seconds 5 --output rdma-evidence.json
```

These are example identifiers; replace them with verified local mappings.
Use the [telemetry guide](docs/LOCAL_TELEMETRY.md) for GPU collection,
evidence integration and limitations.

## Reproducible synthetic assessments

The nineteen packaged examples exercise the real engine with modeled inputs,
not physical measurements.

| Example | Readiness | Exit |
|---|---|---:|
| `ready_workload` | READY | 0 |
| `insufficient_gpu_memory` | NOT_READY | 1 |
| `missing_gpu_nic_relationship` | INDETERMINATE | 2 |
| `degraded_network_link` | NOT_READY | 1 |
| `shared_failure_domain` | NOT_READY | 1 |
| `incomplete_evidence` | INDETERMINATE | 2 |

The ready example is scoped to its compute requirements. Three additional industry projects are listed above.

Additional diagnostic scenarios:

| Request | Result |
|---|---|
| `roce_v2_pfc_mismatch` | NOT_READY — scoped PFC mismatch |
| `infiniband_active_ports` | INDETERMINATE — transport checks pass, operational evidence remains incomplete |
| `roce_v2_congestion` | NOT_READY — ignored CNP rate exceeds selected threshold |
| `roce_v2_queue_congestion` | NOT_READY — ECN and sampled host queue occupancy exceed thresholds |
| `numa_affinity_local` | READY — scoped locality requirements met |
| `numa_affinity_cross` | NOT_READY — verified cross-NUMA pair |
| `numa_affinity_missing` | INDETERMINATE — locality evidence missing |
| `qualification_pass` | READY — synthetic qualification thresholds passed |
| `qualification_fail` | NOT_READY — temperature, ECC and NCCL threshold failures |
| `qualification_missing` | INDETERMINATE — scoped test evidence missing |

```bash
fabricwise assess --request examples/assessments/roce_v2_pfc_mismatch.yaml
fabricwise assess --request examples/assessments/infiniband_active_ports.yaml
fabricwise assess --request examples/assessments/roce_v2_congestion.yaml
```

All nineteen requests are selectable in the portable console and can be
re-evaluated through the Python-backed console or `fabricwise examples run NAME`.
The locality examples classify operational connectivity as advisory to isolate
the locality policy; their results are not packet-delivery guarantees.

## Compare assessment snapshots

![Synthetic assessment comparison](console/screenshots/snapshot-comparison.png)

The comparison view makes changes in readiness and findings easier to inspect.

## Assessment reporting

Generate structured JSON or Markdown reports with policy findings,
supporting evidence, readiness decisions and recommendations.

![Assessment report](console/screenshots/report-desktop.png)

```bash
fabricwise examples run ready_workload --format json --output assessment.json
fabricwise report --input assessment.json --format markdown --output assessment.md
```

Use fresh output filenames or explicitly request overwrite.
See [report formats](docs/REPORT_FORMATS.md).

## Evidence onboarding and qualification

Map imported evidence to explicitly selected infrastructure resources, evaluate
workload-specific qualification thresholds, and inspect missing or contradictory
observations. See [evidence onboarding](docs/EVIDENCE_ONBOARDING.md).

![Workload qualification workspace](console/screenshots/qualification.png)

## Integration workspace

The optional authenticated integration workspace supports project-scoped access,
native read-only NetBox, Prometheus, Zabbix and Redfish connectors, normalized
evidence imports and an HTTPS evidence gateway. Other catalog entries are
import or gateway workflows, not certified native integrations.

![FabricWise integration workspace connector catalog](console/screenshots/integration-demo-catalog.png)

Open [`console/demo/FabricWise_Integration_Preview.html`](console/demo/FabricWise_Integration_Preview.html)
locally or follow [integration setup](docs/TEAM_INTEGRATIONS.md) and
[deployment requirements](docs/PRODUCTION_RELEASE.md).

## Limitations

FabricWise is beta software. Local collection is opt-in and separate
from assessment. It does not provide:

- Continuous/remote telemetry, a hosted multi-tenant monitoring platform,
  or physical GPU/network hardware certification.
- End-to-end packet delivery proof, live routing validation, switch queue
  telemetry, PFC pause-storm detection or automatic DCQCN tuning.
- Workload scheduling, resource reservation or production remediation.

Evidence provenance and freshness are not guarantees of source accuracy.
Reports are not authenticated operational proof. Review sensitive
infrastructure metadata before sharing. Use trusted, operator-controlled
local environments.

See [CI results](https://github.com/Koushikroy99/FabricWise/actions) for current automated test status. Physical GPU/RDMA hardware validation remains pending.

## Documentation

| Topic | Documentation |
|---|---|
| Getting started | [Installation](docs/INSTALLATION.md) · [Quickstart](docs/QUICKSTART.md) |
| Architecture | [System architecture](docs/ARCHITECTURE.md) · [Data model](docs/DATA_MODEL.md) |
| Assessment | [Assessment engine](docs/ASSESSMENT_ENGINE.md) · [Policy engine](docs/POLICY_ENGINE.md) |
| Infrastructure | [Graph engine](docs/GRAPH_ENGINE.md) · [Evidence resolution](docs/EVIDENCE_RESOLUTION.md) |
| GPU network fabrics | [RoCEv2 and InfiniBand](docs/FABRIC_TRANSPORT_VALIDATION.md) |
| Telemetry | [Local hardware telemetry and congestion](docs/LOCAL_TELEMETRY.md) |
| CLI and reports | [CLI reference](docs/CLI_REFERENCE.md) · [Report formats](docs/REPORT_FORMATS.md) |
| Engineering console | [Console documentation](console/README.md) |
| Development | [Developer guide](docs/DEVELOPER_GUIDE.md) · [Testing](docs/TESTING.md) |
| Compatibility | [Compatibility](docs/COMPATIBILITY.md) · [Versioning](docs/VERSIONING_POLICY.md) |
| Security | [Security review](docs/SECURITY_AUDIT.md) |

Explore the complete [documentation index](docs/INDEX.md).

## Roadmap

- Validate local collection against additional physical GPU and RDMA platforms.
- Expand vendor-specific operational evidence adapters, congestion sampling,
  per-priority PFC counters and InfiniBand partition verification.
- Extend topology and rail/failure-domain analysis.
- Explore opt-in continuous collection and integration with existing
  infrastructure inventory and diagnostic systems.

## Contributing

Infrastructure engineers, network engineers, HPC practitioners, developers
and researchers are welcome to contribute.

1. Open an issue to discuss substantial changes.
2. Fork the repository and create a focused branch.
3. Implement and test the proposed change.
4. Open a pull request against the main branch.

The maintainer reviews contributions before merging. See
[CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Security and license

See [SECURITY.md](SECURITY.md) for responsible vulnerability reporting.
Do not share credentials, customer or employer infrastructure data,
or production configurations in public issues or examples.

FabricWise is licensed under [Apache License 2.0](LICENSE).
Third-party notices are in [NOTICE](NOTICE) and
[THIRD_PARTY_NOTICES.md](console/THIRD_PARTY_NOTICES.md).

---

<div align="center">
  <strong>FabricWise</strong><br>
  Infrastructure Intelligence for AI, GPU & HPC Environments
</div>
