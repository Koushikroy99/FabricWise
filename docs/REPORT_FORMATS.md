# Reporting formats — CLI integration

Terminal reports show readiness, counts, mandatory failures/unknowns,
affected resources, resolution-claim coverage, individual findings,
prioritized recommendations, assumptions and limitations. No terminal
color or control characters are required.

Markdown adds workload requirements, candidate resources and endpoint
pairs, risks, all findings, evidence metadata, per-claim resolution
outcomes, recommendations, assumptions and limitations. Escape Markdown
metacharacters and control characters in text. It is intended as a local
engineering record, not an automatically published GitHub issue.

JSON is a versioned envelope:
- report_schema_version: "1.0"
- synthetic: true/false/null (input label, not an authenticity claim)
- workload_policy: input policy, when available
- raw_evidence_values_omitted: true
- assessment: The assessment engine CrossLayerAssessment structure with original evidence
  payloads replaced by null; normalized values, provenance, sources,
  observation and collection timestamps, exclusions, conflicts, resolution
  results, all findings, risks, failure impacts and recommendations retained.

No raw arbitrary evidence values are exported, including unknown attributes.
Null in original.value is intentional omission, not a reconstruction of
input. Reports are not replayable assessment inputs; keep source evidence
separately. The engine result in memory is unmodified. Policy and graph
resolution scopes can contain the same evidence record. Coverage distinguishes
unique records from resolution-claim counts; counts are not a confidence score.
Missing claims (including no corresponding records) appear in both resolution
reports in JSON and claim tables in Markdown.

No credentials are needed or collected. Source IDs, resource IDs, descriptions,
measurement context, policy strings and other metadata are operator-supplied;
never place secrets in those fields. Arbitrary secrets disguised as identifiers
or prose cannot reliably be discovered. Review reports before sharing them.
The report includes potentially sensitive infrastructure topology metadata.

JSON stdout is exclusively JSON; diagnostics go to stderr. Ordering is
deterministic for identical effective inputs and evaluation timestamps.
The report command validates the envelope and summary consistency; it does
not certify authenticity, recalculate readiness, or prove operational facts.
Unsupported report versions are rejected. Older unversioned The assessment engine API output
must be exported through assess for new report format use.
