import json

import pytest


def test_request_and_pure_stdout(invoke, request_path):
    code, out, err = invoke("assess", "--request", request_path, "--format", "json")
    assert code == 0 and not err
    assert json.loads(out)["assessment"]["overall_readiness"] == "READY"


def test_separate_inputs(invoke, separate):
    paths, stamp = separate
    code, out, err = invoke("assess", "--cluster", paths["snapshot"], "--policy", paths["policy"],
                            "--evidence", paths["evidence"], "--allocation", paths["allocation"],
                            "--as-of", stamp, "--format", "json")
    assert code == 0 and not err
    assert json.loads(out)["assessment"]["overall_readiness"] == "READY"


def test_referenced_request(invoke, separate, tmp_path):
    paths, stamp = separate
    request = tmp_path / "request.json"
    request.write_text(json.dumps({**{key: path.name for key, path in paths.items()}, "as_of": stamp}))
    assert invoke("assess", "--request", request)[0] == 0


@pytest.mark.parametrize("stamp", ["2026-12-31", "2026-12-31T00:00:00", "2026-12-31T00:00:00-00:00", "2026-99-99T00:00:00Z"])
def test_invalid_as_of(invoke, request_path, stamp):
    assert invoke("assess", "--request", request_path, "--as-of", stamp)[0] == 3


def test_deterministic_and_no_mutation(invoke, request_path):
    before = request_path.read_bytes()
    args = ("assess", "--request", request_path, "--format", "json")
    assert invoke(*args) == invoke(*args)
    assert request_path.read_bytes() == before


def test_conflicting_args(invoke, request_path):
    assert invoke("assess", "--request", request_path, "--cluster", request_path)[0] == 3


def test_offline_execution(invoke, request_path, monkeypatch):
    import socket
    def forbid(*args, **kwargs):
        pytest.fail("network access attempted")
    monkeypatch.setattr(socket.socket, "connect", forbid)
    monkeypatch.setattr(socket, "create_connection", forbid)
    assert invoke("assess", "--request", request_path)[0] == 0
