"""Security and connector regression tests; no live endpoints or secrets."""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from generate_data import example_input
from team_connectors import ConnectorError, pull_metrics
from team_server import Vault, create_app

from fabricwise.commands.inputs import checked_request


@pytest.fixture
def setup(tmp_path):
    tokens = {role: secrets.token_urlsafe(32) for role in ("admin", "engineer", "viewer", "auditor")}
    data = example_input("ready_workload")
    data["synthetic"] = False
    port = data["snapshot"]["network_ports"][0]["id"]
    config = {"projects": {"one": {"connectors": [{"name": "inventory", "type": "netbox", "url": "https://example.invalid",
               "mappings": [{"resource_id": port, "kind": "interfaces", "id": 12}]}]}, "two": {"connectors": []}},
              "users": {role: {"token_sha256": hashlib.sha256(token.encode()).hexdigest(), "projects": {"one": role}}
                        for role, token in tokens.items()}}
    config["users"]["admin"]["projects"]["two"] = "admin"
    vault = Vault(tmp_path / "vault", secrets.token_bytes(32))
    calls = []

    def transport(c, path, params=None):
        calls.append(path)
        return {"id": 12, "mtu": 9000, "enabled": True, "name": "PRIVATE_CUSTOMER_HOST", "speed": 100000000}

    app = create_app(config, vault, transport)
    client = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000),
                        headers={"X-FabricWise-Request": "team-console"})
    auth = {r: {"Authorization": "Bearer " + t} for r, t in tokens.items()}
    return client, auth, data, vault, calls


BASE = "/api/team/v1/projects"


def test_role_scope_and_projection(setup):
    c, a, data, vault, calls = setup
    assert c.get(BASE).status_code == 401
    assert c.get(BASE, headers={"Authorization": "Bearer " + "x"*43}).status_code == 401
    assert c.post(BASE+"/one/import", json=data, headers=a["viewer"]).status_code == 403
    assert c.get(BASE+"/two", headers=a["viewer"]).status_code == 404
    assert c.post(BASE+"/one/import", json=data, headers=a["engineer"]).status_code == 200
    summary = c.get(BASE+"/one", headers=a["viewer"]).json()
    assert set(summary) == {"state", "counts", "evaluated_at", "synthetic", "connectors"}
    assert c.get(BASE+"/one/details", headers=a["viewer"]).status_code == 403
    assert c.get(BASE+"/one/audit", headers=a["engineer"]).status_code == 403
    assert c.get(BASE+"/one/audit", headers=a["auditor"]).status_code == 200
    assert c.get(BASE+"/one/details", headers=a["auditor"]).status_code == 403
    assert c.get(BASE+"/one/connectors", headers=a["viewer"]).status_code == 403
    assert c.get(BASE+"/one/details", headers=a["engineer"]).status_code == 200
    assert c.get(BASE+"/two", headers=a["admin"]).json()["state"] == "EMPTY"
    assert b"snapshot" not in (vault.root/"one.enc").read_bytes()
    assert not calls


def test_netbox_read_only_and_redacted(setup):
    c, a, data, _, calls = setup
    assert c.post(BASE+"/one/import", json=data, headers=a["admin"]).status_code == 200
    before = c.get(BASE+"/one", headers=a["viewer"]).json()["state"]
    r = c.post(BASE+"/one/connectors/inventory/sync", headers=a["engineer"])
    assert r.status_code == 200, r.text
    assert calls == ["/api/dcim/interfaces/12/"]
    assert r.json()["state"] == before
    assert "PRIVATE_CUSTOMER_HOST" not in c.get(BASE+"/one/details", headers=a["engineer"]).text
    assert "https://" not in c.get(BASE+"/one/connectors", headers=a["engineer"]).text
    assert "inventory_reconciliation" in c.get(BASE+"/one/details", headers=a["engineer"]).json()


def test_synthetic_and_cross_origin(setup):
    c, a, data, _, calls = setup
    data["synthetic"] = True
    assert c.post(BASE+"/one/import", json=data, headers=a["admin"]).status_code == 200
    assert c.post(BASE+"/one/connectors/inventory/sync", headers=a["engineer"]).status_code == 409
    assert not calls
    assert c.get(BASE, headers={**a["admin"], "Origin": "https://evil.invalid"}).status_code == 403
    assert c.get(BASE, headers={**a["admin"], "Host": "evil.invalid"}).status_code == 403
    assert c.post(BASE+"/one/import", json=data, headers={**a["admin"], "X-FabricWise-Request": ""}).status_code == 403


def test_credentials_and_aad(setup):
    c, a, data, vault, _ = setup
    assert c.post(BASE+"/one/import", json={**data, "password": "secret-value"}, headers=a["admin"]).status_code == 422
    assert c.post(BASE+"/one/import", json=data, headers=a["admin"]).status_code == 200
    (vault.root/"two.enc").write_bytes((vault.root/"one.enc").read_bytes())
    (vault.root/"two.enc").chmod(0o600)
    assert c.get(BASE+"/two", headers=a["admin"]).status_code == 500


def metric_input():
    data = example_input("ready_workload")
    data["synthetic"] = False
    request = checked_request(data)
    config = {"name": "dcgm", "mappings": [{"attribute": "gpu_temperature_c",
              "resource_id": request.snapshot.gpus[0].id, "metric": "DCGM_FI_DEV_GPU_TEMP",
              "labels": {"UUID": "gpu-test"}}]}
    now = datetime.now(UTC)
    return request, config, now


def test_prometheus_original_timestamp_and_repeat():
    request, config, now = metric_input()
    ts = (now-timedelta(seconds=20)).timestamp()
    def transport(c, path, params):
        assert path == "/api/v1/query"
        assert params["query"] == 'DCGM_FI_DEV_GPU_TEMP{UUID="gpu-test"}[5m]'
        return {"status": "success", "data": {"resultType": "matrix", "result": [
            {"metric": {"UUID": "gpu-test"}, "values": [[ts, "45"]]}]}}
    result, outcome = pull_metrics(request, config, transport, now)
    assert outcome["accepted"] == 1
    record = next(r for r in result.evidence if r.source_id == "dcgm")
    assert record.observed_at == datetime.fromtimestamp(ts, UTC)
    assert record.measurement_method != "nvidia_smi"
    repeated, outcome = pull_metrics(result, config, transport, now+timedelta(seconds=1))
    assert len(repeated.evidence) == len(result.evidence)


@pytest.mark.parametrize("bad", ["duplicate", "wrong_label", "stale", "nan"])
def test_prometheus_fail_closed(bad):
    request, config, now = metric_input()
    item = {"metric": {"UUID": "different" if bad == "wrong_label" else "gpu-test"},
            "values": [[(now-timedelta(seconds=500 if bad=="stale" else 10)).timestamp(), "NaN" if bad=="nan" else "50"]]}
    def transport(c, path, params):
        return {"status": "success", "data": {"resultType": "matrix", "result": [item, item] if bad=="duplicate" else [item]}}
    if bad in ("duplicate", "wrong_label"):
        with pytest.raises(ConnectorError):
            pull_metrics(request, config, transport, now)
    else:
        result, outcome = pull_metrics(request, config, transport, now)
        assert outcome["missing"] == 1
        assert len(result.evidence) == len(request.evidence)


def test_transport_rejects_insecure_and_redirect(monkeypatch):
    from team_connectors import NoRedirect, get_json
    with pytest.raises(ConnectorError):
        get_json({"url": "http://example.invalid"}, "/api/dcim/devices/1/")
    with pytest.raises(ConnectorError):
        get_json({"url": "https://user:pass@example.invalid"}, "/api/dcim/devices/1/")
    with pytest.raises(ConnectorError):
        NoRedirect().redirect_request(None, None, 302, None, {}, "https://other.invalid")


def test_connector_failed_retains_prior_assessment(tmp_path):
    token = secrets.token_urlsafe(32)
    data = example_input("ready_workload")
    data["synthetic"] = False
    config = {"projects": {"one": {"connectors": [{"name": "inventory", "type": "netbox",
               "url": "https://example.invalid", "mappings": [{"resource_id": data["snapshot"]["network_ports"][0]["id"],
               "kind": "interfaces", "id": 12}]}]}},
              "users": {"operator": {"token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                                      "projects": {"one": "admin"}}}}
    vault = Vault(tmp_path / "vault", secrets.token_bytes(32))
    def fail(*args):
        raise RuntimeError("sensitive upstream diagnostic")
    c = TestClient(create_app(config, vault, fail), base_url="http://127.0.0.1",
                   client=("127.0.0.1", 50000), headers={"Authorization": "Bearer "+token,
                   "X-FabricWise-Request": "team-console"})
    assert c.post(BASE+"/one/import", json=data).status_code == 200
    before = vault.load("one")["request"]
    r = c.post(BASE+"/one/connectors/inventory/sync")
    assert r.status_code == 502 and "sensitive" not in r.text
    assert vault.load("one")["request"] == before
    assert c.get(BASE+"/one").json()["connectors"]["inventory"]["state"] == "FAILED"


def test_zabbix_historical_samples():
    req, cfg, now = metric_input()
    cfg = {"name": "zabbix", "type": "zabbix", "mappings": [
        {"resource_id": cfg["mappings"][0]["resource_id"], "attribute": "gpu_temperature_c",
         "item_id": "123", "history": 0, "unit": "C"}]}
    def fake(c, path, *, rpc):
        assert path == "/api_jsonrpc.php" and rpc["method"] == "history.get"
        assert rpc["params"]["itemids"] == ["123"]
        return {"jsonrpc": "2.0", "id": 1, "result": [{"itemid": "123", "clock": str(int(now.timestamp())-10),
                "ns": "100", "value": "45"}]}
    revised, result = pull_metrics(req, cfg, fake, now)
    assert result == {"accepted": 1, "missing": 0}
    assert next(e for e in revised.evidence if e.source_id == "zabbix").measurement_method == "zabbix_history_sample"
    cfg["mappings"][0]["item_id"] = "456"
    with pytest.raises(ConnectorError):
        pull_metrics(req, cfg, lambda *a, **k: {"jsonrpc": "2.0", "id": 1, "result": [
            {"itemid": "123", "clock": "1", "ns": "0", "value": "45"}]}, now)


def test_redfish_no_raw_inventory():
    from team_connectors import reconcile_redfish
    req, _, _ = metric_input()
    cfg = {"mappings": [{"resource_id": req.snapshot.nodes[0].id, "system_id": "System-1"}]}
    def fake(c, path):
        assert path == "/redfish/v1/Systems/System-1"
        return {"Id": "System-1", "SerialNumber": "PRIVATE", "Status": {"Health": "OK", "State": "Enabled"},
                "PowerState": "On", "Links": {"private": "PRIVATE"}}
    result = reconcile_redfish(req, cfg, fake)
    assert result[0]["health"] == "OK" and result[0]["qualification_evidence"] is False
    assert "PRIVATE" not in str(result)


def test_pinning_requires_explicit_safe_ip(monkeypatch):
    from team_connectors import get_json
    for pins in ([], ["127.0.0.1"], ["169.254.169.254"], ["::ffff:127.0.0.1"], ["10.0.0.1","10.0.0.2"]):
        with pytest.raises(ConnectorError):
            get_json({"url": "https://example.invalid", "allowed_ips": pins}, "/api/v1/query")


def test_pin_socket_and_tls_hostname(monkeypatch):
    import http.client
    import socket

    from team_connectors import get_json
    observed = {}
    class Response:
        status = 200
        def getheader(self, key, default):
            return default
        def read(self, size):
            return b'{"ok":true}'
    class Connection:
        def __init__(self, hostname, port, timeout, context):
            observed["host"] = hostname
            assert context.check_hostname
        def request(self, method, path, body, headers):
            assert method == "GET"
            self._create_connection(("control.example.invalid", 443), 8)
        def getresponse(self):
            return Response()
        def close(self):
            pass
    def socket_connect(address, timeout, source_address):
        observed["socket"] = address
    monkeypatch.setattr(http.client, "HTTPSConnection", Connection)
    monkeypatch.setattr(socket, "create_connection", socket_connect)
    assert get_json({"url": "https://control.example.invalid", "allowed_ips": ["10.10.20.30"]}, "/api/test") == {"ok": True}
    assert observed == {"host": "control.example.invalid", "socket": ("10.10.20.30", 443)}


def test_approval_identity_lifecycle_and_denial(tmp_path):
    users = {}
    auth = {}
    for uid, role in (("author","engineer"),("reviewer","admin"),("expired","admin"),("disabled","admin")):
        token = secrets.token_urlsafe(32)
        users[uid] = {"token_sha256": hashlib.sha256(token.encode()).hexdigest(), "projects": {"one": role}}
        auth[uid] = {"Authorization": "Bearer "+token}
    users["expired"]["expires_at"] = (datetime.now(UTC)-timedelta(seconds=1)).isoformat()
    users["disabled"]["enabled"] = False
    app = create_app({"projects":{"one":{"connectors":[],"require_approval":True}},"users":users},
                     Vault(tmp_path/"vault",secrets.token_bytes(32)))
    c=TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000),
                 headers={"X-FabricWise-Request":"team-console"})
    for u in ("expired","disabled"):
        assert c.get(BASE,headers=auth[u]).status_code==401
    result=c.post(BASE+"/one/import",json=example_input("ready_workload"),headers=auth["author"])
    assert result.status_code==200 and result.json()["state"]=="PENDING_APPROVAL"
    revision=result.json()["revision"]
    assert c.get(BASE+"/one",headers=auth["reviewer"]).json()["state"]=="EMPTY"
    assert c.post(BASE+"/one/pending/"+revision+"/approve",headers=auth["author"]).status_code==403
    assert c.get(BASE+"/one/pending",headers=auth["reviewer"]).json()["revision"]==revision
    assert c.post(BASE+"/one/pending/"+revision+"/approve",headers=auth["reviewer"]).status_code==200
    assert c.get(BASE+"/one/pending",headers=auth["reviewer"]).json()=={"pending":False}
    assert any(e["action"]=="denied:approve" for e in c.get(BASE+"/one/audit",headers=auth["reviewer"]).json())


def test_normalized_packet_import(setup):
    import json
    from pathlib import Path
    c,a,_,_,_=setup
    root=Path(__file__).resolve().parents[2]/"examples/onboarding"
    request=json.loads((root/"request.json").read_text())
    packet=json.loads((root/"temperature_packet.json").read_text())
    assert c.post(BASE+"/one/import",json=request,headers=a["engineer"]).status_code==200
    result=c.post(BASE+"/one/evidence",json=packet,headers=a["engineer"])
    assert result.status_code==200, result.text
    assert result.json()["ingestion"]["accepted"]>0
    assert c.post(BASE+"/one/evidence",json=packet,headers=a["viewer"]).status_code==403
    packet["synthetic"]=not packet["synthetic"]
    assert c.post(BASE+"/one/evidence",json=packet,headers=a["engineer"]).status_code==422


def test_encrypted_backup_restore(tmp_path):
    from team_backup import backup, restore
    key=secrets.token_bytes(32)
    vault=Vault(tmp_path/"source",key)
    vault.save("one",{"audit":[],"request":None,"connectors":{}})
    assert backup(vault.root,tmp_path/"backup",key)==1
    assert restore(tmp_path/"backup",tmp_path/"restored",key)==1
    assert Vault(tmp_path/"restored",key).load("one")==vault.load("one")
    with pytest.raises(FileExistsError):
        restore(tmp_path/"backup",tmp_path/"restored",key)
    with pytest.raises(Exception):
        restore(tmp_path/"backup",tmp_path/"wrong-key",secrets.token_bytes(32))


def test_gateway_scope_and_packet():
    import json
    from pathlib import Path

    from team_connectors import pull_packet
    root=Path(__file__).resolve().parents[2]/"examples/onboarding"
    request=checked_request(json.loads((root/"request.json").read_text()))
    packet=json.loads((root/"temperature_packet.json").read_text())
    def transport(config,path):
        assert path=="/fabricwise/v1/evidence"
        return packet
    config={"mappings":[{"resource_id":m["resource_id"],"source_id":m["source_id"]} for m in packet["mappings"]]}
    new,result=pull_packet(request,config,transport,request.as_of)
    assert result["accepted"]>0 and len(new.evidence)>=len(request.evidence)
    with pytest.raises(ConnectorError):
        pull_packet(request,{"mappings":[]},transport,request.as_of)
