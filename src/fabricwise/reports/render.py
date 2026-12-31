"""Pure deterministic rendering, with no terminal-only escape sequences."""
import json
import unicodedata
from collections import Counter

from .models import AssessmentReport


def safe(value: object) -> str:
    return "".join(c if not unicodedata.category(c).startswith("C") else repr(c)[1:-1] for c in str(value))


def joined(values):
    return ", ".join(map(safe, values)) or "None"


def evidence_rows(report):
    a = report.assessment
    for label, resolution in (("Policy", a.policy_result.evidence_report),
                              ("Graph", a.policy_result.graph_evidence_report)):
        if resolution is None:
            continue
        claims: dict[str, list[str]] = {}
        for r in resolution.results:
            for eid in set(r.applicable_evidence_ids + r.excluded_evidence_ids + r.conflicting_evidence_ids):
                claims.setdefault(eid, []).append(f"{r.attribute}: {r.status.value}; "
                    f"{'excluded: ' + joined(r.exclusion_reasons.get(eid, [])) if eid in r.excluded_evidence_ids else 'applicable'}"
                    + ("; conflict" if eid in r.conflicting_evidence_ids else ""))
        for p in resolution.provenance:
            e = p.original
            yield (label, e.id, e.resource_id, e.attribute, e.evidence_type.value, e.source_id,
                   e.observed_at or "Unavailable", e.collected_at,
                   joined(claims.get(e.id, ["Not requested in this resolution"])) + "; issues: " + joined(p.issues))


def coverage(report):
    a = report.assessment
    reports = [r for r in (a.policy_result.evidence_report, a.policy_result.graph_evidence_report) if r]
    counts = Counter(r.status.value for p in reports for r in p.results)
    return f"{len({p.original.id for r in reports for p in r.provenance})} unique records; claim outcomes: " + (
        ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none")


def terminal(report: AssessmentReport) -> str:
    a = report.assessment
    counts = a.summary_counts
    lines = ["FABRICWISE ASSESSMENT", "SYNTHETIC" if report.synthetic else "Input origin: not verified",
             f"Assessment ID: {safe(a.assessment_id)}", f"Workload: {safe(a.workload_id)}",
             f"Candidate allocation: {safe(a.candidate_allocation_id)}", f"Evaluation timestamp: {a.evaluated_at.isoformat()}",
             f"Overall readiness: {a.overall_readiness.value}", "",
             f"Total findings: {sum(counts.values())} | " + " | ".join(f"{k}: {v}" for k,v in counts.items()),
             f"Mandatory failures: {joined(a.mandatory_failure_ids)}",
             f"Mandatory unknowns: {joined(a.mandatory_unknown_ids)}",
             f"Affected resources: {joined(a.affected_resource_ids)}", f"Evidence coverage: {coverage(report)}", "", "FINDINGS"]
    for f in a.policy_findings + a.cross_layer_findings:
        lines.extend([f"{safe(f.rule_id)} | {f.status.value} | {safe(f.severity)} | {f.classification.value}",
                      f"  Requirement: {safe(f.requirement_id or f.rule_id)}", f"  Resources: {joined(f.resource_ids)}",
                      f"  Evidence: {joined(f.evidence_ids)}", f"  {safe(f.explanation)}"])
    lines += ["", "PRIORITIZED RECOMMENDATIONS"]
    lines += [f"{r.priority}. {safe(r.finding_id)}: {safe(r.action)}" for r in a.recommendations] or ["None"]
    lines += ["", "EVIDENCE PROVENANCE (requested records)"]
    for row in evidence_rows(report):
        if "Not requested in this resolution" not in row[-1]:
            lines.append("  " + " | ".join(map(safe, row)))
    lines += ["Full provenance, including unrequested records, is available in JSON/Markdown.",
              "", "ASSUMPTIONS", *[safe(x) for x in a.assumptions], "LIMITATIONS", *[safe(x) for x in a.limitations]]
    return "\n".join(lines) + "\n"


def markdown_escape(value):
    value = str(value)
    for c in "\\`*_{}[]<>()#!|":
        value = value.replace(c, "\\" + c)
    return safe(value)


def markdown(report: AssessmentReport) -> str:
    a = report.assessment
    esc = markdown_escape
    rows = ["# FabricWise assessment", "", "**SYNTHETIC**" if report.synthetic else "Input origin: not verified", "",
            f"- Assessment: {esc(a.assessment_id)}", f"- Workload: {esc(a.workload_id)}",
            f"- Evaluated at: {a.evaluated_at.isoformat()}", f"- Overall readiness: **{a.overall_readiness.value}**",
            "", "## Workload requirements"]
    if report.workload_policy:
        rows += ["", "```json", json.dumps(report.workload_policy.model_dump(mode="json"), indent=2, ensure_ascii=True).replace("`", "\\u0060"), "```"]
    else:
        rows += ["Policy inputs were not retained."]
    rows += ["", "## Candidate allocation", "", f"- ID: {esc(a.allocation.id)}"]
    for field in ("gpu_ids", "node_ids", "nic_ids", "fabric_ids"):
        rows.append(f"- {field}: {esc(joined(getattr(a.allocation, field)))}")
    rows += [f"- Endpoints: {esc(joined([p.source + ' -> ' + p.destination for p in a.allocation.endpoints]))}",
             "", "## Findings summary", "", f"- Total: {sum(a.summary_counts.values())}"]
    rows += [f"- {k}: {v}" for k,v in a.summary_counts.items()]
    rows += ["", "## Mandatory failures", esc(joined(a.mandatory_failure_ids)), "",
             "## Unknown requirements", esc(joined([f.requirement_id or f.rule_id for f in a.policy_findings+a.cross_layer_findings if f.status.value=="UNKNOWN"])), "", "## Advisory warnings",
             esc(joined([f.requirement_id or f.rule_id for f in a.policy_findings+a.cross_layer_findings if f.classification.value=="ADVISORY" and f.status.value=="WARNING"])),
             "", "## Findings", "", "| Rule | Status | Severity | Requirement | Classification | Resources | Evidence | Explanation |",
             "|---|---|---|---|---|---|---|---|"]
    for f in a.policy_findings + a.cross_layer_findings:
        rows.append("| " + " | ".join(map(esc, [f.rule_id, f.status.value, f.severity, f.requirement_id or f.rule_id,
                    f.classification.value, joined(f.resource_ids), joined(f.evidence_ids), f.explanation])) + " |")
    rows += ["", "## Infrastructure risks"]
    rows += [f"- {esc(r.kind)} ({r.semantics}): {esc(r.explanation)}; resources: {esc(joined(r.resource_ids))}; findings: {esc(joined(r.finding_ids))}" for r in a.infrastructure_risks] or ["None identified within modeled scope."]
    rows += ["", "## Investigation recommendations"]
    rows += [f"- Priority {r.priority} — {esc(r.finding_id)}: {esc(r.action)}" for r in a.recommendations] or ["None"]
    rows += ["", "## Evidence provenance", "", esc(coverage(report)), "", "Raw evidence payloads intentionally omitted.", "",
             "| Scope | Evidence ID | Resource | Attribute | Type | Source | Observed | Collected | Resolution |",
             "|---|---|---|---|---|---|---|---|---|"]
    rows += ["| " + " | ".join(map(esc, row)) + " |" for row in evidence_rows(report)]
    rows += ["", "### Evidence claim outcomes", "", "| Scope | Resource | Attribute | Status | Applicable IDs | Excluded IDs | Conflicts | Explanation |",
             "|---|---|---|---|---|---|---|---|"]
    for scope, resolution in (("Policy", a.policy_result.evidence_report), ("Graph", a.policy_result.graph_evidence_report)):
        if resolution:
            for claim in resolution.results:
                rows.append("| " + " | ".join(map(esc, (scope, claim.resource_id, claim.attribute, claim.status.value,
                            joined(claim.applicable_evidence_ids), joined(claim.excluded_evidence_ids),
                            joined(claim.conflicting_evidence_ids), claim.explanation))) + " |")
    for label, items in (("Assumptions", a.assumptions), ("Limitations", a.limitations)):
        rows += ["", f"## {label}", *[f"- {esc(x)}" for x in items]]
    return "\n".join(rows) + "\n"


def render(report: AssessmentReport, format: str) -> str:
    if format == "json":
        return json.dumps(report.model_dump(mode="json"), ensure_ascii=True, indent=2, allow_nan=False) + "\n"
    if format == "terminal":
        return terminal(report)
    if format == "markdown":
        return markdown(report)
    raise ValueError("Unsupported report format")
