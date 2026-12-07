import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.main import app


@pytest.mark.asyncio
async def test_health_returns_ok() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_frontend_fallback_serves_index_and_unknown_api_stays_json(
    tmp_path,
    monkeypatch,
) -> None:
    (tmp_path / "index.html").write_text("<main>Dashboard shell</main>", encoding="utf-8")
    monkeypatch.setattr(settings, "frontend_dist", tmp_path)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        page = await client.get("/competitors/example-id")
        unknown_api = await client.get("/api/v1/not-a-route")

    assert page.status_code == 200
    assert "Dashboard shell" in page.text
    assert unknown_api.status_code == 404
    assert unknown_api.json() == {"detail": "Not found"}
