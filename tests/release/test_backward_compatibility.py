"""Alpha.1 replay and saved-report contract, frozen from the prior local release."""
import gzip
import hashlib
import json
from pathlib import Path

import pytest

from fabricwise.adapters.file_import import read_document
from fabricwise.cli import main
from fabricwise.commands.actions import execute_request
from fabricwise.commands.inputs import checked_request
from fabricwise.reports import render

ROOT = Path(__file__).resolve().parents[2]
LEGACY = json.loads(gzip.decompress((Path(__file__).parent / "fixtures/alpha1_reports.json.gz").read_bytes()))
CODES = {"READY": 0, "NOT_READY": 1, "INDETERMINATE": 2}


@pytest.mark.parametrize("name", sorted(LEGACY))
def test_alpha1_replay_is_exact(name):
    fixture = LEGACY[name]
    path = ROOT / "examples/assessments" / (name + ".yaml")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == fixture["request_sha256"]
    request = checked_request(read_document(path))
    assert request.policy.workload.network.affinity is None
    report = execute_request(request)
    assert report.model_dump(mode="json") == fixture["report"]
    assert render(report, "terminal") == fixture["terminal"]
    assert render(report, "markdown") == fixture["markdown"]


@pytest.mark.parametrize("name", sorted(LEGACY))
def test_alpha1_saved_report_renders(name, tmp_path, capsys):
    fixture = LEGACY[name]
    path = tmp_path / "alpha1.json"
    path.write_text(json.dumps(fixture["report"]), encoding="utf-8")
    for fmt in ("json", "terminal", "markdown"):
        assert main(["report", "--input", str(path), "--format", fmt]) == 0
        output = capsys.readouterr()
        assert not output.err
        if fmt == "json":
            assert json.loads(output.out) == fixture["report"]
        else:
            assert output.out == fixture[fmt]


@pytest.mark.parametrize("name", sorted(LEGACY))
def test_alpha1_cli_assess(name, capsys):
    fixture = LEGACY[name]
    path = ROOT / "examples/assessments" / (name + ".yaml")
    assert main(["assess", "--request", str(path), "--format", "json"]) == CODES[
        fixture["report"]["assessment"]["overall_readiness"]]
    result = capsys.readouterr()
    assert not result.err
    assert json.loads(result.out) == fixture["report"]


def test_active_affinity_remains_serialized():
    request = checked_request(read_document(ROOT / "examples/assessments/numa_affinity_local.yaml"))
    policy = request.policy.model_dump(mode="json")
    assert policy["workload"]["network"]["affinity"]["require_same_numa"] is True
    report = execute_request(request)
    assert report.model_dump(mode="json")["workload_policy"]["workload"]["network"]["affinity"]


def test_null_affinity_is_equivalent_to_omission():
    data = read_document(ROOT / "examples/assessments/ready_workload.yaml")
    data["policy"]["workload"]["network"]["affinity"] = None
    report = execute_request(checked_request(data))
    assert report.model_dump(mode="json") == LEGACY["ready_workload"]["report"]


EARLY_WHEEL = json.loads(gzip.decompress((Path(__file__).parent / "fixtures/alpha1_wheel_reports.json.gz").read_bytes()))


@pytest.mark.parametrize("name", sorted(EARLY_WHEEL))
def test_early_alpha1_wheel_report_remains_exact(name, tmp_path, capsys):
    fixture = EARLY_WHEEL[name]
    path = tmp_path / "early-alpha1.json"
    path.write_text(json.dumps(fixture["report"]), encoding="utf-8")
    for fmt in ("json", "terminal", "markdown"):
        assert main(["report", "--input", str(path), "--format", fmt]) == 0
        output = capsys.readouterr()
        assert not output.err
        if fmt == "json":
            assert json.loads(output.out) == fixture["report"]
        else:
            assert output.out == fixture[fmt]


@pytest.mark.parametrize("name", sorted(EARLY_WHEEL))
def test_early_alpha1_wheel_decisions_match_replay(name):
    fixture = EARLY_WHEEL[name]
    path = ROOT / "examples/assessments" / (name + ".yaml")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == fixture["request_sha256"]
    current = execute_request(checked_request(read_document(path))).model_dump(mode="json")["assessment"]
    prior = fixture["report"]["assessment"]
    # The earlier alpha.1 wheel predates transport policy normalization. Its
    # original assessment identity is retained when rendering saved reports,
    # but replay uses the later alpha.1 source's canonical identity.
    for key in ("overall_readiness", "summary_counts", "policy_findings", "cross_layer_findings",
                "mandatory_failure_ids", "mandatory_unknown_ids"):
        assert current[key] == prior[key]
