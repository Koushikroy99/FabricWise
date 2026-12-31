"""Local adapter contract and synthetic fixture parity (no network)."""
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from generate_data import EXTRA_EXAMPLES, example
from server import app

from fabricwise.adapters.file_import import read_document
from fabricwise.commands.actions import EXAMPLES
from fabricwise.commands.inputs import checked_request

CLIENT = TestClient(app, base_url="http://127.0.0.1")
ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "ready_workload": "READY",
    "insufficient_gpu_memory": "NOT_READY",
    "missing_gpu_nic_relationship": "INDETERMINATE",
    "degraded_network_link": "NOT_READY",
    "shared_failure_domain": "NOT_READY",
    "incomplete_evidence": "INDETERMINATE",
    "roce_v2_pfc_mismatch": "NOT_READY",
    "infiniband_active_ports": "INDETERMINATE",
    "roce_v2_congestion": "NOT_READY",
}


@pytest.mark.parametrize("name", [*EXAMPLES, *EXTRA_EXAMPLES])
def test_engine_fixture_parity(name):
    response = CLIENT.get(f"/api/v1/examples/{name}")
    assert response.status_code == 200
    payload = response.json()
    assert payload == example(name)
    assert payload["report"]["assessment"]["overall_readiness"] == EXPECTED[name]
    assert payload["report"]["synthetic"] is True
    node_ids = {x["id"] for x in payload["nodes"]}
    assert all(x["source"] in node_ids and x["target"] in node_ids for x in payload["edges"])
    generated = json.loads((ROOT / "console/public/assessments.json").read_text(encoding="utf-8"))
    assert next(e for e in generated if e["id"] == name) == payload


def test_json_import():
    data = read_document(ROOT / "examples/assessments/ready_workload.yaml")
    checked_request(data)
    response = CLIENT.post("/api/v1/assess", json=data)
    assert response.status_code == 200
    assert response.json()["report"]["assessment"]["overall_readiness"] == "READY"


@pytest.mark.parametrize("data", [{"snapshot": "../secret"}, {"as_of": "not-a-date"}])
def test_import_rejects_invalid(data):
    assert CLIENT.post("/api/v1/assess", json=data).status_code == 422


def test_duplicate_keys_rejected():
    assert CLIENT.post("/api/v1/assess", content='{"as_of":"a","as_of":"b"}',
                       headers={"Content-Type": "application/json"}).status_code == 422


def test_size_and_origin_limits():
    assert CLIENT.post("/api/v1/assess", content=b" " * (2 * 1024 * 1024 + 1),
                       headers={"Content-Type": "application/json"}).status_code == 413
    assert CLIENT.get("/api/v1/examples/ready_workload", headers={"Origin": "https://example.invalid"}).status_code == 403
    assert CLIENT.get("/api/v1/examples/ready_workload", headers={"Host": "example.invalid"}).status_code == 403


def test_unknown_example():
    assert CLIENT.get("/api/v1/examples/unknown").status_code == 404


@pytest.mark.parametrize("name,expected,key,status", [
    ("roce_v2_pfc_mismatch", "NOT_READY", "network.roce_v2.roce_pfc_state", "FAIL"),
    ("infiniband_active_ports", "INDETERMINATE", "network.infiniband.ib_port_state", "PASS"),
    ("roce_v2_congestion", "NOT_READY", "network.congestion.roce_cnp_ignored_rate", "FAIL"),
])
def test_transport_import(name, expected, key, status):
    data = read_document(ROOT / f"examples/assessments/{name}.yaml")
    response = CLIENT.post("/api/v1/assess", json=data)
    assert response.status_code == 200
    assessment = response.json()["report"]["assessment"]
    assert assessment["overall_readiness"] == expected
    assert any(f["requirement_id"] == key and f["status"] == status
               for f in assessment["policy_findings"])


def test_portable_snapshot_parity():
    source = (ROOT / "console/FabricWise_Console_Preview.html").read_text(encoding="utf-8")
    embedded = re.search(r'<script type="application/json" id="fabricwise-data">(.*?)</script>', source, re.S)
    assert embedded is not None
    data = json.loads(embedded.group(1))
    expected = json.loads((ROOT / "console/public/assessments.json").read_text(encoding="utf-8"))
    assert data == expected
    assert {item["id"] for item in data} == set(EXAMPLES) | set(EXTRA_EXAMPLES)
