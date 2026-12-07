import logging
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import router as api_router
from app.core.config import settings
from app.core.database import wait_for_database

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
    await wait_for_database()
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
cors_origins = [
    origin.strip()
    for origin in settings.cors_origins.split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=r"^chrome-extension://[A-Za-z0-9_-]+$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["X-API-Key", "Content-Type", "Authorization"],
)
app.include_router(api_router, prefix="/api/v1")

assets_dir = settings.frontend_dist / "assets"
if assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/{full_path:path}", include_in_schema=False)
async def frontend_fallback(full_path: str, request: Request) -> FileResponse:
    path = request.url.path
    if path == "/api" or path.startswith("/api/") or path == "/health":
        raise HTTPException(status_code=404, detail="Not found")
    index_path = Path(settings.frontend_dist) / "index.html"
    if not index_path.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(index_path)
