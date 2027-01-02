"""Loopback-only console adapter. Existing engine owns assessment semantics."""
import json
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from generate_data import bundle, example, example_input
from starlette.concurrency import run_in_threadpool

from fabricwise.adapters.file_import import (
    MAX_INPUT_BYTES,
    _check_tree,
    _invalid_constant,
    _unique_mapping,
)
from fabricwise.adapters.privacy import SensitiveInputError, reject_credentials
from fabricwise.commands.inputs import checked_request

app = FastAPI(title="FabricWise local console", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Check actual socket peer, not attacker-controlled forwarding headers.
    host = request.headers.get("host", "")
    try:
        parsed = urlsplit("http://" + host)
        local_peer = request.client is not None and ip_address(request.client.host).is_loopback
        valid_host = parsed.hostname in {"localhost", "127.0.0.1"} and not parsed.username and not parsed.password and not parsed.path and not parsed.query and not parsed.fragment
        _ = parsed.port
    except ValueError:
        local_peer = valid_host = False
    if not local_peer or not valid_host:
        return JSONResponse({"detail": "Local console only"}, status_code=403)
    origin = request.headers.get("origin")
    if (origin and origin != f"http://{host}") or request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
        return JSONResponse({"detail": "Cross-origin requests are disabled"}, status_code=403)
    if request.method == "POST" and request.headers.get("x-fabricwise-request") != "local-console":
        return JSONResponse({"detail": "Local console request header required"}, status_code=403)
    result = await call_next(request)
    result.headers.update({
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Content-Security-Policy": (
            "default-src 'none'; script-src 'self' 'sha256-jQcq/+/iJxYPsYOkvef0DYE9LvlRveka1wu9ozr0vWI='; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
        ),
    })
    return result


@app.get("/api/v1/examples/{name}")
def run_example(name: str):
    try:
        return example(name)
    except ValueError:
        raise HTTPException(404, "Unknown example") from None


@app.get("/api/v1/requests/{name}")
def example_request(name: str):
    """Return only an allow-listed packaged demo; never read an arbitrary path."""
    try:
        return example_input(name)
    except ValueError:
        raise HTTPException(404, "Unknown example") from None


def parse_json(raw):
    """Parse privately in memory, never create a temporary upload file."""
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_mapping, parse_constant=_invalid_constant)
    if not isinstance(data, dict):
        raise TypeError("Expected a mapping")
    _check_tree(data)
    reject_credentials(data)
    return data


def parse_assessment(raw):
    data = parse_json(raw)
    if any(isinstance(data.get(key), str) for key in ("snapshot", "policy", "allocation", "evidence")):
        raise ValueError("Embedded inputs required")
    return bundle("imported", checked_request(data))


@app.post("/api/v1/assess")
async def assess_input(request: Request):
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "Embedded JSON requests only")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_INPUT_BYTES:
            raise HTTPException(413, "Input exceeds 2 MiB")
        raw.extend(chunk)
    try:
        return await run_in_threadpool(parse_assessment, bytes(raw))
    except SensitiveInputError:
        raise HTTPException(422, "Possible credential material. Remove secrets before importing.") from None
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise HTTPException(422, "Invalid assessment request; verify schema, references and timestamps") from None


@app.post("/api/v1/onboard")
async def onboard_input(request: Request):
    from fabricwise.telemetry.onboarding import Packet, apply_preset, onboard

    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "Embedded JSON only")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_INPUT_BYTES:
            raise HTTPException(413, "Input exceeds 2 MiB")
        raw.extend(chunk)

    def evaluate():
        data = parse_json(bytes(raw))
        if set(data) - {"request", "packet", "preset", "thresholds", "classification"}:
            raise ValueError("Unsupported workflow fields")
        candidate = checked_request(data["request"])
        if data.get("preset"):
            candidate = apply_preset(candidate, data["preset"], data.get("thresholds", {}),
                                     data.get("classification", "MANDATORY"))
        enriched, summary = onboard(candidate, Packet.model_validate(data["packet"]))
        result = bundle("imported", enriched)
        return {"summary": summary, "request": enriched.model_dump(mode="json"), "bundle": result}

    try:
        return await run_in_threadpool(evaluate)
    except SensitiveInputError:
        raise HTTPException(422, "Possible credential material. Remove secrets before importing.") from None
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError):
        raise HTTPException(422, "Invalid mapping, context, timestamp, preset or value") from None


dist = Path(__file__).resolve().parents[1] / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="console")
