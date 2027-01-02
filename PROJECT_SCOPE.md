# FabricWise project scope

## Mission
Provide an offline, vendor-neutral and read-only evidence-based readiness decision layer for AI infrastructure, GPU clusters and HPC environments.

## Supported scope
- Versioned YAML/JSON models for resources, relationships, evidence and workload policy.
- Explicit GPU and network allocation assessment, including memory, negotiated speed, modeled connectivity, redundancy and shared failure domains.
- Evidence provenance, freshness, conflicting observations and stable findings with reasons.
- CLI, structured reports, twelve packaged synthetic scenarios including transport/locality, and a local engineering console.

## Evidence contract
PASS supports only the specific assessed requirement. FAIL means applicable evidence contradicts it. WARN denotes advisory risk. UNKNOWN indicates evidence is missing, stale, contradictory or insufficient. Mandatory outcomes aggregate into READY, NOT_READY or INDETERMINATE. A modeled path is not operational proof.

## Non-goals
Hardware health certification, live GPU/RDMA diagnostics, job scheduling, network configuration writes, automatic remediation and a hosted multi-tenant service. Existing data sources and diagnostic tools may be integrated in future; live integrations are not currently implemented.

## Optional local telemetry

The `collect` CLI can export explicitly mapped local network/RDMA, GPU memory
and PCI NUMA observations. It is separate from assessment; it does not connect to
remote devices, run load tests, schedule workloads, or modify hardware.
