import json
from importlib.resources import files

import pytest

from fabricwise.commands.actions import EXAMPLES


@pytest.mark.parametrize("name,expected,code", [
    ("ready_workload","READY",0),("insufficient_gpu_memory","NOT_READY",1),
    ("missing_gpu_nic_relationship","INDETERMINATE",2),("degraded_network_link","NOT_READY",1),
    ("shared_failure_domain","NOT_READY",1),("incomplete_evidence","INDETERMINATE",2)])
def test_actual_examples(invoke, name, expected, code, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    got, out, err = invoke("examples", "run", name, "--format", "json")
    assert got == code and not err
    data = json.loads(out)
    assert data["synthetic"] and data["assessment"]["overall_readiness"] == expected


def test_catalog(invoke, request_path):
    code, out, err = invoke("examples")
    assert code == 0 and not err
    for name in EXAMPLES:
        assert name in out
        assert files("fabricwise.example_data").joinpath(name+".yaml").read_bytes() == (request_path.parent/(name+".yaml")).read_bytes()
    assert "SYNTHETIC" in invoke("examples", "show", "ready_workload")[1]
