"""Read-only and deterministic resolution of explicitly requested evidence claims."""

from datetime import datetime
from enum import StrEnum

from pydantic import Field

from fabricwise.models.common import StrictModel
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import EvidenceRequirement

from .consistency import (
    canonical_attribute,
    conflicting_ids,
    requires_context,
    semantic_spec,
)
from .freshness import Freshness, evaluate_freshness, utc_time
from .provenance import Provenance, normalize_record, unique_records


class ResolutionStatus(StrEnum):
    CONSISTENT = "CONSISTENT"
    CONFLICTING = "CONFLICTING"
    STALE = "STALE"
    MISSING = "MISSING"
    INSUFFICIENT = "INSUFFICIENT"


class ClaimRequest(StrictModel):
    resource_id: str = Field(min_length=1)
    attribute: str = Field(min_length=1)
    requirement: EvidenceRequirement


class ResolutionResult(StrictModel):
    resource_id: str
    attribute: str
    requirement: EvidenceRequirement
    status: ResolutionStatus
    applicable_evidence_ids: list[str] = Field(default_factory=list)
    excluded_evidence_ids: list[str] = Field(default_factory=list)
    exclusion_reasons: dict[str, list[str]] = Field(default_factory=dict)
    conflicting_evidence_ids: list[str] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    explanation: str
    evaluated_at: datetime


class ResolutionReport(StrictModel):
    evaluated_at: datetime
    results: list[ResolutionResult]
    provenance: list[Provenance]


def _resources(snapshot: InfrastructureSnapshot) -> dict[str, str]:
    validated = InfrastructureSnapshot.model_validate(snapshot.model_dump(mode="python"))
    return {
        resource.id: section
        for section in InfrastructureSnapshot.model_fields
        if section != "failure_domain_coverage" and isinstance((items := getattr(validated, section)), list)
        for resource in items
    }


def _context_reasons(record: Evidence, requirement: EvidenceRequirement) -> list[str]:
    reasons = []
    if record.evidence_type != requirement.required_type:
        reasons.append("Evidence type does not satisfy policy")
    if (
        requirement.allowed_source_ids is not None
        and record.source_id not in requirement.allowed_source_ids
    ):
        reasons.append("Source is not allowed by policy")
    if requires_context(record) and not (record.measurement_method and record.measurement_scope):
        reasons.append("Tested evidence requires measurement_method and measurement_scope")
    if (record.measurement_method, record.measurement_scope) != (
        requirement.measurement_method, requirement.measurement_scope
    ):
        reasons.append("Measurement context does not match policy")
    return reasons


def _resolve(
    request: ClaimRequest, matching: list[Provenance], resources: dict[str, str],
    as_of: datetime,
) -> ResolutionResult:
    attribute = canonical_attribute(request.attribute)
    req = request.requirement
    reasons: dict[str, list[str]] = {}
    values = {}
    applicable = []
    stale = []
    claim_problem = None
    try:
        spec = semantic_spec(attribute)
        if resources.get(request.resource_id) not in spec.resource_sections:
            claim_problem = "Unknown resource or incompatible resource type"
    except ValueError as exc:
        claim_problem = str(exc)

    for p in matching:
        record = p.original
        problems = list(p.issues)
        problems.extend(_context_reasons(record, req))
        freshness = evaluate_freshness(record, as_of, req.max_age_seconds)
        if freshness != Freshness.CURRENT:
            problems.append(freshness.value)
        if problems:
            reasons[record.id] = sorted(set(problems))
            if reasons[record.id] == [Freshness.STALE.value]:
                stale.append(record.id)
        elif p.normalized_value is not None:
            applicable.append(record)
            values[record.id] = p.normalized_value

    # Without an age window, different observation instants do not establish concurrent facts.
    if req.max_age_seconds is None and len({
        r.observed_at or r.collected_at for r in applicable
    }) > 1:
        for record in applicable:
            reasons[record.id] = ["Different observation times; no policy comparison window"]
        applicable.clear()
        values.clear()

    conflicts = conflicting_ids(values)
    missing = []
    if claim_problem:
        status = ResolutionStatus.INSUFFICIENT
        explanation = claim_problem
        missing.append("Valid resource and supported attribute")
    elif conflicts:
        status = ResolutionStatus.CONFLICTING
        explanation = "Comparable applicable evidence disagrees; no source was preferred."
    elif values:
        status = ResolutionStatus.CONSISTENT
        explanation = "Applicable evidence agrees within the selected claim and time scope."
    elif not matching:
        status = ResolutionStatus.MISSING
        explanation = "No evidence for the requested resource and semantic attribute."
        missing.append(f"{req.required_type.value} evidence for {attribute}")
    elif len(stale) == len(matching):
        status = ResolutionStatus.STALE
        explanation = "All otherwise applicable records exceed the policy age limit."
        missing.append(f"Current {req.required_type.value} evidence")
    else:
        status = ResolutionStatus.INSUFFICIENT
        explanation = "Records exist but none satisfy the requested evidence contract."
        missing.append("Applicable evidence satisfying type, source, context, units and time")
    return ResolutionResult(
        resource_id=request.resource_id, attribute=attribute, requirement=req.model_copy(deep=True),
        status=status, applicable_evidence_ids=sorted(values),
        excluded_evidence_ids=sorted(reasons), exclusion_reasons=dict(sorted(reasons.items())),
        conflicting_evidence_ids=conflicts, missing_requirements=missing,
        explanation=explanation, evaluated_at=as_of,
    )


def resolve_evidence(
    snapshot: InfrastructureSnapshot, records: list[Evidence],
    requests: list[ClaimRequest], *, as_of: datetime,
) -> ResolutionReport:
    """Resolve requested claims; all input records remain in report provenance."""
    as_of = utc_time(as_of)
    resources = _resources(snapshot)
    provenance = []
    for record in unique_records(records):
        p = normalize_record(record)
        if record.resource_id not in resources:
            p.issues.append("Unknown resource ID")
        elif p.canonical_attribute is not None:
            if resources[record.resource_id] not in semantic_spec(
                p.canonical_attribute
            ).resource_sections:
                p.issues.append("Attribute is incompatible with resource type")
        provenance.append(p)
    validated_requests = [
        ClaimRequest.model_validate(request.model_dump(mode="python")) for request in requests
    ]
    for request in validated_requests:
        if not request.resource_id.strip() or not request.attribute.strip():
            raise ValueError("Claim resource and attribute must not be blank")
    # Stable output even when caller supplies requests and evidence in different orders.
    ordered = sorted(validated_requests, key=lambda r: (
        r.resource_id, canonical_attribute(r.attribute), r.requirement.model_dump_json(),
    ))
    indexed: dict[tuple[str, str], list[Provenance]] = {}
    for item in provenance:
        key = (item.original.resource_id, canonical_attribute(item.original.attribute))
        indexed.setdefault(key, []).append(item)
    return ResolutionReport(
        evaluated_at=as_of,
        results=[_resolve(request, indexed.get((request.resource_id, canonical_attribute(request.attribute)), []),
                          resources, as_of) for request in ordered],
        provenance=provenance,
    )
