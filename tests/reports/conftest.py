from pathlib import Path

import pytest

from fabricwise.assessment import assess, load_assessment_request
from fabricwise.reports import make_report


@pytest.fixture
def report():
    path=Path(__file__).resolve().parents[2]/"examples/assessments/degraded_network_link.yaml"
    request=load_assessment_request(path)
    result=assess(request.snapshot,request.policy,request.evidence,request.allocation,as_of=request.as_of,risk_policy=request.risk_policy)
    return make_report(result,request.policy,True)
