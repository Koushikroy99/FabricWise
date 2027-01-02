# Production release requirements

Status: **beta.5 — local and controlled-pilot use only**. Production is a deployment
and independently verified operational state, not a version number.

| Gate | Beta.5 implementation | Required exit evidence |
|---|---|---|
| Backward compatibility | Original offline console and core schemas retained | CI across all supported OS/versions |
| Data boundary | Loopback, project-scoped grants, scoped projections, encrypted vault | Independent threat model and tenant isolation review |
| Identity lifecycle | Random tokens, optional expiry and disable, deny-by-default roles, request ceilings | SSO/OIDC, IdP MFA, automated provisioning, production abuse tests |
| Integrations | Native NetBox, Prometheus, Zabbix, Redfish; DCGM and compatible query gateways; normalized import API and HTTPS gateway | Customer-authorized lab tests; vendor API coverage and metric semantics |
| Transport | Explicit pinned upstream IP, original TLS hostname verification, no redirect or proxy | Enterprise firewall/egress review, managed TLS ingress, independent SSRF review |
| Storage | AES-GCM, private files, atomic fsync, offline authenticated backup/restore | Managed KMS/rotation, retention automation, crash recovery and disaster drill |
| Auditing | Bounded encrypted project events, authenticated denied-action logging | Immutable remote audit, authentication-denial/host logs, retention and alerts |
| Resilience | Per-project locks, request limits, optional scheduled sync | Multi-worker database, durable queue/cancellation/retry, load/SLO and DR testing |
| Workflows | Actual authenticated UI, import/evidence, independent optional approval, scheduling | Organization-specific approvals, restricted export policy, review of accessibility |
| Software supply chain | Existing CI, versioned source and hashes, locally inventoried dependencies | Full transitive SBOM, verified vulnerability/secret scanning, signed release, reproducibility |
| AI/HPC qualification | Synthetic engine and mocked connector fixtures | Customer-approved GPU/NIC, IB/RoCE, NCCL/RDMA tests and baseline calibration |
| Governance | Read-only pilot and documented limitations | Security sign-off, data agreements, incident response, operational support |

See [integration setup](TEAM_INTEGRATIONS.md) and the [security policy](../SECURITY.md).
No live customer systems were contacted. Do not claim hardware certification or
production hosting readiness; do not bind the service to an external interface.
