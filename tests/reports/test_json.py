import json

from fabricwise.reports import AssessmentReport, render


def test_json_roundtrip(report):
    raw=render(report,"json")
    assert raw==render(AssessmentReport.model_validate_json(raw),"json")
    data=json.loads(raw)
    assert data["report_schema_version"]=="1.0"
    assert data["assessment"]["recommendations"]


def test_provenance(report):
    provenance=report.assessment.policy_result.evidence_report.provenance
    assert provenance
    for item in provenance:
        assert item.original.value is None
        assert item.original.id and item.original.source_id and item.original.collected_at


def test_raw_payload_omitted_without_mutating_result(report):
    from fabricwise.reports import make_report
    actual = report.assessment.model_copy(deep=True)
    actual.policy_result.evidence_report.provenance[0].original.value = {"password": "SENSITIVE_SENTINEL"}
    updated = make_report(actual, report.workload_policy, True)
    assert "SENSITIVE_SENTINEL" not in render(updated, "json")
    assert actual.policy_result.evidence_report.provenance[0].original.value["password"] == "SENSITIVE_SENTINEL"
