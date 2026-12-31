<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="console/brand/FabricWise_Wordmark_For_Dark_Backgrounds.png">
    <img src="console/brand/FabricWise_Wordmark_For_Light_Backgrounds.png" alt="FabricWise" width="340">
  </picture>

  **Infrastructure Intelligence for AI, GPU & HPC Environments**

  [![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
  [![Python](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](docs/INSTALLATION.md)
  [![Stage](https://img.shields.io/badge/Stage-alpha-orange.svg)](CHANGELOG.md)

  [Quickstart](docs/QUICKSTART.md) · [Documentation](docs/INDEX.md) · [Architecture](docs/ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md)

</div>

FabricWise is an open-source, vendor-neutral, offline-first infrastructure
validation framework for AI infrastructure, GPU clusters and high-performance
computing (HPC) environments.

It combines infrastructure inventory, physical topology, operational evidence
and workload-specific policies to assess whether a proposed infrastructure
allocation meets the requirements of a particular workload.

## Explore the console

The FabricWise engineering console provides a unified workspace for exploring
infrastructure readiness, workload assessments, topology, evidence and
policy results.

![FabricWise Readiness Overview](console/screenshots/overview-desktop.png)

Open the [portable preview](console/FabricWise_Console_Preview.html) locally
in a modern browser after downloading or cloning the repository.

For the Python-backed console, see the
[local installation guide](console/README.md).

The portable preview is interactive, while the local service supports
importing and re-evaluating assessment requests. All six included
assessments use synthetic infrastructure data.

## Why FabricWise?

GPU inventory, network configuration and diagnostic evidence often exist
across different systems.

A healthy server inventory alone cannot establish whether a distributed
workload has sufficient GPU memory, suitable negotiated link speeds,
redundant network paths or current operational evidence.

FabricWise helps infrastructure engineers understand:

- Whether the available infrastructure evidence supports a workload.
- Which requirements are satisfied, violated or remain unverified.
- Where infrastructure dependencies introduce operational risk.
- Which findings require further investigation.

FabricWise is designed to complement existing infrastructure and diagnostic
ecosystems, including NetBox, NVIDIA DCGM, NCCL, NVIDIA Cluster Readiness
Engine, Slurm, Kubernetes and Prometheus.

These represent potential evidence sources rather than implemented live
integrations. FabricWise does not replace these platforms.

## Capabilities

- **Infrastructure modeling:** Versioned YAML/JSON models for infrastructure,
  evidence and workload requirements.
- **GPU readiness:** Workload-specific GPU capacity and memory validation.
- **Fabric topology:** Typed resource and physical topology graphs with
  modeled connectivity and path redundancy.
- **Network policies:** Negotiated link speed, connectivity, redundancy,
  QoS and evidence requirements.
- **Evidence resolution:** Provenance, freshness, comparable units and
  conflicting or missing evidence.
- **Risk analysis:** Cross-layer findings, hypothetical failure impact
  and prioritized investigation recommendations.
- **Assessment reporting:** Offline CLI with terminal, versioned JSON
  and Markdown output.

### Workload policies

Workload-specific policies define the infrastructure requirements evaluated
by the assessment engine.

![FabricWise Workload Policies](console/screenshots/policies-desktop.png)

## Architecture

FabricWise separates infrastructure modeling, evidence resolution,
topology analysis, policy evaluation and reporting.

```mermaid
flowchart LR
    A[Snapshot and candidate] --> C[Assessment engine]
    B[Workload policy and evidence] --> C
    C --> D[Evidence resolution]
    C --> E[Topology graph]
    D --> F[Policy checks]
    E --> F
    F --> G[Readiness and risks]
    G --> H[Terminal / JSON / Markdown]
```

Readiness is scoped to the selected workload and proposed allocation.

| Readiness | Meaning |
|---|---|
| READY | Mandatory requirements are supported by available evidence. |
| NOT_READY | At least one mandatory requirement is contradicted. |
| INDETERMINATE | Required evidence remains insufficient without a mandatory failure. |

Advisory warnings are not automatically blocking. A modeled path is not
proof of packet delivery, and missing evidence never becomes PASS.

See the [architecture documentation](docs/ARCHITECTURE.md) for details.

## Installation and quick start

Python 3.12 or later is required. Dependencies must be installed or cached
before offline operation. The assessment engine itself does not require
network access or physical GPU hardware.

Clone the repository:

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

### Assess an infrastructure request

With the FabricWise CLI available on PATH:

```bash
fabricwise assess --request examples/assessments/degraded_network_link.yaml
```

Validate a request schema:

```bash
fabricwise validate --type request examples/assessments/ready_workload.yaml
```

Explore available commands:

```bash
fabricwise --help
```

See the [installation guide](docs/INSTALLATION.md) and
[quickstart](docs/QUICKSTART.md) for additional instructions.

## Synthetic demonstration

FabricWise includes six reproducible scenarios covering compute,
networking and infrastructure evidence conditions.

These scenarios exercise the actual assessment engine using modeled
infrastructure data, not physical GPU or networking measurements.

![FabricWise Workload Assessments](console/screenshots/assessments-desktop.png)

| Example | Readiness | Exit |
|---|---|---:|
| `ready_workload` | READY | 0 |
| `insufficient_gpu_memory` | NOT_READY | 1 |
| `missing_gpu_nic_relationship` | INDETERMINATE | 2 |
| `degraded_network_link` | NOT_READY | 1 |
| `shared_failure_domain` | NOT_READY | 1 |
| `incomplete_evidence` | INDETERMINATE | 2 |

The ready example is scoped to its compute requirements.

View a scenario description:

```bash
fabricwise examples show degraded_network_link
```

Run a scenario:

```bash
fabricwise examples run degraded_network_link
```

Exit codes 3, 4 and 5 indicate invalid input, I/O failure and internal
error respectively.

## Assessment reporting

FabricWise produces structured assessment results with policy findings,
evidence references, readiness decisions and investigation recommendations.

![FabricWise Assessment Report](console/screenshots/report-desktop.png)

Generate a JSON assessment:

```bash
fabricwise examples run ready_workload --format json --output assessment.json
```

Convert the assessment into a Markdown report:

```bash
fabricwise report --input assessment.json --format markdown --output assessment.md
```

Use fresh output filenames or explicitly request overwrite.

See [report formats](docs/REPORT_FORMATS.md) for supported outputs.

## Infrastructure topology

FabricWise models infrastructure relationships across compute resources,
accelerators, network interfaces and fabric devices.

The topology engine distinguishes physical connectivity, ownership,
accelerator connections and resource affinity.

![FabricWise Infrastructure Topology](console/screenshots/topology-desktop.png)

Topology analysis supports modeled connectivity, path redundancy and
hypothetical failure impact within explicit forwarding assumptions
and bounded search limits.

A modeled network path does not establish real packet delivery or
operational routing correctness.

See the [graph engine documentation](docs/GRAPH_ENGINE.md).

## Evidence resolution

Infrastructure readiness depends on the quality and relevance of the
available evidence.

FabricWise distinguishes configured speed, negotiated speed and measured
throughput as separate facts.

![FabricWise Evidence Analysis](console/screenshots/evidence-desktop.png)

The evidence resolver:

- Preserves evidence provenance and evaluation timestamps.
- Evaluates freshness and comparable measurement units.
- Retains stale, conflicting and missing evidence.
- Avoids implicit vendor ranking.
- Keeps unsupported requirements distinct from verified failures.

Workload matching represents a proposed allocation only. FabricWise
does not reserve resources, schedule workloads or modify production
infrastructure.

See [evidence resolution](docs/EVIDENCE_RESOLUTION.md) for more details.

## Limitations

FabricWise is currently in alpha and is designed for offline,
evidence-based infrastructure assessment.

The current implementation does not provide:

- Live infrastructure collectors or continuous telemetry.
- Hardware certification or physical GPU diagnostics.
- Production network routing validation or packet delivery proof.
- Workload scheduling or automatic resource reservation.
- Automatic remediation or production configuration changes.

Assessment reports are not authenticated operational proof.
Infrastructure metadata may be sensitive and should be reviewed
before sharing.

The engine is intended for trusted, operator-controlled local
environments rather than hostile multi-tenant execution.

Hosted CI has passed on Ubuntu and macOS for the initial commit.
Windows package verification remains pending confirmation.
Physical hardware validation has not been established.

The engineering console is local and read-only with respect to
infrastructure. It is not a hosted multi-tenant service.

## Documentation

| Topic | Documentation |
|---|---|
| Getting started | [Installation](docs/INSTALLATION.md) · [Quickstart](docs/QUICKSTART.md) |
| Architecture | [System architecture](docs/ARCHITECTURE.md) · [Data model](docs/DATA_MODEL.md) |
| Assessment | [Assessment engine](docs/ASSESSMENT_ENGINE.md) · [Policy engine](docs/POLICY_ENGINE.md) |
| Infrastructure | [Graph engine](docs/GRAPH_ENGINE.md) · [Evidence resolution](docs/EVIDENCE_RESOLUTION.md) |
| CLI and reports | [CLI reference](docs/CLI_REFERENCE.md) · [Report formats](docs/REPORT_FORMATS.md) |
| Engineering console | [Console documentation](console/README.md) |
| Development | [Developer guide](docs/DEVELOPER_GUIDE.md) · [Testing](docs/TESTING.md) |
| Compatibility | [Compatibility](docs/COMPATIBILITY.md) · [Versioning](docs/VERSIONING_POLICY.md) |
| Security | [Security review](docs/SECURITY_AUDIT.md) |

Browse the complete [documentation index](docs/INDEX.md).

## Roadmap

FabricWise aims to expand its infrastructure assessment capabilities
through community-driven development.

Areas of future development include:

- Expanded evidence adapters and GPU infrastructure models.
- Broader policy coverage for RoCE and InfiniBand fabrics.
- Improved topology inspection and failure-domain analysis.
- Additional reproducible infrastructure assessment scenarios.
- Integration with existing inventory and diagnostic tools.
- Continued cross-platform and engineering console improvements.

These areas represent development opportunities rather than
implemented capabilities or committed delivery dates.

## Contributing

Contributions from infrastructure engineers, network engineers,
HPC practitioners, developers and researchers are welcome.

Areas for contribution include infrastructure models, GPU and fabric
policies, evidence adapters, topology analysis, test cases,
documentation and engineering console improvements.

To contribute:

1. Open an issue to discuss substantial changes.
2. Fork the repository.
3. Create a focused feature or fix branch.
4. Implement and test your changes.
5. Open a pull request against the `main` branch.

Contributions are reviewed by the maintainer before merging.

See the [contribution guidelines](CONTRIBUTING.md) and
[code of conduct](CODE_OF_CONDUCT.md).

## Security

For responsible vulnerability reporting, refer to
[SECURITY.md](SECURITY.md).

Do not include sensitive infrastructure configurations, credentials,
customer information or production data in public issues,
pull requests or example datasets.

## License

FabricWise is licensed under the [Apache License 2.0](LICENSE).

Applicable third-party notices are available in [NOTICE](NOTICE)
and [THIRD_PARTY_NOTICES.md](console/THIRD_PARTY_NOTICES.md).

---

<div align="center">

**FabricWise**

Infrastructure Intelligence for AI, GPU & HPC Environments

</div>