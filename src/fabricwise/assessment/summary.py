"""Fail precedence, without discarding mandatory unknowns."""
from fabricwise.models.assessment import Finding
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import Classification

from .results import Readiness


def finding_id(finding: Finding) -> str:
    return finding.requirement_id or finding.rule_id


def summarize(findings: list[Finding]) -> tuple[Readiness, dict[str, int], list[str], list[str]]:
    ids = [finding_id(f) for f in findings]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate finding IDs in assessment")
    failures = sorted(finding_id(f) for f in findings if f.classification == Classification.MANDATORY and f.status == S.FAIL)
    unknowns = sorted(finding_id(f) for f in findings if f.classification == Classification.MANDATORY and f.status != S.PASS and f.status != S.FAIL)
    mandatory = [f for f in findings if f.classification == Classification.MANDATORY]
    overall = Readiness.NOT_READY if failures else Readiness.INDETERMINATE if unknowns or not mandatory else Readiness.READY
    return overall, {s.value: sum(f.status == s for f in findings) for s in S}, failures, unknowns
