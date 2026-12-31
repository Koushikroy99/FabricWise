import json
from pathlib import Path

import pytest

from fabricwise.adapters.file_import import read_document
from fabricwise.cli import main

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def request_path():
    return ROOT / "examples/assessments/ready_workload.yaml"


@pytest.fixture
def invoke(capsys):
    def run(*args):
        code = main([str(a) for a in args])
        got = capsys.readouterr()
        return code, got.out, got.err
    return run


@pytest.fixture
def separate(tmp_path, request_path):
    data = read_document(request_path)
    paths = {}
    for key in ("snapshot", "policy", "evidence", "allocation"):
        path = tmp_path / (key + " input.json")
        path.write_text(json.dumps({"evidence": data[key]} if key == "evidence" else data[key]), encoding="utf-8")
        paths[key] = path
    return paths, data["as_of"]


@pytest.fixture
def saved_report(tmp_path, invoke, request_path):
    path = tmp_path / "report.json"
    assert invoke("assess", "--request", request_path, "--format", "json", "--output", path)[0] == 0
    return path
