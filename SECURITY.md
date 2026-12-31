# Security policy

FabricWise is an experimental offline assessment tool. Run the CLI and console in a trusted local environment. The console adapter is intended for loopback only; do not expose it publicly or use it as a multi-tenant sandbox.

## Reporting a vulnerability

Use the repository Security tab and its private vulnerability reporting feature when enabled:
https://github.com/Koushikroy99/FabricWise/security

If private reporting is not available, contact the maintainer through a verified private channel. Do not include vulnerabilities, credentials or sensitive topology details in public issues. Provide a minimal synthetic reproduction, affected version and expected behavior.

Only the current alpha development line is maintained on a best-effort basis. There is no guaranteed response time or security support SLA. See [security review](docs/SECURITY_AUDIT.md) for the known trust boundaries and limitations.

The optional local telemetry collector reads only operator-selected hardware
sources; review inventory mappings and exported evidence before sharing.
Use a trusted local environment and the installed vendor executable from a
trusted PATH. Do not elevate privileges just to obtain missing observations.
