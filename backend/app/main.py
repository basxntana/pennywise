import json
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.errors import AppError, app_error_handler, validation_handler
from app.routers import (
    analytics,
    auth,
    exports,
    imports,
    insights,
    ledger,
    ml,
    planning,
    workspaces,
)

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("pennywise")

app = FastAPI(title="Pennywise API", version="1.0.0", docs_url="/api/docs",
              openapi_url="/api/openapi.json")
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Accept-Language", "Idempotency-Key",
                   "X-Requested-With"],
    expose_headers=["Content-Disposition", "X-Request-ID"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    """Correlation ID, security headers, and one structured log line per request.

    Logs method/path/status/latency only: no bodies, query strings, or headers, so
    tokens, passwords and transaction details never reach the logs.
    """
    request.state.request_id = (request.headers.get("x-request-id") or uuid.uuid4().hex)[:64]
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    log.info(json.dumps({
        "request_id": request.state.request_id,
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "ms": round((time.perf_counter() - start) * 1000, 1),
    }))
    return response


for r in (auth, workspaces, ledger, planning, analytics, imports, exports, ml, insights):
    app.include_router(r.router, prefix="/api/v1")


@app.get("/api/health")
def health():
    return {"status": "ok"}
