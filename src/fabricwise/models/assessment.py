from datetime import datetime

from pydantic import Field

from .common import Resource, StrictModel
from .enums import ResultStatus
from .workload import Classification


class Finding(StrictModel):
    rule_id: str
    status: ResultStatus
    severity: str
    resource_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    explanation: str
    recommendation: str | None = None
    evaluated_at: datetime
    requirement_id: str | None = None
    classification: Classification = Classification.MANDATORY
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
class Assessment(Resource):
    workload_id: str
    overall_status: str
    findings: list[Finding]
