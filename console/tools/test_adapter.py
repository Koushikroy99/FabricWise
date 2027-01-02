"""Local adapter contract and synthetic fixture parity (no network)."""
import hashlib
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from generate_data import example
from server import app

from fabricwise.adapters.file_import import read_document
from fabricwise.commands.actions import EXAMPLES
from fabricwise.commands.inputs import checked_request

CLIENT = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000), headers={"X-FabricWise-Request": "local-console"})
ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "atlas_roce": "NOT_READY",
    "orion_hpc": "INDETERMINATE",
    "meridian_ai": "NOT_READY",
    "qualification_pass": "READY",
    "qualification_fail": "NOT_READY",
    "qualification_missing": "INDETERMINATE",
    "ready_workload": "READY",
    "insufficient_gpu_memory": "NOT_READY",
    "missing_gpu_nic_relationship": "INDETERMINATE",
    "degraded_network_link": "NOT_READY",
    "shared_failure_domain": "NOT_READY",
    "incomplete_evidence": "INDETERMINATE",
    "roce_v2_pfc_mismatch": "NOT_READY",
    "infiniband_active_ports": "INDETERMINATE",
    "roce_v2_congestion": "NOT_READY",
    "roce_v2_queue_congestion": "NOT_READY",
    "numa_affinity_local": "READY",
    "numa_affinity_cross": "NOT_READY",
    "numa_affinity_missing": "INDETERMINATE",
}


@pytest.mark.parametrize("name", list(EXAMPLES))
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
    assert {item["id"] for item in data} == set(EXAMPLES)


def test_approved_console_source_unchanged():
    """Intentional visual revisions require a separate reviewed baseline update."""
    import hashlib

    baseline = json.loads((ROOT / "console/tools/approved_ui_hashes.json").read_text())
    for name, checksum in baseline.items():
        assert hashlib.sha256((ROOT / "console" / name).read_bytes()).hexdigest() == checksum, name


def test_onboarding_route():
    data = read_document(ROOT / "examples/assessments/numa_affinity_local.yaml")
    packet = read_document(ROOT / "examples/onboarding/temperature_packet.json")
    response = CLIENT.post("/api/v1/onboard", json={"request": data, "packet": packet,
                           "preset": "gpu-health-v1", "thresholds": {"max_age_seconds": 300, "max_temperature_c": 80},
                           "classification": "ADVISORY"})
    assert response.status_code == 200
    result = response.json()
    assert result["summary"]["new_records"] == 1
    rows = result["bundle"]["report"]["assessment"]["policy_findings"]
    assert any(f["requirement_id"] == "qualification.gpu_temperature_c" and f["status"] == "UNKNOWN"
               and f["classification"] == "ADVISORY" for f in rows)
    assert CLIENT.post("/api/v1/onboard", json={"request": data, "packet": {"bad": True}}).status_code == 422
    assert CLIENT.post("/api/v1/onboard", json={"request": data, "packet": {**packet, "synthetic": False}}).status_code == 422
    assert CLIENT.post("/api/v1/onboard", content=b"x" * (2 * 1024 * 1024 + 1),
                       headers={"Content-Type": "application/json"}).status_code == 413

def test_editable_demo_request_roundtrip():
    original = CLIENT.get("/api/v1/requests/atlas_roce")
    assert original.status_code == 200
    data = original.json()
    assert data["synthetic"] is True
    response = CLIENT.post("/api/v1/assess", json=data)
    assert response.status_code == 200
    assert response.json()["report"] == example("atlas_roce")["report"]
    data["allocation"]["gpu_ids"] = ["nonexistent"]
    assert CLIENT.post("/api/v1/assess", json=data).status_code == 422
    assert CLIENT.get("/api/v1/requests/not-an-example").status_code == 404
    assert CLIENT.get("/api/v1/requests/atlas_roce", headers={"Origin": "https://example.invalid"}).status_code == 403


def test_legacy_bundle_exact_parity():
    hashes = json.loads((ROOT / "console/tools/alpha3_bundle_hashes.json").read_text())
    assert len(hashes) == 16
    for name, expected in hashes.items():
        actual = hashlib.sha256(json.dumps(example(name), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        assert actual == expected, name


def test_distinct_demo_architectures():
    expected = {"atlas_roce": (2, 4, 4, 12), "orion_hpc": (0, 2, 4, 4), "meridian_ai": (1, 2, 2, 4)}
    for name, counts in expected.items():
        b = example(name)
        switches = [n for n in b["nodes"] if n["type"] == "Switch"]
        assert (sum(n["attributes"]["role"] == "spine" for n in switches),
                sum(n["attributes"]["role"] == "leaf" for n in switches),
                sum(n["type"] == "NetworkAdapter" for n in b["nodes"]),
                sum(e["relationship"] == "physical" for e in b["edges"])) == counts
    orion = CLIENT.get("/api/v1/requests/orion_hpc").json()
    assert all(x["media"] == "infiniband" for x in orion["snapshot"]["network_links"])


def test_security_headers_and_local_request_boundary():
    r = CLIENT.get("/api/v1/requests/atlas_roce")
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert CLIENT.get("/openapi.json").status_code == 404
    assert CLIENT.get("/api/v1/requests/atlas_roce", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert CLIENT.post("/api/v1/assess", headers={"X-FabricWise-Request": ""}, json={}).status_code == 403
    remote = TestClient(app, base_url="http://127.0.0.1", client=("192.0.2.1", 5555))
    assert remote.get("/api/v1/requests/atlas_roce", headers={"X-Forwarded-For": "127.0.0.1"}).status_code == 403


@pytest.mark.parametrize("secret", [
    "password=example-test-only",
    "-----BEGIN PRIVATE KEY-----",
    "https://user:fake-password@example.invalid/",
    "Bearer dummyToken123456789",
    "ghp_abcdefghijklmnopqrstuvwxyz0000000000",
])
def test_secret_rejected_without_echo(secret):
    data = CLIENT.get("/api/v1/requests/atlas_roce").json()
    data["snapshot"]["nodes"][0]["hostname"] = secret
    response = CLIENT.post("/api/v1/assess", json=data)
    assert response.status_code == 422
    assert "credential" in response.text
    assert secret not in response.text
    packet = {"request": data, "packet": {}}
    response = CLIENT.post("/api/v1/onboard", json=packet)
    assert response.status_code == 422
    assert secret not in response.text


def test_secret_key_and_no_file_reference():
    data = CLIENT.get("/api/v1/requests/atlas_roce").json()
    data["apiKey"] = "example-not-real"
    response = CLIENT.post("/api/v1/assess", json=data)
    assert response.status_code == 422
    assert "example-not-real" not in response.text
    assert CLIENT.post("/api/v1/assess", json={"snapshot": "/etc/passwd"}).status_code == 422
