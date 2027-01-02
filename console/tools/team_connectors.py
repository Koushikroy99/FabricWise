"""Read-only connectors; endpoint and mapping definitions are operator-owned."""
import hashlib
import http.client
import ipaddress
import json
import math
import os
import re
import socket
import ssl
from datetime import UTC, datetime
from urllib.parse import urlencode, urlsplit
from urllib.request import (
    HTTPRedirectHandler,
)

from fabricwise.adapters.privacy import reject_credentials
from fabricwise.evidence.consistency import semantic_spec
from fabricwise.evidence.provenance import unique_records
from fabricwise.models.enums import EvidenceType
from fabricwise.models.evidence import Evidence
from fabricwise.telemetry.onboarding import Packet, onboard

MAX_BYTES = 2 * 1024 * 1024
# Native DCGM methods deliberately do not masquerade as nvidia-smi qualification.
METRICS = {
    "gpu_temperature_c": ("DCGM_FI_DEV_GPU_TEMP", "C", 1),
    "gpu_uncorrectable_ecc_total": ("DCGM_FI_DEV_ECC_DBE_VOL_TOTAL", "count", 1),
    "gpu_memory_available": ("DCGM_FI_DEV_FB_FREE", "MiB", 1),
    "gpu_memory_utilization": ("DCGM_FI_DEV_FB_USED", "MiB", 1),
    "host_max_queue_occupancy_bytes": (None, "bytes", 1),
    "negotiated_link_speed": (None, "bits/sec", 1),
    "measured_throughput": (None, "bits/sec", 1),
}


class ConnectorError(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ConnectorError("Connector redirect denied")


def get_json(config, path, params=None, *, rpc=None):
    """Pin the upstream socket to an operator-approved IP; retain hostname TLS verification."""
    try:
        base = urlsplit(config["url"])
        if (base.scheme != "https" or not base.hostname or base.username or base.password
                or base.query or base.fragment or base.path not in ("", "/")):
            raise ConnectorError("HTTPS origin required")
        if not path.startswith("/") or path.startswith("//") or "?" in path or "#" in path:
            raise ConnectorError("Invalid path")
        pins = config.get("allowed_ips", [])
        if not isinstance(pins, list) or len(pins) != 1:
            raise ConnectorError("Explicit upstream IP pin required")
        addresses = [ipaddress.ip_address(p) for p in pins]
        if any(a.is_loopback or a.is_link_local or a.is_multicast or a.is_unspecified
               or a.is_reserved or getattr(a, "ipv4_mapped", None) for a in addresses):
            raise ConnectorError("Invalid upstream pin")
        headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
        if config.get("secret_env"):
            secret = os.environ[config["secret_env"]]
            if not secret or any(c.isspace() for c in secret):
                raise ConnectorError("Invalid credential")
            scheme = config.get("scheme", "Bearer")
            if scheme == "RedfishSession" and config["type"] == "redfish":
                headers["X-Auth-Token"] = secret
            elif scheme in ("Bearer", "Token"):
                headers["Authorization"] = scheme + " " + secret
            else:
                raise ConnectorError("Invalid authentication scheme")
        body = None
        method = "GET"
        if rpc is not None:
            if (config["type"] != "zabbix" or path not in ("/api_jsonrpc.php", "/zabbix/api_jsonrpc.php")
                    or rpc.get("method") != "history.get"):
                raise ConnectorError("Only Zabbix history.get RPC is allowed")
            body = json.dumps(rpc).encode()
            method = "POST"
            headers["Content-Type"] = "application/json-rpc"
        if params:
            path += "?" + urlencode(params)
        context = ssl.create_default_context(cafile=config.get("ca_file"))
        conn = http.client.HTTPSConnection(base.hostname, base.port or 443, timeout=8, context=context)
        # Use the authorized address without DNS lookup; TLS still verifies hostname.
        def pinned_connection(address, timeout, source_address=None):
            return socket.create_connection((str(addresses[0]), address[1]), timeout, source_address)
        conn._create_connection = pinned_connection
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            if response.status != 200 or response.getheader("Content-Encoding", "identity") != "identity":
                raise ConnectorError("Upstream refused or redirected")
            raw = response.read(MAX_BYTES + 1)
        finally:
            conn.close()
        if len(raw) > MAX_BYTES:
            raise ConnectorError("Connector response too large")
        return json.loads(raw)
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
        raise ConnectorError("Connector request failed") from None


def reconcile_netbox(request, config, transport=get_json):
    nodes = {x.id for x in request.snapshot.nodes + request.snapshot.switches}
    ports = {x.id: x for x in request.snapshot.network_ports}
    results = []
    for mapping in config["mappings"]:
        resource = mapping["resource_id"]
        kind = mapping["kind"]
        ident = mapping["id"]
        if type(ident) is not int or ident < 1 or kind not in ("devices", "interfaces"):
            raise ConnectorError("Invalid NetBox mapping")
        if resource not in (nodes if kind == "devices" else ports):
            raise ConnectorError("Unknown NetBox resource mapping")
        item = transport(config, f"/api/dcim/{kind}/{ident}/")
        if type(item) is not dict or item.get("id") != ident:
            raise ConnectorError("NetBox identity mismatch")
        entry = {"resource_id": resource, "kind": kind, "configured_only": True}
        if kind == "interfaces":
            mtu = item.get("mtu")
            if type(mtu) is int and mtu > 0:
                entry["mtu_bytes"] = mtu
                current = ports[resource].mtu_bytes
                entry["mtu_match"] = None if current is None else current == mtu
            speed = item.get("speed")  # NetBox interface speed is Kbps, configured not negotiated.
            if type(speed) is int and speed > 0:
                entry["configured_speed_bps"] = speed * 1000
            if type(item.get("enabled")) is bool:
                entry["enabled"] = item["enabled"]
        results.append(entry)
    return results


def pull_metrics(request, config, transport=get_json, now=None):
    """Read original range-vector sample timestamps, not instant evaluation timestamps."""
    now = now or datetime.now(UTC)
    sections = {r.id: section for section in type(request.snapshot).model_fields
                if section != "failure_domain_coverage"
                and isinstance((items := getattr(request.snapshot, section)), list)
                for r in items}
    records = []
    missing = 0
    for mapping in config["mappings"]:
        attr, resource = mapping["attribute"], mapping["resource_id"]
        if attr not in METRICS or sections.get(resource) not in semantic_spec(attr).resource_sections:
            raise ConnectorError("Unsupported metric or resource mapping")
        fixed, unit, factor = METRICS[attr]
        if config.get("type") == "zabbix":
            item_id = mapping["item_id"]
            if (not re.fullmatch(r"[1-9][0-9]{0,19}", item_id) or type(mapping["history"]) is not int
                    or mapping["history"] not in (0, 3) or mapping["unit"] != unit):
                raise ConnectorError("Invalid Zabbix numeric history mapping")
            rpc = {"jsonrpc": "2.0", "method": "history.get", "id": 1,
                   "params": {"output": ["itemid", "clock", "ns", "value"], "history": mapping["history"],
                              "itemids": [item_id], "time_from": int(now.timestamp())-300,
                              "time_till": int(now.timestamp()), "sortfield": "clock",
                              "sortorder": "DESC", "limit": 10}}
            payload = transport(config, config.get("rpc_path", "/api_jsonrpc.php"), rpc=rpc)
            if payload.get("jsonrpc") != "2.0" or payload.get("id") != 1 or "error" in payload:
                raise ConnectorError("Unexpected Zabbix response")
            samples = payload["result"]
            if not isinstance(samples, list) or any(str(x["itemid"]) != item_id for x in samples):
                raise ConnectorError("Zabbix identity mismatch")
            if not samples:
                missing += 1
                continue
            for sample in samples:
                if not 0 <= int(sample["ns"]) < 1_000_000_000:
                    raise ConnectorError("Invalid Zabbix timestamp")
            latest = max(samples, key=lambda x: (int(x["clock"]), int(x["ns"])))
            ts = int(latest["clock"]) + int(latest["ns"])/1e9
            raw = latest["value"]
            method = "zabbix_history_sample"
        else:
            metric = mapping["metric"]
            labels = mapping["labels"]
            if (not re.fullmatch(r"[A-Za-z_:][A-Za-z0-9_:]{0,127}", metric)
                    or (fixed is not None and fixed != metric)
                    or not labels or any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k)
                                         or not isinstance(v, str) or not v or len(v) > 256
                                         for k, v in labels.items())):
                raise ConnectorError("Invalid metric selector")
            selector = metric + "{" + ",".join(k + "=" + json.dumps(v, ensure_ascii=False)
                                               for k, v in sorted(labels.items())) + "}[5m]"
            payload = transport(config, "/api/v1/query", {"query": selector, "time": now.timestamp()})
            if payload.get("status") != "success" or payload.get("data", {}).get("resultType") != "matrix":
                raise ConnectorError("Unexpected Prometheus response")
            series = payload["data"]["result"]
            if not series:
                missing += 1
                continue
            if len(series) != 1 or any(series[0]["metric"].get(k) != v for k, v in labels.items()):
                raise ConnectorError("Ambiguous metric mapping")
            samples = series[0]["values"]
            if not samples:
                missing += 1
                continue
            ts, raw = max(samples, key=lambda s: s[0])
            method = "prometheus_range_sample"
        value = float(raw) * factor
        observed = datetime.fromtimestamp(ts, UTC)
        if not math.isfinite(value) or not 0 <= value < 1e18 or not 0 <= (now-observed).total_seconds() <= 300:
            missing += 1
            continue
        identity = hashlib.sha256(json.dumps([config["name"], resource, attr, ts]).encode()).hexdigest()
        existing = next((e for e in request.evidence if e.id == "connector-" + identity), None)
        if existing is not None:
            if (existing.value != value or existing.unit != unit or existing.source_id != config["name"]
                    or existing.resource_id != resource or existing.attribute != attr
                    or existing.observed_at != observed):
                raise ConnectorError("Conflicting sample identity")
            continue
        records.append(Evidence(id="connector-" + identity, resource_id=resource, attribute=attr,
                                value=value, unit=unit, evidence_type=EvidenceType.OBSERVED,
                                source_id=config["name"], source_record_id=identity, observed_at=observed,
                                collected_at=now, measurement_method=method,
                                measurement_scope="mapped_resource"))
    return request.model_copy(update={"evidence": unique_records(request.evidence + records), "as_of": now}), {
        "accepted": len(records), "missing": missing}


def reconcile_redfish(request, config, transport=get_json):
    """Selected BMC computer-system status. Never interpreted as GPU/network readiness."""
    nodes = {x.id for x in request.snapshot.nodes}
    results = []
    for mapping in config["mappings"]:
        resource, system = mapping["resource_id"], mapping["system_id"]
        if resource not in nodes or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", system):
            raise ConnectorError("Invalid Redfish resource mapping")
        item = transport(config, "/redfish/v1/Systems/" + system)
        if item.get("Id") != system:
            raise ConnectorError("Redfish identity mismatch")
        entry = {"resource_id": resource, "kind": "computer_system", "configured_only": False,
                 "qualification_evidence": False}
        for key, permitted in (("Health", {"OK", "Warning", "Critical"}),
                               ("State", {"Enabled", "Disabled", "StandbyOffline", "StandbySpare",
                                          "UnavailableOffline", "Deferring", "Quiesced", "Updating", "Starting", "Absent"})):
            value = item.get("Status", {}).get(key)
            if value in permitted:
                entry[key.lower()] = value
        power = item.get("PowerState")
        if power in {"On", "Off", "PoweringOn", "PoweringOff"}:
            entry["power_state"] = power
        results.append(entry)
    return results


def pull_packet(request, config, transport=get_json, now=None):
    """Provider-neutral approved gateway. Exact mapping grants, no arbitrary schema/URL."""
    now = now or datetime.now(UTC)
    raw = transport(config, "/fabricwise/v1/evidence")
    reject_credentials(raw)
    packet = Packet.model_validate(raw)
    allowed = {(m["resource_id"], m["source_id"]) for m in config["mappings"]}
    if any((m.resource_id, m.source_id) not in allowed for m in packet.mappings):
        raise ConnectorError("Evidence packet exceeds approved mapping scope")
    enriched, outcome = onboard(request.model_copy(update={"as_of": now}), packet)
    return enriched, {"accepted": outcome["accepted"], "missing": len(outcome["unavailable"])}
