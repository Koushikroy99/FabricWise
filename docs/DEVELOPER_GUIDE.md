# Developer guide

FabricWise is offline-first. The package is in alpha.
Install with python -m pip install -e ".[dev]" in a Python 3.12 virtualenv.
See QUICKSTART.md for PowerShell and POSIX commands.

Architecture: models -> adapters and evidence resolution -> typed graph ->
independent policy checks -> assessment orchestration -> reports and CLI.
Keep resource IDs, evidence types and timestamps explicit; avoid implicit
time, hardware health assumptions and operational connectivity claims.
See ARCHITECTURE.md, DATA_MODEL.md, EVIDENCE_RESOLUTION.md, GRAPH_ENGINE.md,
POLICY_ENGINE.md, ASSESSMENT_ENGINE.md and REPORT_FORMATS.md.

Add a validation rule with a stable requirement ID, explicit policy
classification, deterministic result and tests for supported, failed and
UNKNOWN evidence. Do not infer relationships or mutate snapshots.
Add adapters using the safe loader and versioned normalization boundary;
never load arbitrary plugins or execute infrastructure changes. Use synthetic
fixtures. See TESTING.md for quality commands and BUILD_AND_RELEASE.md for
package verification. See CONTRIBUTING.md and SECURITY.md.

A software assessment or benchmark is not a hardware certification.
