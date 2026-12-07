import httpx
import pytest
import respx

import app.pipeline as pipeline
from app.models.competitor import Competitor, CompetitorStatus


@pytest.mark.asyncio
async def test_pipeline_continues_after_one_competitor_scrape_fails(
    client,
    db_session_factory,
    monkeypatch,
) -> None:
    monkeypatch.setattr(pipeline, "SessionFactory", db_session_factory)
    async with db_session_factory() as session:
        working = Competitor(name="Working", url="https://working.test/")
        failing = Competitor(name="Failing", url="https://failing.test/")
        paused = Competitor(
            name="Paused",
            url="https://paused.test/",
            status=CompetitorStatus.PAUSED,
        )
        session.add_all([working, failing, paused])
        await session.commit()

    with respx.mock(assert_all_called=True) as router:
        router.get("https://working.test/").mock(
            return_value=httpx.Response(
                200,
                text="<article><p>Our product is available for growing businesses.</p></article>",
            )
        )
        router.get("https://failing.test/").mock(
            return_value=httpx.Response(500, text="Unavailable")
        )
        response = await client.post("/api/v1/pipeline/run")

    assert response.status_code == 200
    stats = response.json()
    assert stats == {
        "competitors": 2,
        "scraped": 1,
        "errors": 1,
        "changes": 0,
        "meaningful": 0,
        "filtered": 0,
        "scored": 0,
        "llm_errors": 0,
        "theses": 0,
        "synced": 0,
        "crm_failed": 0,
    }
    dashboard = await client.get("/api/v1/stats")
    assert dashboard.status_code == 200
    assert dashboard.json()["last_pipeline_run_at"] is not None
