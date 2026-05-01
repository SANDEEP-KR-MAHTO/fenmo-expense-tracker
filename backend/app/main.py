"""FastAPI application factory."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api import expenses
from app.core.config import settings
from app.core.database import init_db
from app.core.logging import configure_logging, get_logger
from app.exceptions import (
    AppException,
    app_exception_handler,
    validation_exception_handler,
)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    init_db()
    logger.info("application_started", extra={"env": settings.environment})
    try:
        yield
    finally:
        logger.info("application_stopped")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Fenmo Expense Tracker API",
        version="1.0.0",
        description=(
            "Production-grade expense tracking API. Supports idempotent creates "
            "via the `Idempotency-Key` header so retries from flaky clients "
            "do not create duplicates."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)

    app.include_router(expenses.router, prefix="/api/v1")

    @app.get("/health", tags=["health"], summary="Liveness probe")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "name": "Fenmo Expense Tracker API",
            "version": "1.0.0",
            "docs": "/docs",
            "openapi": "/openapi.json",
        }

    return app


app = create_app()
