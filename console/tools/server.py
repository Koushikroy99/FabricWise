"""Loopback-only console adapter. Existing engine owns assessment semantics."""
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from generate_data import bundle, example
from starlette.concurrency import run_in_threadpool

from fabricwise.adapters.file_import import MAX_INPUT_BYTES, read_document
from fabricwise.commands.inputs import checked_request

app = FastAPI(title="FabricWise local console", docs_url=None, redoc_url=None)


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Never expose the app as a multi-tenant service.
    host = request.headers.get("host", "")
    if host.split(":")[0] not in {"localhost", "127.0.0.1"}:
        return JSONResponse({"detail": "Local console only"}, status_code=403)
    origin = request.headers.get("origin")
    if origin and origin != f"http://{host}":
        return JSONResponse({"detail": "Cross-origin requests are disabled"}, status_code=403)
    result = await call_next(request)
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'sha256-jQcq/+/iJxYPsYOkvef0DYE9LvlRveka1wu9ozr0vWI='; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; object-src 'none'"
    )
    return result


@app.get("/api/v1/examples/{name}")
def run_example(name: str):
    try:
        return example(name)
    except ValueError:
        raise HTTPException(404, "Unknown example") from None


def parse_assessment(raw):
    with TemporaryDirectory(prefix="fabricwise-") as directory:
        path = Path(directory) / "request.json"
        path.write_bytes(raw)
        data = read_document(path)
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
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise HTTPException(422, "Invalid assessment request; verify schema, references and timestamps") from None


dist = Path(__file__).resolve().parents[1] / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="console")
