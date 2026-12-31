"""Policy findings, deliberately without an overall readiness verdict."""
from datetime import datetime

from pydantic import Field

from fabricwise.evidence import ResolutionReport
from fabricwise.graph.results import ConnectivityResult, RedundancyResult
from fabricwise.models.assessment import Finding
from fabricwise.models.common import StrictModel


class PolicyResult(StrictModel):
    workload_id: str
    evaluated_at: datetime
    findings: list[Finding]
    summary_counts: dict[str, int]
    mandatory_failures: list[str]
    mandatory_unknowns: list[str]
    advisory_warnings: list[str]
    assumptions: list[str]
    limitations: list[str]
    evidence_report: ResolutionReport
    graph_evidence_report: ResolutionReport | None = None
    connectivity: list[ConnectivityResult] = Field(default_factory=list)
    redundancy: list[RedundancyResult] = Field(default_factory=list)
