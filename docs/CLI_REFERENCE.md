# CLI reference

The Python distribution remains 0.2.0, infrastructure/policy schema 0.2.
The new JSON report envelope has independent schema version 1.0.
Commands run offline, on synthetic or operator-supplied data, and never
modify infrastructure. See QUICKSTART.md for installation.

| Command | Purpose |
| --- | --- |
| fabricwise --help | Show commands |
| fabricwise --version | Show package version |
| fabricwise assess | Run the existing assessment engine engine |
| fabricwise validate | Explicit input schema validation |
| fabricwise report | Render saved version 1.0 JSON, without assessment |
| fabricwise examples | List, show or run installed synthetic examples |
| fabricwise check-model | Existing structural snapshot JSON check |
| fabricwise collect | Collect explicitly mapped, local read-only device evidence |

Use each command's --help for options.

## Assess

    fabricwise assess --request examples/assessments/ready_workload.yaml
    fabricwise assess --request my-request.yaml --format json --output report.json

A request contains snapshot, policy, evidence, allocation, as_of, optional
risk_policy and synthetic flag, matching the assessment engine AssessmentRequest model.
Each of the four input sections may instead be a string referring to a
YAML/JSON file relative to the request directory. Input and report hardening rejects absolute paths, parent traversal, Windows drive/root paths and symlink escapes; use separate explicit CLI inputs for files outside that directory.
Evidence in a separate file uses a mapping containing evidence, optional
schema_version (0.2) and synthetic. Embedded evidence is a list.
References are direct, not recursive. Only operator-specified local paths
are opened; do not use untrusted reference-bearing request files.

Separate inputs:

    fabricwise assess --cluster cluster.yaml --evidence evidence.yaml --policy policy.yaml --allocation allocation.yaml --as-of 2026-12-31T00:00:00Z --format json --output report.json

All four files and explicit --as-of are required in separate mode; use a
request to supply a custom risk policy. An explicit --as-of overrides a
request timestamp. Use ISO 8601 including seconds and explicit timezone;
no implicit current time, epoch numbers, or ambiguous -00:00.
Never mix --request with separate file arguments.

Formats are terminal (default), json, markdown. --output writes instead
of stdout; --overwrite explicitly allows replacing an existing regular
file, but not an input file (including hard-link aliases). Destination
directory must exist. Reports are UTF-8; temp files are in that directory.
No-clobber publication uses an atomic hard link; overwrite uses os.replace.
On filesystems without hard-link support, no-clobber returns I/O error.
No fallback to unsafe partial file writes. No directory fsync guarantee
for sudden power loss.

## Validate

    fabricwise validate --type snapshot --input examples/clusters/small_cluster.yaml
    fabricwise validate --type request examples/assessments/ready_workload.yaml --format json

Explicit types: snapshot, evidence, policy, allocation, request. Exactly
one positional path or --input. Standalone allocation validates shape;
request additionally checks allocation resource IDs and workload linkage.
Evidence validation checks shape, timestamps and duplicate IDs, not
whether observations satisfy policy. No readiness evaluation in schema mode.
No auto-detection or fallback to another schema.
Legacy syntax remains: fabricwise validate examples/cluster.json --policy
examples/policy.json --format json (declared GPU count only, old JSON shape).
Legacy check-model continues always to print structural JSON. The legacy
UNKNOWN exit code changes from 1 to 2; input errors now follow the new contract.

## Report and examples

    fabricwise report --input report.json --format markdown --output report.md
    fabricwise examples
    fabricwise examples show ready_workload
    fabricwise examples run ready_workload --format json --output example.json

Examples are packaged with the distribution; they run from any directory.
All twelve are synthetic, and run invokes the actual assessment engine.
List and show use terminal format; run accepts all report formats.
Report requires a generated schema 1.0 JSON file and does not rerun the
engine. Report validates schema, identity and summary consistency, not
authenticity or correctness of historical source evidence.

## Local telemetry

The optional collect command writes a separate JSON evidence document. See
[local telemetry and congestion diagnostics](LOCAL_TELEMETRY.md) for device mapping,
collection options and scope limitations. No assessment triggers collection.

## Stable exit codes

| Code | Meaning |
| --- | --- |
| 0 | READY or successful non-assessment operation |
| 1 | NOT_READY |
| 2 | INDETERMINATE |
| 3 | Invalid arguments, syntax, schema or references |
| 4 | Missing file, permissions, unsafe output or other I/O error |
| 5 | Unexpected internal execution error |

Report rendering returns 0 even if historical readiness was NOT_READY;
assess and examples run return the readiness code after successful
output. Help/version return 0. Errors go to stderr without raw input
values or tracebacks; check command help, required field/type, and IO
permissions. Input documents are limited to 2 MiB; JSON reports read
with a 64 MiB limit. Unknown evidence is not an input validation error
and remains UNKNOWN in assessments.

## Compatibility and limits

No runtime dependencies added. CLI integration retained engine algorithms; Input and report hardening hardens boundaries and indexes evidence resolution. Legacy commands
remain, with unified exit codes and safer diagnostics. Reports are not
hardware validation or operational reachability proof. No color or
debug traceback mode is implemented. Windows syntax is documented;
automated execution was performed under Linux.

## Input and report hardening hardening
Documents must be regular files, finite JSON-compatible data, valid UTF-8
(including escaped Unicode), at most 64 levels of nesting and integers
at most 512 bits at the document boundary. Critical GPU, memory, link-speed
and path-count numeric fields require actual integers, not coerced strings,
floats or booleans. Candidate/policy scope allows at most 64 endpoint pairs;
failure-domain expansion allows at most 250,000 memberships. These are
implementation resource budgets, not hardware requirements. Over-budget
input is rejected, never converted to readiness. Use trusted stable
output directories; file checks are not a concurrent-adversary sandbox.

## Version

The CLI reports FabricWise 0.3.0a1.
All commands, arguments, exit codes and report schemas remain unchanged.
See VERSIONING_POLICY.md.
