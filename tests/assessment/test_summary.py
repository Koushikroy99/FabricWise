from datetime import UTC, datetime

import pytest

from fabricwise.assessment.summary import summarize
from fabricwise.models.assessment import Finding


def f(id,status,classification="MANDATORY"):
    return Finding(rule_id=id,requirement_id=id,status=status,classification=classification,
                   severity="test",explanation="synthetic",evaluated_at=datetime(2026,12,31,tzinfo=UTC))


@pytest.mark.parametrize("states,expected", [(["PASS"],"READY"),(["FAIL"],"NOT_READY"),(["UNKNOWN"],"INDETERMINATE"),
                                             (["PASS","UNKNOWN"],"INDETERMINATE"),(["FAIL","UNKNOWN"],"NOT_READY")])
def test_states(states,expected):
    overall,counts,fails,unknown=summarize([f(str(i),s) for i,s in enumerate(states)])
    assert overall==expected
    assert sum(counts.values())==len(states)
    assert len(fails)==states.count("FAIL") and len(unknown)==states.count("UNKNOWN")


def test_advisory():
    assert summarize([f("mandatory","PASS"), f("advisory","WARNING","ADVISORY")])[0]=="READY"


def test_no_mandatory_is_not_ready():
    assert summarize([f("advisory","PASS","ADVISORY")])[0]=="INDETERMINATE"
