"""Opt-in single-process, loopback team pilot. Never expose this service directly."""
import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from server import parse_json
from starlette.concurrency import run_in_threadpool
from team_connectors import (
    get_json,
    pull_metrics,
    pull_packet,
    reconcile_netbox,
    reconcile_redfish,
)

from fabricwise.adapters.file_import import MAX_INPUT_BYTES
from fabricwise.commands.actions import execute_request
from fabricwise.commands.inputs import checked_request
from fabricwise.telemetry.onboarding import Packet, onboard

ROLES = {
    "viewer": {"summary"},
    "auditor": {"summary", "audit"},
    "engineer": {"summary", "details", "import", "sync"},
    "admin": {"summary", "details", "import", "sync", "audit", "approve"},
}
IDENT = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}\Z")


def private_file(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected private regular file")
    if os.name == "posix" and (path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid()):
        raise ValueError("Private file must be owned by the service account and mode 0600")


class Vault:
    def __init__(self, root, key):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.is_symlink() or (os.name == "posix" and
                (self.root.stat().st_mode & 0o077 or self.root.stat().st_uid != os.getuid())):
            raise ValueError("Vault must be private and owned by the service account")
        self.cipher = AESGCM(key)
        self.lock = threading.RLock()
        self._project_locks = {}

    def project_lock(self, project):
        with self.lock:
            return self._project_locks.setdefault(project, threading.RLock())

    def load(self, project):
        path = self.root / (project + ".enc")
        if not path.exists():
            return {"audit": [], "request": None, "connectors": {}}
        private_file(path)
        raw = path.read_bytes()
        return json.loads(self.cipher.decrypt(raw[:12], raw[12:], project.encode()))

    def save(self, project, data):
        nonce = secrets.token_bytes(12)
        raw = nonce + self.cipher.encrypt(nonce, json.dumps(data, allow_nan=False).encode(), project.encode())
        tmp = self.root / (".tmp-" + secrets.token_hex(16))
        try:
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.root / (project + ".enc"))
            if os.name == "posix":
                fd = os.open(self.root, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
        finally:
            tmp.unlink(missing_ok=True)


def validate_config(config):
    if set(config) != {"projects", "users"}:
        raise ValueError("Invalid team configuration")
    projects = config["projects"]
    if not 1 <= len(projects) <= 100 or not 1 <= len(config["users"]) <= 200:
        raise ValueError("Invalid project or user count")
    for pid, project in projects.items():
        if not IDENT.fullmatch(pid) or set(project) - {"connectors", "require_approval"} or len(project["connectors"]) > 16:
            raise ValueError("Invalid project")
        names = set()
        for c in project["connectors"]:
            if (set(c) - {"name", "type", "url", "secret_env", "scheme", "ca_file", "mappings", "allowed_ips", "rpc_path", "interval_seconds"}
                or not IDENT.fullmatch(c["name"]) or c["name"] in names
                or c["type"] not in ("netbox", "prometheus", "redfish", "zabbix", "packet_https") or not 1 <= len(c["mappings"]) <= 32):
                raise ValueError("Invalid connector")
            if "interval_seconds" in c and (type(c["interval_seconds"]) is not int
                                           or not 60 <= c["interval_seconds"] <= 86400):
                raise ValueError("Schedule interval must be 60–86400 seconds")
            names.add(c["name"])
            for m in c["mappings"]:
                expected = {
                    "netbox": {"resource_id", "kind", "id"},
                    "redfish": {"resource_id", "system_id"},
                    "packet_https": {"resource_id", "source_id"},
                    "prometheus": {"resource_id", "attribute", "metric", "labels"},
                    "zabbix": {"resource_id", "attribute", "item_id", "history", "unit"},
                }[c["type"]]
                if set(m) != expected:
                    raise ValueError("Invalid mapping")
    seen = set()
    for uid, user in config["users"].items():
        if (not IDENT.fullmatch(uid) or set(user) - {"token_sha256", "projects", "expires_at", "enabled"}
                or not re.fullmatch(r"[0-9a-f]{64}", user["token_sha256"]) or user["token_sha256"] in seen
                or not user["projects"] or any(p not in projects or role not in ROLES for p, role in user["projects"].items())):
            raise ValueError("Invalid identity or project grant")
        if "expires_at" in user:
            expires = datetime.fromisoformat(user["expires_at"])
            if expires.tzinfo is None:
                raise ValueError("Token expiration must be timezone aware")
        if "enabled" in user and type(user["enabled"]) is not bool:
            raise ValueError("Invalid identity status")
        seen.add(user["token_sha256"])
    return config


def create_app(config, vault, transport=get_json):
    config = validate_config(config)
    rate_lock = threading.Lock()
    buckets = {}
    def limit(key, maximum=120):
        now = time.monotonic()
        with rate_lock:
            stale = [k for k, (start, _) in buckets.items() if now-start >= 60]
            for k in stale:
                buckets.pop(k, None)
            start, count = buckets.get(key, (now, 0))
            if count >= maximum:
                raise HTTPException(429, "Request rate exceeded")
            buckets[key] = (start, count+1)

    async def scheduler():
        schedules = [(pid, c["name"], c["interval_seconds"]) for pid, p in config["projects"].items()
                     for c in p["connectors"] if "interval_seconds" in c]
        due = {(pid, name): time.monotonic()+interval for pid, name, interval in schedules}
        while True:
            for pid, name, interval in schedules:
                if time.monotonic() >= due[(pid, name)]:
                    try:
                        await run_in_threadpool(perform_sync, pid, name, "scheduler")
                    except Exception:
                        logging.getLogger(__name__).warning("Scheduled connector did not complete")
                    due[(pid, name)] = time.monotonic()+interval
            await asyncio.sleep(1)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(scheduler())
        try:
            yield
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    app = FastAPI(title="FabricWise team integration pilot", docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=lifespan)

    @app.middleware("http")
    async def boundary(request, call_next):
        from ipaddress import ip_address
        from urllib.parse import urlsplit
        try:
            host = request.headers.get("host", "")
            parsed = urlsplit("http://" + host)
            valid = (request.client and ip_address(request.client.host).is_loopback
                     and parsed.hostname in ("127.0.0.1", "localhost") and not parsed.username
                     and not parsed.password and not parsed.path and not parsed.query and not parsed.fragment)
            _ = parsed.port
        except ValueError:
            valid = False
        origin = request.headers.get("origin")
        if (not valid or (origin and origin != "http://" + host)
                or request.headers.get("sec-fetch-site") in ("cross-site", "same-site")
                or (request.method == "POST" and request.headers.get("x-fabricwise-request") != "team-console")):
            result = JSONResponse({"detail": "Local same-origin access required"}, 403)
        else:
            try:
                result = await call_next(request)
            except Exception:
                result = JSONResponse({"detail": "Operation failed safely"}, 500)
        result.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                               "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
                               "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'",
                               "Cross-Origin-Resource-Policy": "same-origin"})
        return result

    def identity(request):
        limit("all", 1200)
        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer ") or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", auth[7:]):
            raise HTTPException(401, "Authentication required")
        digest = hashlib.sha256(auth[7:].encode()).hexdigest()
        matched = None
        for uid, user in config["users"].items():
            if (hmac.compare_digest(digest, user["token_sha256"]) and user.get("enabled", True)
                    and ("expires_at" not in user or datetime.fromisoformat(user["expires_at"]) > datetime.now(UTC))):
                matched = (uid, user["projects"])
        if matched is None:
            raise HTTPException(401, "Authentication required")
        limit("user:" + matched[0])
        return matched

    def permit(request, project, action):
        uid, grants = identity(request)
        if project not in grants:
            raise HTTPException(404, "Project not found")
        if action not in ROLES[grants[project]]:
            with vault.project_lock(project):
                data = vault.load(project)
                audit(data, uid, "denied:" + action)
                vault.save(project, data)
            raise HTTPException(403, "Permission denied")
        return uid

    def audit(data, uid, action):
        data["audit"] = (data["audit"] + [{"actor": uid, "action": action,
                         "at": datetime.now(UTC).isoformat()}])[-1000:]

    def summary(data):
        if not data["request"]:
            return {"state": "EMPTY", "connectors": {}}
        report = execute_request(checked_request(data["request"])).model_dump(mode="json")
        a = report["assessment"]
        return {"state": a["overall_readiness"], "counts": a["summary_counts"],
                "evaluated_at": a["evaluated_at"], "synthetic": report["synthetic"],
                "connectors": {name: {"state": c["state"], "at": c["at"], "accepted": c["accepted"],
                                      "missing": c["missing"]} for name, c in data["connectors"].items()}}

    @app.get("/api/team/v1/projects")
    def projects(request: Request):
        _, grants = identity(request)
        return [{"id": pid, "role": role, "permissions": sorted(ROLES[role])} for pid, role in grants.items()]

    @app.get("/api/team/v1/projects/{project}")
    def get_project(project: str, request: Request):
        uid = permit(request, project, "summary")
        with vault.project_lock(project):
            data = vault.load(project)
            result = summary(data)
            audit(data, uid, "summary")
            vault.save(project, data)
            return result

    @app.get("/api/team/v1/projects/{project}/details")
    def details(project: str, request: Request):
        uid = permit(request, project, "details")
        with vault.project_lock(project):
            data = vault.load(project)
            if not data["request"]:
                raise HTTPException(409, "Import a request first")
            report = execute_request(checked_request(data["request"])).model_dump(mode="json")
            audit(data, uid, "details")
            vault.save(project, data)
            return {"report": report, "inventory_reconciliation": {
                name: c.get("inventory", []) for name, c in data["connectors"].items()}}

    @app.get("/api/team/v1/projects/{project}/audit")
    def get_audit(project: str, request: Request):
        uid = permit(request, project, "audit")
        with vault.project_lock(project):
            data = vault.load(project)
            audit(data, uid, "audit")
            vault.save(project, data)
            return data["audit"]

    @app.post("/api/team/v1/projects/{project}/import")
    async def import_request(project: str, request: Request):
        uid = permit(request, project, "import")
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "JSON required")
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > MAX_INPUT_BYTES:
                raise HTTPException(413, "Input too large")
            raw.extend(chunk)

        def write():
            try:
                candidate = checked_request(parse_json(bytes(raw)))
                execute_request(candidate)
            except Exception:
                raise HTTPException(422, "Invalid or sensitive assessment input") from None
            with vault.project_lock(project):
                data = vault.load(project)
                if config["projects"][project].get("require_approval", False):
                    if data.get("pending"):
                        raise HTTPException(409, "A revision is already pending")
                    revision = secrets.token_hex(16)
                    data["pending"] = {"id": revision, "actor": uid, "request": candidate.model_dump(mode="json")}
                    audit(data, uid, "import_proposed")
                    vault.save(project, data)
                    return {"state": "PENDING_APPROVAL", "revision": revision}
                data["request"] = candidate.model_dump(mode="json")
                data["connectors"] = {}
                audit(data, uid, "import")
                vault.save(project, data)
                return summary(data)
        return await run_in_threadpool(write)

    @app.post("/api/team/v1/projects/{project}/evidence")
    async def evidence(project: str, request: Request):
        uid = permit(request, project, "import")
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "JSON required")
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk) > MAX_INPUT_BYTES:
                raise HTTPException(413, "Input too large")
            raw.extend(chunk)
        def write():
            with vault.project_lock(project):
                data = vault.load(project)
                if data.get("pending"):
                    raise HTTPException(409, "A revision is already pending")
                if not data["request"]:
                    raise HTTPException(409, "Import a request first")
                try:
                    packet = Packet.model_validate(parse_json(bytes(raw)))
                    candidate = checked_request(data["request"])
                    if not candidate.synthetic:
                        now = datetime.now(UTC)
                        if candidate.as_of > now:
                            raise ValueError("Future assessment time")
                        candidate = candidate.model_copy(update={"as_of": now})
                    enriched, outcome = onboard(candidate, packet)
                    proposed = enriched.model_dump(mode="json")
                    if len(json.dumps(proposed).encode()) > MAX_INPUT_BYTES:
                        raise ValueError("Request capacity exceeded")
                    execute_request(checked_request(proposed))
                except Exception:
                    raise HTTPException(422, "Invalid or incompatible evidence packet") from None
                if config["projects"][project].get("require_approval", False):
                    if data.get("pending"):
                        raise HTTPException(409, "A revision is already pending")
                    revision = secrets.token_hex(16)
                    data["pending"] = {"id": revision, "actor": uid, "request": proposed}
                    audit(data, uid, "evidence_proposed")
                    vault.save(project, data)
                    return {"state": "PENDING_APPROVAL", "revision": revision}
                data["request"] = proposed
                audit(data, uid, "evidence_import")
                vault.save(project, data)
                return {"summary": summary(data), "ingestion": outcome}
        return await run_in_threadpool(write)

    @app.get("/api/team/v1/projects/{project}/pending")
    def pending(project: str, request: Request):
        permit(request, project, "approve")
        with vault.project_lock(project):
            data = vault.load(project)
            draft = data.get("pending")
            if not draft:
                return {"pending": False}
            report = execute_request(checked_request(draft["request"])).model_dump(mode="json")
            return {"pending": True, "revision": draft["id"], "proposer": draft["actor"],
                    "report": report}

    @app.post("/api/team/v1/projects/{project}/pending/{revision}/{decision}")
    def approve(project: str, revision: str, decision: str, request: Request):
        uid = permit(request, project, "approve")
        if decision not in ("approve", "reject"):
            raise HTTPException(404, "Unknown decision")
        with vault.project_lock(project):
            data = vault.load(project)
            draft = data.get("pending")
            if not draft or draft["id"] != revision:
                raise HTTPException(404, "Revision not found")
            if uid == draft["actor"]:
                raise HTTPException(403, "Independent reviewer required")
            if decision == "approve":
                data["request"] = draft["request"]
                data["connectors"] = {}
            del data["pending"]
            audit(data, uid, "revision_" + decision)
            vault.save(project, data)
            return summary(data)

    @app.get("/api/team/v1/projects/{project}/connectors")
    def connectors(project: str, request: Request):
        permit(request, project, "sync")
        return [{"name": c["name"], "type": c["type"], "mappings": len(c["mappings"]),
                 "interval_seconds": c.get("interval_seconds")}
                for c in config["projects"][project]["connectors"]]

    @app.post("/api/team/v1/projects/{project}/connectors/{name}/sync")
    def sync(project: str, name: str, request: Request):
        uid = permit(request, project, "sync")
        return perform_sync(project, name, uid)

    def perform_sync(project, name, uid):
        connector = next((c for c in config["projects"][project]["connectors"] if c["name"] == name), None)
        if not connector:
            raise HTTPException(404, "Connector not found")
        with vault.project_lock(project):
            data = vault.load(project)
            if not data["request"]:
                raise HTTPException(409, "Import a request first")
            if data.get("pending"):
                raise HTTPException(409, "Resolve pending revision before synchronization")
            candidate = checked_request(data["request"])
            if candidate.synthetic:
                raise HTTPException(409, "Live data cannot be mixed with synthetic requests")
            at = datetime.now(UTC)
            if candidate.as_of > at:
                raise HTTPException(409, "Assessment time is in the future")
            try:
                if connector["type"] in ("netbox", "redfish"):
                    inventory = (reconcile_netbox if connector["type"] == "netbox" else reconcile_redfish)(
                        candidate, connector, transport)
                    outcome = {"inventory": inventory, "accepted": len(inventory), "missing": 0}
                else:
                    collector = pull_packet if connector["type"] == "packet_https" else pull_metrics
                    candidate, outcome = collector(candidate, connector, transport, at)
                proposed = candidate.model_dump(mode="json")
                if len(json.dumps(proposed).encode()) > MAX_INPUT_BYTES:
                    raise ValueError("Request capacity exceeded")
                execute_request(checked_request(proposed))
            except Exception:
                data["connectors"][name] = {"state": "FAILED", "at": at.isoformat(), "accepted": 0, "missing": 0}
                audit(data, uid, "sync_failed")
                vault.save(project, data)
                raise HTTPException(502, "Connector failed; prior assessment retained") from None
            data["request"] = proposed
            data["connectors"][name] = {**outcome, "state": "PARTIAL" if outcome["missing"] else "SYNCED", "at": at.isoformat()}
            audit(data, uid, "sync")
            vault.save(project, data)
            return summary(data)

    app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "team", html=True), name="team")
    return app


def create_from_env():
    path = Path(os.environ["FABRICWISE_TEAM_CONFIG"])
    private_file(path)
    config = json.loads(path.read_text())
    key = base64.urlsafe_b64decode(os.environ["FABRICWISE_DATA_KEY"])
    if len(key) != 32:
        raise ValueError("A 32-byte encryption key is required")
    return create_app(config, Vault(os.environ["FABRICWISE_VAULT"], key))
