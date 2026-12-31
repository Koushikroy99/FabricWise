import json

import pytest


@pytest.mark.parametrize("kind,key", [("snapshot","snapshot"),("policy","policy"),("evidence","evidence"),("allocation","allocation")])
def test_explicit_schema(invoke, separate, kind, key):
    paths, _ = separate
    code, out, _ = invoke("validate", "--type", kind, "--input", paths[key], "--format", "json")
    assert code == 0 and json.loads(out)["status"] == "VALID"


def test_request_schema_only(invoke, request_path, monkeypatch):
    monkeypatch.setattr("fabricwise.commands.actions.assess", lambda *a, **k: pytest.fail("assessment called"))
    assert invoke("validate", "--type", "request", request_path)[0] == 0


def test_schema_mismatch(invoke, separate):
    paths, _ = separate
    assert invoke("validate", "--type", "policy", paths["snapshot"])[0] == 3


def test_legacy_commands(invoke, request_path):
    root = request_path.parents[2]
    assert invoke("check-model", root/"examples/clusters/small_cluster.yaml")[0] == 0
    code, out, _ = invoke("validate", root/"examples/cluster.json", "--policy", root/"examples/policy.json", "--format", "json")
    assert code in (0,1,2) and json.loads(out)["schema_version"] == "fabricwise/report/v1alpha1"
