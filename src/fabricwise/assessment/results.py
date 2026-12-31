"""Serializable assessment contracts; existing Finding is unchanged."""
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from fabricwise.graph.results import FailureImpactResult
from fabricwise.models.assessment import Finding
from fabricwise.models.common import StrictModel
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import WorkloadPolicy
from fabricwise.policies.results import PolicyResult

from .allocation import CandidateAllocation


class Readiness(StrEnum):
    READY = "READY"
    NOT_READY = "NOT_READY"
    INDETERMINATE = "INDETERMINATE"


RiskKind = Literal["shared_failure_domain", "shared_rack", "shared_switch", "shared_link",
                   "single_point_of_failure", "reduced_redundancy"]


class RiskPolicy(StrictModel):
    blocking_kinds: list[RiskKind] = Field(default_factory=list)
    max_failure_probes: int = Field(default=12, ge=0, le=64, strict=True)

    @model_validator(mode="after")
    def unique_kinds(self):
        if len(self.blocking_kinds) != len(set(self.blocking_kinds)):
            raise ValueError("Duplicate blocking risk kind")
        return self


class InfrastructureRisk(StrictModel):
    id: str
    kind: str
    semantics: Literal["SUPPORTED_FINDING", "EVIDENCE_GAP", "HYPOTHETICAL"]
    finding_ids: list[str]
    resource_ids: list[str]
    evidence_ids: list[str]
    explanation: str


class Recommendation(StrictModel):
    finding_id: str
    priority: int
    resource_ids: list[str]
    action: str


class CrossLayerAssessment(StrictModel):
    assessment_id: str
    workload_id: str
    candidate_allocation_id: str
    allocation: CandidateAllocation
    evaluated_at: datetime
    overall_readiness: Readiness
    summary_counts: dict[str, int]
    mandatory_failure_ids: list[str]
    mandatory_unknown_ids: list[str]
    policy_findings: list[Finding]
    cross_layer_findings: list[Finding]
    infrastructure_risks: list[InfrastructureRisk]
    recommendations: list[Recommendation]
    supporting_evidence_ids: list[str]
    affected_resource_ids: list[str]
    assumptions: list[str]
    limitations: list[str]
    policy_result: PolicyResult
    risk_policy: RiskPolicy
    failure_impacts: list[FailureImpactResult]
    scoped_port_ids: list[str]
    scoped_link_ids: list[str]


class AssessmentRequest(StrictModel):
    """Self-contained offline input, including an explicit evaluation time."""
    synthetic: bool = False
    snapshot: InfrastructureSnapshot
    policy: WorkloadPolicy
    evidence: list[Evidence]
    allocation: CandidateAllocation
    as_of: datetime
    risk_policy: RiskPolicy = Field(default_factory=RiskPolicy)
