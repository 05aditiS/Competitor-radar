import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.api.v1.router import router as api_router
from app.core.config import settings

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ],
    logger_factory=structlog.PrintLoggerFactory(),
    wrapper_class=structlog.make_filtering_bound_logger(
        getattr(logging, settings.log_level.upper(), logging.INFO)
    ),
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.scheduler_enabled:
        from app.scheduler import start_scheduler, stop_scheduler

        start_scheduler()
    try:
        yield
    finally:
        if settings.scheduler_enabled:
            stop_scheduler()
        from app.services.llm import close_llm_client

        await close_llm_client()


app = FastAPI(title="Competitor Radar", lifespan=lifespan)
app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
