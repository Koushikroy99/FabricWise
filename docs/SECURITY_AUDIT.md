# Security review

Scope: local YAML/JSON import, resource validation, evidence normalization,
graph and policy decisions, assessment, CLI, reports and output.
Threat model: operator-controlled offline workstation, potentially malformed
data. Not a sandbox for arbitrary adversaries with concurrent filesystem write
access. No production hardware or external on-runtime service.

| ID | Severity | Component / observed evidence | Impact | Correction / status |
|---|---|---|---|---|
| SEC-01 | HIGH | commands.inputs accepted any file reference path | Read unrelated local schema-valid data | Block absolute/drive/root/parent components and resolved paths outside request directory. Explicit separate paths still operator-controlled. Fixed/tested |
| SEC-02 | HIGH | file_import lacked JSON depth checks and accepted overflowed float / lone surrogate / YAML binary/set | Excess work, invalid data, serialization faults | 64 nesting, finite scalars, UTF-8 validation, 512-bit integer cap; existing byte limits retained. Fixed/tested |
| SEC-03 | HIGH | file_import opened nonregular files | FIFO can block a CLI process | Check stat and opened fstat; nonblocking flag on POSIX. Fixed/tested |
| SEC-04 | HIGH | Pydantic numeric coercion for required GPU count and capacity/memory/link requirements | Malformed numeric values influence readiness | Strict integer fields; regression tests. Fixed |
| SEC-05 | MEDIUM | Pair count and expanded domain memberships lacked total caps | Expensive repeated graph analysis or expansion | Max 64 endpoint pairs, 250,000 expanded memberships; reject excessive input, not truncate to PASS. Fixed/tested |
| SEC-06 | MEDIUM | Resolver scanned full evidence list for each claim | Quadratic comparison overhead | Index by resource/semantic attribute; same selection/provenance. Fixed |
| SEC-07 | MEDIUM | Report envelope accepted invalid recommendation/risk links and stale claim time | Misleading historical report | Validate references and timestamps; no recomputation. Fixed/tested |
| SEC-08 | MEDIUM | Output checks and atomic publication assume trusted stable directory; parent-directory symlink races are not a sandbox | Concurrent local adversary could redirect location | Use private controlled directory, reject output symlink and input alias, atomic temp publication tested. Residual: full descriptor-relative race protection not implemented across OS |
| SEC-09 | MEDIUM | Arbitrary metadata strings can contain sensitive values | Accidental disclosure if sharing | Raw evidence values omitted in exported report, diagnostics avoid values; review metadata. Beta.2 adds best-effort credential detection, no guarantee for arbitrary secrets. Residual |
| SEC-10 | MEDIUM | Report content not authenticated | Crafted consistent report may claim READY | Treat files as historical user-supplied records, not independent certification. Residual |
| SEC-11 | MEDIUM | Bounded graph search still needs CPU and memory, no wall-time quota | Dense graphs can consume resources | Existing max path witnesses (64), packing steps and probe budget plus Input and report hardening caps. Residual: isolate untrusted jobs, use OS time/memory limits |
| SEC-12 | LOW | Workflow action tags are versioned, not immutable commit hashes | Supply-chain dependency on action publisher | Review/pin full verified SHA at public release; no deployment or secrets, contents: read. Open |

SafeLoader rejects YAML aliases, duplicate keys and unsafe tags; JSON rejects
duplicate keys and nonfinite constants; Regression tests document containment, path
aliases, oversized/deep inputs, hostile YAML tags, Unicode and report corruption.
Source scan found no eval, exec, unsafe pickle loading, or runtime HTTP/socket
client. Offline assessment is exercised by existing network-blocking test.
Graph ownership does not imply physical connectivity. Missing evidence
continues to yield UNKNOWN; malformed input is not a readiness result.

The reviewed runtime dependency snapshot was queried using pip-audit; no known
vulnerabilities returned for those versions. See DEPENDENCY_AUDIT.md. This
does not certify security, OS libraries, future versions or supply chain.
No penetration testing of production systems was performed.


Repeat advisory scans against actual resolved dependency versions before release. Local checks are not a penetration test.


## Beta.2 privacy hardening

See [PRIVACY.md](PRIVACY.md) for exact controls and boundaries. The local
adapter uses in-memory JSON parsing, peer/host/origin checks, explicit
POST header, no-store, restrictive CSP and no credential echo. Portable
preview CSP denies network connections. Saved filters no longer use browser
storage; only the theme preference remains persisted by the application.
No independent penetration test has been completed. Updated advisory scan results are recorded in DEPENDENCY_AUDIT.md; those results are not security certification.
