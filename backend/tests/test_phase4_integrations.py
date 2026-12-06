from datetime import datetime, timedelta, timezone
import json
import uuid

import httpx
import pytest
import respx

from app.core.config import settings
from app.main import app
from app.models.app_state import AppState
from app.models.change import Change, ChangeCategory, CRMStatus, LLMStatus
from app.models.competitor import Competitor
from app.models.page_snapshot import PageSnapshot
from app.models.thesis import CompetitorThesis
from app.services.crm import crm_status, crm_sync_pending
from app.services.digest import send_digest


async def _make_change(
    session,
    *,
    competitor_name: str = "Acme",
    impact: int = 8,
    meaningful: bool = True,
    llm_status: LLMStatus = LLMStatus.DONE,
    detected_at: datetime | None = None,
    crm_status_value: CRMStatus = CRMStatus.PENDING,
) -> tuple[Competitor, Change]:
    competitor = Competitor(
        name=competitor_name,
        url=f"https://{competitor_name.lower().replace(' ', '-')}-{uuid.uuid4()}.test/",
    )
    session.add(competitor)
    await session.flush()
    before = PageSnapshot(
        competitor_id=competitor.id,
        clean_text="Old",
        content_hash="a" * 64,
        char_count=3,
        http_status=200,
    )
    after = PageSnapshot(
        competitor_id=competitor.id,
        clean_text="New",
        content_hash="b" * 64,
        char_count=3,
        http_status=200,
    )
    session.add_all([before, after])
    await session.flush()
    change = Change(
        competitor_id=competitor.id,
        from_snapshot_id=before.id,
        to_snapshot_id=after.id,
        detected_at=detected_at or datetime.now(timezone.utc),
        similarity=0.8,
        is_meaningful=meaningful,
        signals=["semantic"],
        category=ChangeCategory.PRODUCT,
        detector_category=ChangeCategory.PRODUCT,
        llm_status=llm_status,
        summary=f"{competitor_name} launched a new analytics feature.",
        impact_score=impact,
        impact_justification="It directly affects shared accounting customers.",
        recommended_action="Compare the feature with our roadmap.",
        crm_status=crm_status_value,
        structured_diff={
            "prices": {
                "changed": [
                    {
                        "label": "Pro",
                        "old": {"raw": "$99", "amount": 99, "currency": "USD"},
                        "new": {"raw": "$79", "amount": 79, "currency": "USD"},
                        "pct_change": -20.2,
                    }
                ],
                "added": [],
                "removed": [],
            }
        },
    )
    session.add(change)
    await session.flush()
    return competitor, change


@pytest.fixture
def notion_settings(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "notion_token", "secret-test")
    monkeypatch.setattr(settings, "notion_database_id", "db-test")
    monkeypatch.setattr(settings, "public_base_url", "http://localhost:8000")


@pytest.mark.asyncio
async def test_notion_create_then_update_is_idempotent(
    db_session_factory,
    notion_settings,
) -> None:
    async with db_session_factory() as session:
        competitor, change = await _make_change(session)
        await session.commit()

        async with httpx.AsyncClient() as http:
            with respx.mock(assert_all_called=True) as router:
                router.post(
                    "https://api.notion.com/v1/databases/db-test/query"
                ).mock(
                    return_value=httpx.Response(
                        200,
                        json={"results": []},
                        request=httpx.Request("POST", "https://api.notion.com/v1/databases/db-test/query"),
                    )
                )
                create_payload: dict[str, object] = {}

                def create_page(request: httpx.Request) -> httpx.Response:
                    create_payload.update(request.url.params)
                    create_payload.update(json.loads(request.content))
                    return httpx.Response(
                        200,
                        json={"id": "page-123"},
                        request=request,
                    )

                router.post("https://api.notion.com/v1/pages").mock(
                    side_effect=create_page
                )
                first = await crm_sync_pending(session, client=http)

            await session.refresh(change)
            assert first == {"synced": 1, "crm_failed": 0}
            assert change.crm_status == CRMStatus.SYNCED
            assert change.crm_page_id == "page-123"
            assert set(create_payload["properties"]) >= {
                "Name",
                "Competitor",
                "Category",
                "Impact",
                "Summary",
                "Why it matters",
                "Recommended action",
                "Price changes",
                "Source",
                "Detected",
                "Change ID",
            }

            change.crm_status = CRMStatus.PENDING
            await session.commit()
            with respx.mock(assert_all_called=True) as router:
                router.patch("https://api.notion.com/v1/pages/page-123").mock(
                    return_value=httpx.Response(
                        200,
                        json={"id": "page-123"},
                        request=httpx.Request("PATCH", "https://api.notion.com/v1/pages/page-123"),
                    )
                )
                second = await crm_sync_pending(session, client=http)

    assert second == {"synced": 1, "crm_failed": 0}


@pytest.mark.asyncio
async def test_notion_finds_existing_change_page(
    db_session_factory,
    notion_settings,
) -> None:
    async with db_session_factory() as session:
        _, change = await _make_change(session)
        await session.commit()
        async with httpx.AsyncClient() as http:
            with respx.mock(assert_all_called=True) as router:
                router.post(
                    "https://api.notion.com/v1/databases/db-test/query"
                ).mock(
                    return_value=httpx.Response(
                        200,
                        json={"results": [{"id": "existing-page"}]},
                        request=httpx.Request("POST", "https://api.notion.com/v1/databases/db-test/query"),
                    )
                )
                router.patch("https://api.notion.com/v1/pages/existing-page").mock(
                    return_value=httpx.Response(
                        200,
                        json={"id": "existing-page"},
                        request=httpx.Request("PATCH", "https://api.notion.com/v1/pages/existing-page"),
                    )
                )
                result = await crm_sync_pending(session, client=http)
        await session.refresh(change)
    assert result == {"synced": 1, "crm_failed": 0}
    assert change.crm_page_id == "existing-page"


@pytest.mark.asyncio
async def test_notion_500_then_retry_and_429_retry_after(
    db_session_factory,
    notion_settings,
) -> None:
    async with db_session_factory() as session:
        _, change = await _make_change(session)
        await session.commit()
        async with httpx.AsyncClient() as http:
            with respx.mock(assert_all_called=True) as router:
                router.post(
                    "https://api.notion.com/v1/databases/db-test/query"
                ).mock(return_value=httpx.Response(500, text="failure"))
                failed = await crm_sync_pending(session, client=http)
            await session.refresh(change)
            assert change.crm_attempts == 1
            assert change.crm_status == CRMStatus.FAILED
            assert failed == {"synced": 0, "crm_failed": 1}

            change.crm_status = CRMStatus.PENDING
            await session.commit()
            with respx.mock(assert_all_called=True) as router:
                router.post(
                    "https://api.notion.com/v1/databases/db-test/query"
                ).mock(
                    side_effect=[
                        httpx.Response(429, headers={"Retry-After": "0"}, text="slow down"),
                        httpx.Response(429, headers={"Retry-After": "0"}, text="slow down"),
                    ]
                )
                throttled = await crm_sync_pending(session, client=http)
            await session.refresh(change)

    assert throttled == {"synced": 0, "crm_failed": 1}
    assert change.crm_attempts == 2


@pytest.mark.asyncio
async def test_notion_unconfigured_and_status(
    db_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "notion_token", "")
    monkeypatch.setattr(settings, "notion_database_id", "")
    async with db_session_factory() as session:
        _, change = await _make_change(session)
        await session.commit()
        result = await crm_sync_pending(session)
        status_result = await crm_status(session)
    assert result == {"synced": 0, "crm_failed": 0}
    assert change.crm_status == CRMStatus.PENDING
    assert status_result == {"configured": False, "pending": 1, "synced": 0, "failed": 0}


@pytest.mark.asyncio
async def test_notion_500_failed_then_next_run_syncs(
    db_session_factory,
    notion_settings,
) -> None:
    async with db_session_factory() as session:
        _, change = await _make_change(session)
        await session.commit()
        async with httpx.AsyncClient() as http:
            with respx.mock(assert_all_called=True) as router:
                router.post(
                    "https://api.notion.com/v1/databases/db-test/query"
                ).mock(
                    side_effect=[
                        httpx.Response(500, text="first failure"),
                        httpx.Response(500, text="retry failure"),
                    ]
                )
                failed = await crm_sync_pending(session, client=http)
            await session.refresh(change)
            assert failed == {"synced": 0, "crm_failed": 1}
            assert change.crm_status == CRMStatus.FAILED
            assert change.crm_attempts == 1

            change.crm_status = CRMStatus.PENDING
            await session.commit()
            with respx.mock(assert_all_called=True) as router:
                router.post(
                    "https://api.notion.com/v1/databases/db-test/query"
                ).mock(return_value=httpx.Response(200, json={"results": []}))
                router.post("https://api.notion.com/v1/pages").mock(
                    return_value=httpx.Response(200, json={"id": "recovered-page"})
                )
                synced = await crm_sync_pending(session, client=http)
            await session.refresh(change)

    assert synced == {"synced": 1, "crm_failed": 0}
    assert change.crm_status == CRMStatus.SYNCED
    assert change.crm_page_id == "recovered-page"


class FakeSender:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    async def send(self, subject: str, html: str, text: str) -> None:
        self.calls.append((subject, html, text))


@pytest.mark.asyncio
async def test_digest_grouping_preview_send_and_second_send(
    client,
    db_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "smtp_host", "smtp.example")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "radar@example.com")
    monkeypatch.setattr(settings, "smtp_password", "app-password")
    monkeypatch.setattr(settings, "smtp_from", "radar@example.com")
    monkeypatch.setattr(settings, "digest_to", "a@example.com,b@example.com")
    monkeypatch.setattr(settings, "digest_min_impact", 5)
    monkeypatch.setattr(settings, "digest_frequency", "daily")

    async with db_session_factory() as session:
        acme, first = await _make_change(session, competitor_name="Acme", impact=9)
        session.add(
            CompetitorThesis(
                competitor_id=acme.id,
                headline="Acme Accelerates Analytics",
                narrative="Acme is expanding automation.",
                recommended_focus="Prioritize shared workflows.",
                change_count=1,
                llm_model="llama3.2",
            )
        )
        await _make_change(session, competitor_name="Beta", impact=7)
        await session.commit()

        preview = await client.get("/api/v1/digest/preview")
        assert preview.status_code == 200
        assert "Acme" in preview.text
        assert "Beta" in preview.text

        sender = FakeSender()
        sent = await send_digest(session, sender=sender)
        assert sent == {"status": "sent", "count": 2}
        assert len(sender.calls) == 1
        assert "Acme" in sender.calls[0][1]
        state = await session.get(AppState, 1)
        assert state is not None
        assert state.last_digest_count == 2

        suppressed = await send_digest(session, sender=sender)
        assert suppressed == {"status": "suppressed", "count": 0}
        assert len(sender.calls) == 1

        await _make_change(
            session,
            competitor_name="Gamma",
            impact=6,
            detected_at=datetime.now(timezone.utc) + timedelta(seconds=1),
        )
        await session.commit()
        newer = await send_digest(session, sender=sender)
        assert newer == {"status": "sent", "count": 1}
        assert len(sender.calls) == 2
        assert "Gamma" in sender.calls[1][1]


@pytest.mark.asyncio
async def test_digest_suppressed_and_not_configured(
    db_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_user", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "digest_to", "")
    async with db_session_factory() as session:
        result = await send_digest(session)
        assert result == {"status": "suppressed", "count": 0}

        await _make_change(session)
        await session.commit()
        not_configured = await send_digest(session)
        assert not_configured == {"status": "not_configured", "count": 1}


@pytest.mark.asyncio
async def test_api_key_auth_health_and_extension_read_state(
    client,
    db_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "api_key", "phase4-secret")
    health = await client.get("/health")
    assert health.status_code == 200

    missing = await client.get("/api/v1/changes")
    assert missing.status_code == 401
    wrong = await client.get("/api/v1/changes", headers={"X-API-Key": "wrong"})
    assert wrong.status_code == 401
    right = await client.get(
        "/api/v1/changes",
        headers={"X-API-Key": "phase4-secret"},
    )
    assert right.status_code == 200

    async with db_session_factory() as session:
        _, unread = await _make_change(session)
        unread.is_read = False
        await session.commit()

    headers = {"X-API-Key": "phase4-secret"}
    count = await client.get("/api/v1/changes/unread-count", headers=headers)
    assert count.json() == {"count": 1}
    read_all = await client.post("/api/v1/changes/read-all", headers=headers)
    assert read_all.status_code == 200
    assert read_all.json()["count"] == 1
    assert (
        await client.get("/api/v1/changes/unread-count", headers=headers)
    ).json() == {"count": 0}

    monkeypatch.setattr(settings, "api_key", "")
    disabled = await client.get("/api/v1/changes")
    assert disabled.status_code == 200


@pytest.mark.asyncio
async def test_chrome_extension_cors_preflight(client) -> None:
    response = await client.options(
        "/api/v1/changes",
        headers={
            "Origin": "chrome-extension://abcdefghijklmnop",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-API-Key",
        },
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" in response.headers
