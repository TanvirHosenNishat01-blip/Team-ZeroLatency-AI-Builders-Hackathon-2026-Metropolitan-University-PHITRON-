"""FraudPulse API. Recommendations are simulated decisions, not a payment switch."""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import text

from app.api.router import router
from app.core.config import settings
from app.core.context import request_id_var
from app.core.errors import APIError
from app.core.limiter import hit
from app.core.runtime import runtime, set_model
from app.database.session import SessionLocal
from app.services.explanations import redis_available
from app.services.seed import seed_demo
from app.workers.explain_worker import start_poller
from fraudpulse.model import load_scoring_model

logger = logging.getLogger("fraudpulse")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO)
    try:
        set_model(load_scoring_model())
        logger.info("loaded model %s", runtime.model.version)
    except Exception:
        logger.exception("champion model failed to load")
        set_model(None)
    if settings.auto_seed:
        db = SessionLocal()
        try:
            seed_demo(db)
        except Exception:
            logger.exception("demo seed failed")
            db.rollback()
        finally:
            db.close()
    if settings.explain_poller:
        start_poller(runtime.poller_stop)
    yield
    runtime.poller_stop.set()


app = FastAPI(
    title="FraudPulse AI",
    version="0.1.0",
    summary="Explainable, latency-aware fraud scoring for a research demo.",
    description=(
        "Scores are model outputs. APPROVE, REVIEW, and DECLINE are simulated recommendations, "
        "not payment authorizations. The service does not accept a PAN, CVV, or real customer credentials. "
        "TreeSHAP is computed only for queued investigations."
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    token = request_id_var.set(request_id)
    if request.url.path.startswith("/api/"):
        try:
            hit(f"api:{request.client.host if request.client else 'local'}", settings.rate_limit_per_minute)
        except APIError as exc:
            request_id_var.reset(token)
            return JSONResponse(
                status_code=exc.status_code,
                content={"error": {"code": exc.code, "message": exc.message, "request_id": request_id}},
            )
    try:
        response = await call_next(request)
    finally:
        request_id_var.reset(token)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(APIError)
async def api_error(_request: Request, exc: APIError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details, "request_id": request_id_var.get()}},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(_request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": "http_error", "message": str(exc.detail), "request_id": request_id_var.get()}},
    )


@app.exception_handler(Exception)
async def unhandled(_request: Request, exc: Exception):
    logger.exception("unhandled error")
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error", "message": "Unexpected server error.", "request_id": request_id_var.get()}},
    )


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "invalid_request",
                "message": "Request failed validation.",
                "details": {"errors": exc.errors()},
                "request_id": request_id_var.get(),
            }
        },
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    model = runtime.model
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise APIError(503, "database_unavailable", "Database is not reachable.") from exc
    finally:
        db.close()
    if model is None:
        raise APIError(503, "model_unavailable", "Champion model is not loaded.")
    return {
        "status": "ready",
        "model_version": model.version,
        "redis": "ok" if redis_available() else "degraded",
        "redis_note": "If Redis is down, high-risk explanations stay queued in Postgres and are not dropped.",
    }


app.include_router(router, prefix="/api/v1")
