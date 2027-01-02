# Security policy

FabricWise is an experimental offline assessment tool. Run the CLI and console in a trusted local environment. The console adapter is intended for loopback only; do not expose it publicly or use it as a multi-tenant sandbox.

## Reporting a vulnerability

Use the repository Security tab and its private vulnerability reporting feature when enabled:
https://github.com/Koushikroy99/FabricWise/security

If private reporting is not available, contact the maintainer through a verified private channel. Do not include vulnerabilities, credentials or sensitive topology details in public issues. Provide a minimal synthetic reproduction, affected version and expected behavior.

Only the current beta candidate line is maintained on a best-effort basis. There is no guaranteed response time or security support SLA. See [security review](docs/SECURITY_AUDIT.md) for the known trust boundaries and limitations.

The optional local telemetry collector reads only operator-selected hardware
sources; review inventory mappings and exported evidence before sharing.
Use a trusted local environment and the installed vendor executable from a
trusted PATH. Do not elevate privileges just to obtain missing observations.


## Data handling before using real infrastructure

Do not include API keys, passwords, private keys, tokens or configuration dumps
containing credentials. FabricWise does not need these. Common credential
patterns are rejected, not automatically redacted. Detection is best-effort.
Only the local OS operator is trusted; never expose the adapter to a network or
proxy. Use the documented startup options including disabled forwarded-header
trust and access logging. Review every export before sharing. See
[privacy model](docs/PRIVACY.md) for implemented protections and residual risks.

## Optional beta.4 team pilot

A separate loopback-only service adds scoped credentials, restricted connectors and encrypted storage, optional token expiry and independent approval, pinned HTTPS upstreams, and offline backups. These are pilot controls, not production isolation assurance. See [team setup](docs/TEAM_INTEGRATIONS.md) and [production release gates](docs/PRODUCTION_RELEASE.md). The existing unauthenticated local adapter is unchanged and must not be exposed.
