import json

import pytest


@pytest.mark.parametrize("fmt", ["terminal", "json", "markdown"])
def test_report_without_reassessment(invoke, saved_report, fmt, monkeypatch):
    monkeypatch.setattr("fabricwise.commands.actions.assess", lambda *a, **k: pytest.fail("assessment called"))
    code, out, err = invoke("report", "--input", saved_report, "--format", fmt)
    assert code == 0 and "READY" in out and not err


@pytest.mark.parametrize("change", ["version", "summary", "missing", "raw"])
def test_malformed_report(invoke, saved_report, change):
    data = json.loads(saved_report.read_text())
    if change == "version":
        data["report_schema_version"] = "99"
    elif change == "summary":
        data["assessment"]["overall_readiness"] = "NOT_READY"
    elif change == "missing":
        del data["assessment"]
    else:
        data["assessment"]["policy_result"]["evidence_report"]["provenance"][0]["original"]["value"] = "SECRET"
    saved_report.write_text(json.dumps(data))
    code, out, err = invoke("report", "--input", saved_report)
    assert code == 3 and not out and "SECRET" not in err
