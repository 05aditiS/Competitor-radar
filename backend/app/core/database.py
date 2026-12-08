import asyncio
from collections.abc import AsyncIterator

import structlog
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

logger = structlog.get_logger(__name__)


def normalize_database_url(url: str) -> str:
    if not url or not url.strip():
        raise ValueError("DATABASE_URL is empty")
    parsed = make_url(url)
    if parsed.drivername in {"postgres", "postgresql"}:
        parsed = parsed.set(drivername="postgresql+asyncpg")

    query = dict(parsed.query)
    removed = "sslmode" in query or "channel_binding" in query
    query.pop("sslmode", None)
    query.pop("channel_binding", None)
    if not removed and parsed.render_as_string(hide_password=False) == url:
        return url
    return parsed.set(query=query).render_as_string(hide_password=False)


def database_connect_args(url: str) -> dict[str, str]:
    sslmode = make_url(url).query.get("sslmode")
    if sslmode in {"require", "verify-ca", "verify-full"}:
        return {"ssl": sslmode}
    return {}


class Base(DeclarativeBase):
    pass


engine = create_async_engine(
    normalize_database_url(settings.database_url),
    connect_args=database_connect_args(settings.database_url),
    pool_pre_ping=True,
    pool_recycle=300,
)
SessionFactory = async_sessionmaker(engine, expire_on_commit=False)


async def wait_for_database(database_engine: AsyncEngine | None = None) -> None:
    target = database_engine or engine
    attempts = 6
    for attempt in range(1, attempts + 1):
        try:
            async with target.connect() as connection:
                await connection.execute(text("SELECT 1"))
            return
        except SQLAlchemyError:
            if attempt == attempts:
                logger.exception("database_startup_failed", attempts=attempts)
                raise
            delay = min(2 ** (attempt - 1), 15)
            logger.warning(
                "database_startup_retry",
                attempt=attempt,
                attempts=attempts,
                retry_in_seconds=delay,
            )
            await asyncio.sleep(delay)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionFactory() as session:
        yield session
