from collections.abc import AsyncIterator

from httpx import ASGITransport, AsyncClient
import pytest

from app.core.database import get_session
from app.main import app


class EmptySession:
    async def scalar(self, _statement: object) -> int:
        return 0

    async def get(self, _model: type, _key: int) -> None:
        return None


@pytest.mark.asyncio
async def test_stats_endpoint_returns_empty_dashboard_counts() -> None:
    async def override_session() -> AsyncIterator[EmptySession]:
        yield EmptySession()

    app.dependency_overrides[get_session] = override_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.get("/api/v1/stats")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "competitors": 0,
        "meaningful_7d": 0,
        "high_impact_7d": 0,
        "unread": 0,
        "last_pipeline_run_at": None,
    }
