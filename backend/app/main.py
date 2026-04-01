import logging

import structlog
import structlog.stdlib
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .middleware.correlation import CorrelationIDMiddleware
from .models import ErrorResponse, HealthResponse
from .routes.api import router as api_router
from .routes.nl import router as nl_router
from .state import system_state

# ── Structured logging setup ──────────────────────────────────────────────────

def _configure_logging():
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]
    if settings.LOG_FORMAT == "console":
        processors.append(structlog.dev.ConsoleRenderer())
    else:
        processors.append(structlog.processors.JSONRenderer())

    min_level = logging.getLevelNamesMapping().get(
        settings.LOG_LEVEL, logging.INFO
    )

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(min_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


_configure_logging()

# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="NL Security Control",
    version=settings.APP_VERSION,
    description="Natural language interface for a simulated security system",
)

app.add_middleware(CorrelationIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3005", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api", tags=["security"])
app.include_router(nl_router, prefix="/nl", tags=["natural-language"])


@app.get("/healthz", response_model=HealthResponse, tags=["ops"])
async def healthz():
    return HealthResponse(
        status="ok",
        version=settings.APP_VERSION,
        uptime_seconds=system_state.uptime_seconds(),
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    cid = getattr(request.state, "correlation_id", "unknown")
    log = structlog.get_logger()
    log.error("unhandled_exception", error=str(exc), correlation_id=cid)
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal server error",
            detail=str(exc),
            correlation_id=cid,
        ).model_dump(),
    )
