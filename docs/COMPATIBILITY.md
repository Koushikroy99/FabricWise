# Compatibility contract

| Interface | Current | Expectations |
|---|---|---|
| InfrastructureSnapshot | schema 0.2 | Strict IDs, types and topology; invalid references rejected |
| WorkloadPolicy | schema 0.2 | Explicit requirements, scope and evidence; unknown versions rejected |
| Evidence input | optional schema 0.2 | Typed records; explicit timestamps, sources and units |
| AssessmentRequest | typed model | Explicit snapshot, policy, evidence, allocation, as_of |
| AssessmentReport | schema 1.0 | Versioned envelope; no arbitrary raw evidence payloads |
| CLI | 0–5 exit codes | Existing arguments preserved; version output follows package metadata |
| Python API | 0.2.0a1 (alpha) | Experimental; use public imports documented by modules |
| Runtime | Python >=3.12 | Linux 3.12 verified; other OS/minor versions not guaranteed |

Input and report hardening strict parsing rejects previously coerced numeric types, malformed
Unicode, duplicate keys and over-budget documents. These are intentional
input safety rules. Report rendering accepts a schema 1.0 report, not an
unversioned The assessment engine result; it does not rerun assessment. Preserve original
request files for replay. Legacy validate and check-model remain as
documented in CLI_REFERENCE.md.

No The alpha release schema migration or new runtime dependency. Do not assume compatibility
with untested dependency releases or actual network hardware.
