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

FabricWise is a vendor-neutral, offline-first framework for assessing whether
documented AI infrastructure, GPU clusters and HPC environments supports a particular workload. It combines
inventory, explicit topology, declared, observed and tested evidence, and
workload-specific requirements into explainable readiness decisions.

## Explore the console

Open [the portable preview](console/FabricWise_Console_Preview.html) locally in a
modern browser after downloading or cloning the repository. For
the Python-backed console, see [local installation](console/README.md).
The portable file is interactive, but only the local service can import and
re-evaluate embedded requests. All six included assessments are synthetic.

![FabricWise readiness workbench](console/screenshots/overview-desktop.png)

## Why FabricWise?

GPU inventory, network configuration and diagnostic evidence often live in
different systems. A healthy server inventory alone cannot establish whether a
distributed workload has suitable memory, negotiated link speeds, redundant
paths or current operational evidence. FabricWise asks what the available data
supports, what remains unverified and what dependencies create risk.

It complements NetBox, NVIDIA DCGM, NCCL, NVIDIA Cluster Readiness Engine,
Slurm, Kubernetes and Prometheus. These are potential evidence sources,
not implemented live integrations. FabricWise does not replace them.

## Capabilities

- Versioned YAML/JSON infrastructure, evidence and workload models.
- Evidence resolution with provenance, freshness, comparable units and conflicts.
- Typed resource and physical topology graphs; modeled connectivity, path
  redundancy and hypothetical failure impact.
- Workload-specific policies for GPU capacity and memory, negotiated link
  speed, connectivity, redundancy, QoS and evidence.
- Explicit candidate allocations, cross-layer risk findings and prioritized
  investigation recommendations.
- Offline CLI with terminal, versioned JSON and Markdown reporting.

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

Readiness is scoped to the selected workload and allocation:
**READY** means mandatory requirements are supported; **NOT_READY** means
at least one mandatory requirement is contradicted; **INDETERMINATE** means
required evidence remains insufficient without a mandatory failure. Advisory
warnings are not automatically blocking. A modeled path is not proof of
packet delivery, and missing evidence never becomes PASS.

## Installation and five-minute quick start

Python 3.12+ is required; Linux/Python 3.12 is the measured baseline.
Clone the repository with `git clone https://github.com/Koushikroy99/FabricWise.git`
or extract the source archive. PyPI installation is not currently documented. Dependencies must be installed or cached
first; assessment itself needs no network access or GPU hardware.

Linux/macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/fabricwise examples
.venv/bin/fabricwise examples run ready_workload
.venv/bin/fabricwise examples run ready_workload --format json --output assessment.json
.venv/bin/fabricwise report --input assessment.json --format markdown --output assessment.md
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\fabricwise.exe examples
.\.venv\Scripts\fabricwise.exe examples run ready_workload
.\.venv\Scripts\fabricwise.exe examples run ready_workload --format json --output assessment.json
.\.venv\Scripts\fabricwise.exe report --input assessment.json --format markdown --output assessment.md
```

Use fresh output filenames or explicitly request overwrite. See
[installation](docs/INSTALLATION.md) and [quick start](docs/QUICKSTART.md).

With the CLI on PATH, assess a local request or validate its schema:

```bash
fabricwise assess --request examples/assessments/degraded_network_link.yaml
fabricwise validate --type request examples/assessments/ready_workload.yaml
fabricwise --help
```

## Synthetic demonstration

These scenarios exercise the real engine using modeled data, not physical
GPU or networking measurements.

| Example | Readiness | Exit |
|---|---|---:|
| ready_workload | READY | 0 |
| insufficient_gpu_memory | NOT_READY | 1 |
| missing_gpu_nic_relationship | INDETERMINATE | 2 |
| degraded_network_link | NOT_READY | 1 |
| shared_failure_domain | NOT_READY | 1 |
| incomplete_evidence | INDETERMINATE | 2 |

The ready example is scoped to its compute requirements. Run
`fabricwise examples show NAME` to view a description or
`fabricwise examples run NAME` to reproduce it. Codes 3, 4 and 5 mean
invalid input, I/O failure and internal error respectively.

## Evidence and topology

Configured speed, negotiated speed and measured throughput are separate
facts. The resolver never ranks vendors by default, uses an explicit
evaluation timestamp, and retains stale, conflicting or missing evidence.
The graph separates ownership, physical links, accelerator connections
and affinity; explicit forwarding assumptions and bounded search limits
are carried into the report. Workload matching is proposed allocation only:
no reservation, scheduling or production modification.

## Limitations

No live collectors, hardware certification, GPU diagnostics, scheduler,
network routing validation, real packet delivery proof or automatic
remediation. A saved report is not authenticated proof. Metadata can be
sensitive; review before sharing. The engine is designed for a trusted
operator-controlled local directory, not hostile multi-tenant execution.
Native Windows/macOS and hosted CI remain to be verified. The engineering console is local and read-only; it is not a hosted multi-tenant service.

## Documentation

- [Documentation index](docs/INDEX.md)
- [CLI reference](docs/CLI_REFERENCE.md) · [report formats](docs/REPORT_FORMATS.md)
- [Architecture](docs/ARCHITECTURE.md) · [data model](docs/DATA_MODEL.md)
- [Evidence resolution](docs/EVIDENCE_RESOLUTION.md) · [graph engine](docs/GRAPH_ENGINE.md)
- [Policy engine](docs/POLICY_ENGINE.md) · [assessment engine](docs/ASSESSMENT_ENGINE.md)
- [Compatibility](docs/COMPATIBILITY.md) · [versioning](docs/VERSIONING_POLICY.md)
- [Developer guide](docs/DEVELOPER_GUIDE.md) · [testing](docs/TESTING.md)
- [Engineering console](console/README.md) · [Security review](docs/SECURITY_AUDIT.md)

## Roadmap

- Expand evidence adapters and policy coverage for GPU and high-performance network fabrics.
- Improve topology inspection, supported failure-domain modeling and reproducible synthetic fixtures.
- Explore integration with existing diagnostics and inventory tools. Live telemetry, hardware certification and workload scheduling are not implemented.

## Contributing

Issues, reproducible synthetic test cases, documentation and focused pull requests are welcome.
Start with [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
Contributions are reviewed by the maintainer before merging.

## Security and license

See [SECURITY.md](SECURITY.md) for responsible reporting. Do not share sensitive infrastructure data.
FabricWise is licensed under [Apache 2.0](LICENSE). Third-party notices are in [NOTICE](NOTICE) and [console/THIRD_PARTY_NOTICES.md](console/THIRD_PARTY_NOTICES.md).
