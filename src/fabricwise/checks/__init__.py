"""Independent policy checks; never perform hardware diagnostics."""
from fabricwise.models.assessment import Finding
from fabricwise.models.enums import ResultStatus
from fabricwise.models.workload import Classification


def finding(ctx, rule, requirement, status, explanation, *, resources=(), evidence=(), assumptions=(),
            limitations=(), recommendation=None, default=Classification.MANDATORY):
    classification = ctx.policy.workload.classifications.get(requirement, default)
    if status == ResultStatus.FAIL and classification == Classification.ADVISORY:
        status = ResultStatus.WARNING
    severity = {ResultStatus.PASS: "info", ResultStatus.FAIL: "error",
                ResultStatus.UNKNOWN: "unknown", ResultStatus.WARNING: "warning"}[status]
    if recommendation is None:
        recommendation = ("No action for this specific check." if status == ResultStatus.PASS else
                          "Collect applicable evidence or investigate the documented requirement.")
    return Finding(rule_id=rule, requirement_id=requirement, status=status, severity=severity,
                   classification=classification, resource_ids=sorted(set(resources)),
                   evidence_ids=sorted(set(evidence)), explanation=explanation,
                   recommendation=recommendation, evaluated_at=ctx.evaluated_at,
                   assumptions=sorted(set(assumptions)), limitations=sorted(set(limitations)))


def combine(statuses):
    """A demonstrated contradiction wins; unverified requirements never pass."""
    statuses = list(statuses)
    if ResultStatus.FAIL in statuses:
        return ResultStatus.FAIL
    if not statuses or ResultStatus.UNKNOWN in statuses:
        return ResultStatus.UNKNOWN
    return ResultStatus.PASS
