import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from starlette.requests import Request

from app.core.config import settings
from app.core.security import require_api_key
from app.main import app


def request_with(method: str, api_key: str = "") -> Request:
    headers = [(b"x-api-key", api_key.encode())] if api_key else []
    return Request({"type": "http", "method": method, "headers": headers})


@pytest.mark.asyncio
async def test_all_mode_keeps_existing_api_key_requirement(monkeypatch) -> None:
    monkeypatch.setattr(settings, "auth_mode", "all")
    monkeypatch.setattr(settings, "api_key", "test-secret")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        missing_key = await client.get("/api/v1/auth/config")
        configured = await client.get(
            "/api/v1/auth/config",
            headers={"X-API-Key": "test-secret"},
        )

    assert missing_key.status_code == 401
    assert configured.status_code == 200
    assert configured.json() == {"auth_mode": "all", "key_required_for_writes": True}


@pytest.mark.asyncio
async def test_writes_mode_allows_reads_and_protects_mutations(monkeypatch) -> None:
    monkeypatch.setattr(settings, "auth_mode", "writes")
    monkeypatch.setattr(settings, "api_key", "test-secret")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        public_config = await client.get("/api/v1/auth/config")
        blocked_write = await client.post("/api/v1/pipeline/run")

    assert public_config.status_code == 200
    assert public_config.json() == {"auth_mode": "writes", "key_required_for_writes": True}
    assert blocked_write.status_code == 401
    await require_api_key(request_with("POST", "test-secret"))


@pytest.mark.asyncio
async def test_writes_mode_fails_closed_when_no_write_key_is_configured(monkeypatch) -> None:
    monkeypatch.setattr(settings, "auth_mode", "writes")
    monkeypatch.setattr(settings, "api_key", "")

    with pytest.raises(HTTPException) as error:
        await require_api_key(request_with("POST"))

    assert error.value.status_code == 401
    await require_api_key(request_with("GET"))
