"""Stable, serializable analysis contracts; no hardware-readiness verdicts."""

import hashlib
import json
from datetime import datetime
from enum import StrEnum

from pydantic import Field

from fabricwise.models.common import StrictModel


class GraphStatus(StrEnum):
    MODELED_CONNECTED = "MODELED_CONNECTED"
    MODELED_DISCONNECTED = "MODELED_DISCONNECTED"
    OPERATIONAL_UNKNOWN = "OPERATIONAL_UNKNOWN"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class OperationalStatus(StrEnum):
    OPERATIONAL_UNKNOWN = "OPERATIONAL_UNKNOWN"
    MODELED_BLOCKED_BY_OBSERVED_DOWN = "MODELED_BLOCKED_BY_OBSERVED_DOWN"


class PathDiversity(StrEnum):
    LINK = "link"
    SWITCH = "switch"
    FAILURE_DOMAIN = "failure_domain"


class RedundancyStatus(StrEnum):
    MODELED_DIVERSITY_MET = "MODELED_DIVERSITY_MET"
    MODELED_DIVERSITY_NOT_MET = "MODELED_DIVERSITY_NOT_MET"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class ModeledPath(StrictModel):
    port_ids: list[str]
    link_ids: list[str]
    switch_ids: list[str]
    adapter_ids: list[str]
    failure_domain_ids: list[str]
    uncovered_resource_ids: list[str]
    resource_ids: list[str]


class AnalysisResult(StrictModel):
    analysis_id: str
    analysis_type: str
    resource_ids: list[str]
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    paths: list[ModeledPath] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    explanation: str
    evaluated_at: datetime


class ConnectivityResult(AnalysisResult):
    status: GraphStatus
    source: str
    destination: str
    relevant_link_ids: list[str] = Field(default_factory=list)
    relevant_switch_ids: list[str] = Field(default_factory=list)
    paths_truncated: bool = False
    operational_status: OperationalStatus = OperationalStatus.OPERATIONAL_UNKNOWN
    observed_down_link_ids: list[str] = Field(default_factory=list)
    operational_unknown_link_ids: list[str] = Field(default_factory=list)


class RedundancyResult(AnalysisResult):
    status: RedundancyStatus
    source: str
    destination: str
    path_diversity: PathDiversity
    minimum_independent_paths: int
    independent_path_count: int
    count_is_exact: bool


class FailureImpactResult(AnalysisResult):
    status: GraphStatus
    failed_resource_id: str
    failure_type: str
    removed_resource_ids: list[str]
    affected_endpoint_ids: list[str]
    potentially_affected_gpu_relationship_ids: list[str]
    lost_paths: list[ModeledPath]
    remaining_paths: list[ModeledPath]
    before: ConnectivityResult
    after: ConnectivityResult
    redundancy_before: RedundancyResult
    redundancy_after: RedundancyResult


class DependencyResult(AnalysisResult):
    status: GraphStatus
    query: str
    related_resource_ids: list[str] = Field(default_factory=list)
    relationship_ids: list[str] = Field(default_factory=list)


def analysis_id(kind: str, *parts: object) -> str:
    """Hash a stable canonical query identity, not an implicit clock."""
    data = json.dumps([kind, *parts], sort_keys=True, default=str, separators=(",", ":"))
    return f"{kind}-{hashlib.sha256(data.encode()).hexdigest()[:16]}"
