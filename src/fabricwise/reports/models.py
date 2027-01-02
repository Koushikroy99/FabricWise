"""Versioned report envelope; no assessment execution during rendering."""
from typing import Literal

from pydantic import model_serializer, model_validator

from fabricwise.assessment.results import CrossLayerAssessment
from fabricwise.assessment.summary import finding_id, summarize
from fabricwise.evidence.freshness import utc_time
from fabricwise.models.common import StrictModel
from fabricwise.models.workload import WorkloadPolicy


class AssessmentReport(StrictModel):
    report_schema_version: Literal["1.0"] = "1.0"
    synthetic: bool | None = None
    workload_policy: WorkloadPolicy | None = None
    raw_evidence_values_omitted: Literal[True] = True
    assessment: CrossLayerAssessment

    def _preserve_legacy_network_fields(self, policy_data):
        """Keep absent optional transport fields absent in saved early-alpha reports."""
        if self.workload_policy is not None and isinstance(policy_data, dict):
            net = self.workload_policy.workload.network
            serialized = policy_data.get("workload", {}).get("network")
            if isinstance(serialized, dict):
                for field in ("roce_v2", "infiniband", "congestion"):
                    if field not in net.model_fields_set and getattr(net, field) is None:
                        serialized.pop(field, None)
        return policy_data

    def serialized_workload_policy(self):
        if self.workload_policy is None:
            return None
        return self._preserve_legacy_network_fields(self.workload_policy.model_dump(mode="json"))

    @model_serializer(mode="wrap")
    def serialize_saved_report(self, handler):
        data = handler(self)
        self._preserve_legacy_network_fields(data.get("workload_policy"))
        return data

    @model_validator(mode="after")
    def verify_summary(self) -> "AssessmentReport":
        a = self.assessment
        stamp = utc_time(a.evaluated_at)
        if a.workload_id != a.allocation.workload_id or a.candidate_allocation_id != a.allocation.id:
            raise ValueError("Inconsistent allocation identity")
        if self.workload_policy and self.workload_policy.workload.id != a.workload_id:
            raise ValueError("Inconsistent policy identity")
        findings = a.policy_findings + a.cross_layer_findings
        if summarize(findings) != (a.overall_readiness, a.summary_counts,
                                    a.mandatory_failure_ids, a.mandatory_unknown_ids):
            raise ValueError("Inconsistent assessment summary")
        if a.policy_result.findings != a.policy_findings or a.policy_result.workload_id != a.workload_id:
            raise ValueError("Inconsistent policy findings")
        if utc_time(a.policy_result.evaluated_at) != stamp or any(utc_time(f.evaluated_at) != stamp for f in findings):
            raise ValueError("Inconsistent assessment timestamps")
        ids = {finding_id(f) for f in findings}
        if any(r.finding_id not in ids for r in a.recommendations) or any(
            not set(r.finding_ids) <= ids for r in a.infrastructure_risks
        ):
            raise ValueError("Report references unknown finding")
        if a.recommendations != sorted(a.recommendations, key=lambda r: (r.priority, r.finding_id)):
            raise ValueError("Report recommendation ordering is inconsistent")
        for report in (a.policy_result.evidence_report, a.policy_result.graph_evidence_report):
            if report:
                evidence_ids = {p.original.id for p in report.provenance}
                if len(evidence_ids) != len(report.provenance) or utc_time(report.evaluated_at) != stamp:
                    raise ValueError("Report provenance identity or timestamp is inconsistent")
                for claim in report.results:
                    if utc_time(claim.evaluated_at) != stamp or not set(
                        claim.applicable_evidence_ids + claim.excluded_evidence_ids + claim.conflicting_evidence_ids
                    ) <= evidence_ids:
                        raise ValueError("Report claim references unknown evidence or time")
                for p in report.provenance:
                    if p.original.value is not None:
                        raise ValueError("Report must omit raw evidence payloads")
        return self


def make_report(result: CrossLayerAssessment, policy: WorkloadPolicy | None = None, synthetic: bool | None = None) -> AssessmentReport:
    data = result.model_dump(mode="json")
    for name in ("evidence_report", "graph_evidence_report"):
        report = data["policy_result"][name]
        if report:
            for p in report["provenance"]:
                p["original"]["value"] = None
    # Current reports retain the current normalized policy shape. Historical
    # reports loaded from disk retain their original optional field presence.
    canonical_policy = WorkloadPolicy.model_validate(policy.model_dump(mode="python")) if policy else None
    return AssessmentReport(assessment=CrossLayerAssessment.model_validate(data),
                            workload_policy=canonical_policy, synthetic=synthetic)
