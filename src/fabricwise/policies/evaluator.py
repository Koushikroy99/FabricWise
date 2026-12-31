"""Deterministic independent rule evaluation, no final assessment aggregation."""
from datetime import datetime

from fabricwise.models.enums import ResultStatus
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import AssessmentScope, Classification, WorkloadPolicy

from .context import EvaluationContext, build_context
from .loader import validate_policy
from .registry import RuleRegistry, default_registry
from .results import PolicyResult


def evaluate_context(ctx: EvaluationContext, registry: RuleRegistry | None = None) -> PolicyResult:
    registry = registry or default_registry()
    unknown = set(ctx.policy.workload.classifications) - registry.requirement_ids
    if unknown:
        raise ValueError(f"Unsupported requirement classification: {sorted(unknown)}")
    findings = []
    for rule in registry.rules:
        returned = rule.evaluate(ctx)
        for f in returned:
            if f.rule_id != rule.id or f.requirement_id not in rule.requirement_ids:
                raise ValueError("Rule returned an unexpected finding identity")
        findings.extend(returned)
    if len({f.requirement_id for f in findings}) != len(findings):
        raise ValueError("Duplicate finding requirement ID")
    # Explicit classification for a check that is not active is a policy error.
    unused = set(ctx.policy.workload.classifications) - {f.requirement_id for f in findings}
    if unused:
        raise ValueError(f"Classification specified for inactive requirement: {sorted(unused)}")
    return PolicyResult(
        workload_id=ctx.policy.workload.id, evaluated_at=ctx.evaluated_at, findings=findings,
        summary_counts={s.value: sum(f.status == s for f in findings) for s in ResultStatus},
        mandatory_failures=[f.requirement_id for f in findings if f.classification == Classification.MANDATORY
                            and f.status == ResultStatus.FAIL],
        mandatory_unknowns=[f.requirement_id for f in findings if f.classification == Classification.MANDATORY
                            and f.status == ResultStatus.UNKNOWN],
        advisory_warnings=[f.requirement_id for f in findings if f.classification == Classification.ADVISORY
                           and f.status == ResultStatus.WARNING],
        assumptions=sorted({a for f in findings for a in f.assumptions}),
        limitations=sorted({"Independent rule findings do not establish integrated workload placement or readiness.",
                            *(a for f in findings for a in f.limitations)}),
        evidence_report=ctx.evidence_report, graph_evidence_report=ctx.graph.evidence_report,
        connectivity=list(ctx.connectivity), redundancy=list(ctx.redundancy))


def evaluate_policy(snapshot: InfrastructureSnapshot, policy: WorkloadPolicy, records: list[Evidence], *,
                    as_of: datetime, scope: AssessmentScope | None = None) -> PolicyResult:
    return evaluate_context(build_context(snapshot, validate_policy(policy), records, as_of=as_of, scope=scope))
