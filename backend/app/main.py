import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.logging import configure_logging
from app.db.seed import seed_demo_data
from app.db.session import get_session_factory
from app.routers import (
    admin_router,
    audit_router,
    auth_router,
    cds_router,
    clinics_router,
    consultations_router,
    documents_router,
    health_router,
    patients_router,
    routing_router,
    shares_router,
    specialists_router,
    triage_router,
    vitals_router,
)

configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger("app.http")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    logger.info(
        "Application starting",
        extra={"app": settings.APP_NAME, "environment": settings.APP_ENV},
    )
    if settings.SEED_DEMO_DATA and settings.APP_ENV.lower() == "development":
        try:
            with get_session_factory()() as db:
                seed_demo_data(db)
        except SQLAlchemyError as exc:
            logger.warning(
                "Skipped startup demo seed",
                extra={"reason": type(exc).__name__},
            )
    yield
    logger.info("Application shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Emit structured JSON request logs without headers, bodies, or patient data."""
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        "HTTP request handled",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    return response


app.include_router(health_router)
app.include_router(health_router, prefix=settings.API_V1_PREFIX)
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(clinics_router, prefix=settings.API_V1_PREFIX)
app.include_router(patients_router, prefix=settings.API_V1_PREFIX)
app.include_router(triage_router, prefix=settings.API_V1_PREFIX)
app.include_router(documents_router, prefix=settings.API_V1_PREFIX)
app.include_router(consultations_router, prefix=settings.API_V1_PREFIX)
app.include_router(shares_router, prefix=settings.API_V1_PREFIX)
app.include_router(audit_router, prefix=settings.API_V1_PREFIX)
app.include_router(admin_router, prefix=settings.API_V1_PREFIX)
app.include_router(vitals_router, prefix=settings.API_V1_PREFIX)
app.include_router(cds_router, prefix=settings.API_V1_PREFIX)
app.include_router(specialists_router, prefix=settings.API_V1_PREFIX)
app.include_router(routing_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["root"])
def read_root() -> dict[str, str]:
    """Basic root endpoint."""
    return {"message": f"{settings.APP_NAME} API is running"}
