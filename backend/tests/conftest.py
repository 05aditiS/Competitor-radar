import os
from collections.abc import AsyncIterator

import pytest_asyncio
from dotenv import dotenv_values
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import text

from app.core.database import Base, get_session
from app.main import app
from app.models import Competitor, PageSnapshot


@pytest_asyncio.fixture
async def client() -> AsyncIterator[AsyncClient]:
    database_url = os.environ.get("TEST_DATABASE_URL") or dotenv_values().get("TEST_DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set TEST_DATABASE_URL to the dedicated radar_test database")
    if make_url(database_url).database != "radar_test":
        raise RuntimeError("TEST_DATABASE_URL must point to the dedicated radar_test database")

    test_engine = create_async_engine(database_url)
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await connection.run_sync(Base.metadata.create_all)
    test_sessions = async_sessionmaker(test_engine, expire_on_commit=False)

    async def override_session():
        async with test_sessions() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        async with test_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await test_engine.dispose()
