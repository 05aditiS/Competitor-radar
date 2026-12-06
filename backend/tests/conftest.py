import os
import hashlib
import re
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from dotenv import dotenv_values
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_session
from app.main import app
from app.models import Change, Competitor, PageSnapshot
from app.services import embeddings
from app.services.classifier import clear_centroid_cache


@pytest_asyncio.fixture
async def db_session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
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
    try:
        yield test_sessions
    finally:
        async with test_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await test_engine.dispose()


@pytest_asyncio.fixture
async def client(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncClient]:
    async def override_session():
        async with db_session_factory() as session:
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


@pytest.fixture(autouse=True)
def deterministic_embedder(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest):
    if request.node.get_closest_marker("model"):
        yield
        return

    category_terms = {
        0: {"price", "pricing", "cost", "fee", "subscription", "billing", "plan"},
        1: {"product", "feature", "analytics", "integration", "platform", "software"},
        2: {"hiring", "hire", "job", "career", "engineer", "recruit", "position"},
        3: {"message", "messaging", "brand", "marketing", "tagline", "campaign"},
        4: {"leadership", "executive", "chief", "director", "president", "founder"},
    }

    def fake_embedder(texts: list[str] | tuple[str, ...]):
        vectors = []
        for text_value in texts:
            vector = [0.0] * embeddings.VECTOR_SIZE
            for token in re.findall(r"[a-z0-9]+", text_value.casefold()):
                digest = hashlib.blake2b(token.encode("utf-8"), digest_size=4).digest()
                index = 5 + int.from_bytes(digest[:2], "big") % (embeddings.VECTOR_SIZE - 5)
                vector[index] += 1.0 if digest[2] % 2 else -1.0
                for category, terms in category_terms.items():
                    if token in terms:
                        vector[category] += 5.0
            vectors.append(vector)
        return vectors

    monkeypatch.setattr(embeddings, "_embedder", fake_embedder)
    clear_centroid_cache()
    yield
    clear_centroid_cache()
