# FabricWise privacy and security boundary

## Design

FabricWise is a local read-only assessment tool, not a cloud service, not a
credential collector and not a hosted multi-tenant platform. The application
has no runtime analytics, external API calls or remote credential storage.
The portable HTML has a restrictive network-denying content security policy.
The local adapter processes bounded embedded JSON requests in memory without
temporary upload files. Actual project data is not included in the generated
preview or examples.

- Run with the documented loopback bind, no proxy headers and no access log.
  Actual socket peer, Host, Origin and Fetch Metadata are checked; a custom
  POST header blocks ordinary cross-origin form submissions. This is not
  per-user authentication.
- All input goes through duplicate-key, depth, size, type, reference and
  graph limits. Common credential key names, private keys, access tokens,
  authorization strings and credential-bearing URLs are rejected before
  evaluation. Errors do not include the detected text. The browser editor
  also screens drafts before evaluation or export.
- Responses include no-store, no-referrer, restrictive content security
  policy, frame restrictions and same-origin resource policy.
- The only persistent browser preference is theme; legacy saved-filter
  keys at the active origin are removed. New views and imported assessments
  are session memory only. Clear session or reload to discard them.
- Full exports are explicitly requested by the operator. Shareable summary
  is a fixed projection of status and aggregate check counts, without
  workload IDs, dates, resource names, source IDs, topology or evidence.
  Even aggregate data may be sensitive. Review before disclosure.
- Git ignore rules exclude common credential file types and recommended
  private input/export folders. Ignore rules do not protect tracked files,
  arbitrary filenames or files forced into commits.

## Residual risks

Credential detection is heuristic and may miss unknown formats or secrets
in arbitrary field values, and may reject legitimate text. Do not include
secrets in the first place. It does not remove infrastructure metadata from
full reports. Local malware, browser extensions, other processes owned by
the user, OS/browser caching outside FabricWise, screenshots, downloaded
files, backups and crash dumps remain outside these controls. Closing a
session is not secure memory erasure. Do not run on a shared untrusted host.
There is no RBAC, tenant isolation, durable audit trail, encryption at rest
or externally managed authentication. Do not operate the adapter as a public
network service.

Before a production pilot, independently review the security model, scan
resolved dependencies and release contents, test with approved redacted
real samples, and establish a responsible disclosure process. For a hosted
version, design a separate authenticated, tenant-isolated deployment with
authorization, encryption, rate limits, and security monitoring.
