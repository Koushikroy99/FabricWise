import json

import pytest

from fabricwise.assessment import assess, load_assessment_request
from fabricwise.reports import AssessmentReport, make_report, render


@pytest.fixture(scope="module")
def payload():
    req=load_assessment_request("examples/assessments/degraded_network_link.yaml")
    result=assess(req.snapshot,req.policy,req.evidence,req.allocation,as_of=req.as_of,risk_policy=req.risk_policy)
    return render(make_report(result,req.policy,True),"json")


@pytest.mark.parametrize("mutation", ["risk", "recommendation", "claim", "duplicate_provenance", "claim_time"])
def test_corrupt_report_rejected(payload, mutation):
    raw=json.loads(payload)
    assessment=raw["assessment"]
    evidence=assessment["policy_result"]["evidence_report"]
    if mutation=="risk":
        assessment["infrastructure_risks"][0]["finding_ids"]=["fake"]
    elif mutation=="recommendation":
        assessment["recommendations"][0]["finding_id"]="fake"
    elif mutation=="claim":
        evidence["results"][0]["applicable_evidence_ids"]=["fake"]
    elif mutation=="duplicate_provenance":
        evidence["provenance"].append(evidence["provenance"][0])
    else:
        evidence["results"][0]["evaluated_at"]="2025-01-01T00:00:00Z"
    with pytest.raises(ValueError):
        AssessmentReport.model_validate(raw)
