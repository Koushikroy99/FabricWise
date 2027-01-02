# Compatibility contract

Alpha.2 adds optional NUMA locality evidence and policy support without
changing snapshot/evidence schema 0.2 or report envelope 1.0. Existing
policies do not enable this feature automatically.

| Interface | Compatibility expectation |
|---|---|
| Existing YAML and JSON requests | Load without conversion when valid in alpha.1 |
| Existing workload policies | Retain the same findings and deterministic IDs when affinity is omitted |
| Explicit null affinity | Equivalent to omitted affinity; omitted from serialization |
| Saved report 1.0 | Read and render existing valid reports without rerunning them |
| CLI | Preserve existing arguments, report formats and readiness exit codes |
| Python API | Existing alpha.1 APIs retained; new affinity field is optional |
| Console | Preserve approved layout, styles and navigation; new findings use existing inspection surfaces |
| Runtime | Python >=3.12; verify dependency/platform compatibility in CI |

## Verified compatibility

A frozen fixture of nine original alpha.1 reports (six earlier CLI scenarios
plus three transport/congestion scenarios) is checked into the release tests.
The requests are verified by SHA-256. The tests compare complete JSON reports,
assessment identities, terminal and Markdown outputs, CLI exit codes and
rendering of saved historical reports. The baseline is the latest available
local alpha.1 source-generated report set; remote HEAD was not independently
verified. A second frozen fixture contains six reports reproduced from the
actual earlier local 0.2.0a1 wheel. That wheel predates the transport policy
fields: old saved reports keep their exact original identities, field
presence and rendered output; re-assessed inputs keep the same findings and
readiness but use the later alpha.1 source's identity convention. It is not
possible to assign two different historic identities to the same replay
input. These are synthetic tests, not hardware validation.

The console includes a source-integrity regression check for approved
layout, styles and control components. Any intentional visual redesign
requires an explicitly reviewed update to the approved baseline. Browser
visual testing remains a separate gate.

## Upgrade scope

There is no input migration required for verified legacy files. Store copies
of your original inputs and reports before upgrading. Alpha APIs remain
experimental. Old alpha.1 versions cannot be expected to understand a new,
enabled affinity field or the new NUMA evidence vocabulary; this is backward
compatibility, not forward compatibility. Version validation and security
checks remain strict. Malformed data, unknown schema versions and invalid
references are still rejected. Existing legacy validate and check-model
commands remain documented in [CLI reference](CLI_REFERENCE.md).
