from datetime import datetime, timezone
import uuid

import pytest

from app.core.config import settings
from app.models.change import Change, ChangeCategory, LLMStatus
from app.models.competitor import Competitor
from app.models.page_snapshot import PageSnapshot
from app.models.profile import BusinessProfile
from app.services.enrich import enrich_pending
from app.services.llm import score_change
from app.services.thesis import generate_pending_theses, generate_thesis


def _assessment(
    *,
    impact_score: int = 8,
    category: str = "product",
) -> dict[str, object]:
    return {
        "summary": "Acme launched a new analytics feature.",
        "impact_score": impact_score,
        "impact_justification": "It serves the same accounting customers.",
        "recommended_action": "Compare the feature with our roadmap.",
        "category": category,
    }


class FakeLLM:
    def __init__(self, *responses: dict[str, object] | Exception):
        self.responses = list(responses)
        self.calls: list[tuple[str, str, dict[str, object]]] = []

    async def chat_json(
        self, system: str, user: str, schema: dict[str, object]
    ) -> dict[str, object]:
        self.calls.append((system, user, schema))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


async def _new_change(
    session,
    *,
    meaningful: bool = True,
    llm_status: LLMStatus = LLMStatus.PENDING,
    impact_score: int | None = None,
    competitor: Competitor | None = None,
) -> tuple[Competitor, Change]:
    if competitor is None:
        competitor = Competitor(name="Acme", url=f"https://acme-{uuid.uuid4()}.test/")
        session.add(competitor)
        await session.flush()
    before = PageSnapshot(
        competitor_id=competitor.id,
        clean_text="Old page",
        content_hash="a" * 64,
        char_count=8,
        http_status=200,
    )
    after = PageSnapshot(
        competitor_id=competitor.id,
        clean_text="New page",
        content_hash="b" * 64,
        char_count=8,
        http_status=200,
    )
    session.add_all([before, after])
    await session.flush()
    change = Change(
        competitor_id=competitor.id,
        from_snapshot_id=before.id,
        to_snapshot_id=after.id,
        similarity=0.8,
        is_meaningful=meaningful,
        signals=["semantic"] if meaningful else [],
        category=ChangeCategory.PRODUCT,
        detector_category=ChangeCategory.PRODUCT,
        llm_status=llm_status,
        impact_score=impact_score,
        added_text="A new feature",
        removed_text="",
        detected_at=datetime.now(timezone.utc),
    )
    session.add(change)
    await session.flush()
    return competitor, change


@pytest.mark.asyncio
async def test_profile_get_and_put(client) -> None:
    empty = await client.get("/api/v1/profile")
    assert empty.status_code == 200
    assert empty.json()["company_name"] == ""

    updated = await client.put(
        "/api/v1/profile",
        json={
            "company_name": "Ledgerly",
            "product": "Accounting software",
            "customers": "Small businesses",
            "price_point": "$40/month",
            "differentiators": "Automated reconciliation",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["product"] == "Accounting software"
    assert (await client.get("/api/v1/profile")).json()["company_name"] == "Ledgerly"


@pytest.mark.asyncio
async def test_score_retries_invalid_json_and_clamps_score(db_session_factory) -> None:
    async with db_session_factory() as session:
        competitor, change = await _new_change(session)
        fake = FakeLLM({"impact_score": "bad"}, _assessment(impact_score=11))
        result = await score_change(
            BusinessProfile(
                id=1,
                company_name="Ledgerly",
                product="Accounting software",
                customers="Small businesses",
                price_point="$40/month",
                differentiators="Automated reconciliation",
            ),
            competitor,
            change,
            llm_client=fake,
        )

    assert len(fake.calls) == 2
    assert result.impact_score == 10
    assert result.category == ChangeCategory.PRODUCT
    assert "Ledgerly" in fake.calls[0][1]
    assert "Acme" in fake.calls[0][1]
    assert "semantic" in fake.calls[0][1]


@pytest.mark.asyncio
async def test_empty_profile_is_called_out_in_impact_justification(
    db_session_factory,
) -> None:
    async with db_session_factory() as session:
        competitor, change = await _new_change(session)
        result = await score_change(
            BusinessProfile(
                id=1,
                company_name="",
                product="",
                customers="",
                price_point="",
                differentiators="",
            ),
            competitor,
            change,
            llm_client=FakeLLM(_assessment()),
        )

    assert "no business profile set" in result.impact_justification.casefold()


@pytest.mark.asyncio
async def test_enrichment_retries_then_stops_at_attempt_limit(db_session_factory, monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_max_attempts", 2)
    fake = FakeLLM(RuntimeError("temporary failure"), RuntimeError("still failing"))
    async with db_session_factory() as session:
        _, change = await _new_change(session)
        first = await enrich_pending(session, llm_client=fake)
        assert first == {"scored": 0, "llm_errors": 1, "skipped": 0}
        assert change.llm_attempts == 1
        assert change.llm_status == LLMStatus.FAILED

        second = await enrich_pending(session, llm_client=fake)
        third = await enrich_pending(session, llm_client=fake)

    assert second["llm_errors"] == 1
    assert third == {"scored": 0, "llm_errors": 0, "skipped": 0}
    assert change.llm_attempts == 2
    assert len(fake.calls) == 2


@pytest.mark.asyncio
async def test_enrichment_sets_final_category_and_skips_nonmeaningful(
    db_session_factory,
) -> None:
    fake = FakeLLM(_assessment(category="pricing"), _assessment())
    async with db_session_factory() as session:
        _, meaningful = await _new_change(session)
        _, filtered = await _new_change(
            session,
            meaningful=False,
            llm_status=LLMStatus.PENDING,
        )
        stats = await enrich_pending(session, llm_client=fake)

    assert stats == {"scored": 1, "llm_errors": 0, "skipped": 1}
    assert meaningful.llm_status == LLMStatus.DONE
    assert meaningful.category == ChangeCategory.PRICING
    assert meaningful.detector_category == ChangeCategory.PRODUCT
    assert filtered.llm_status == LLMStatus.SKIPPED
    assert len(fake.calls) == 1


@pytest.mark.asyncio
async def test_disabled_enrichment_does_not_change_pending_records(
    db_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "llm_enabled", False)
    async with db_session_factory() as session:
        _, change = await _new_change(session, meaningful=False)
        stats = await enrich_pending(session)

    assert stats == {"scored": 0, "llm_errors": 0, "skipped": 0}
    assert change.llm_status == LLMStatus.PENDING


@pytest.mark.asyncio
async def test_thesis_requires_two_changes_and_is_cached_until_count_changes(
    db_session_factory,
) -> None:
    thesis_result = {
        "headline": "Expanding Intelligent Accounting Workflows",
        "narrative": "Acme is adding automation. Its new features target accounting teams.",
        "recommended_focus": "Prioritize reconciliation automation for shared customers.",
    }
    fake = FakeLLM(thesis_result, thesis_result)
    async with db_session_factory() as session:
        competitor, first = await _new_change(session, llm_status=LLMStatus.DONE)
        assert await generate_thesis(session, competitor.id, llm_client=fake) is None
        _, second = await _new_change(
            session, llm_status=LLMStatus.DONE, competitor=competitor
        )
        thesis = await generate_thesis(session, competitor.id, llm_client=fake)
        assert thesis is not None
        assert thesis.change_count == 2

        cached_stats = await generate_pending_theses(session, llm_client=fake)
        _, third = await _new_change(
            session, llm_status=LLMStatus.DONE, competitor=competitor
        )
        refreshed_stats = await generate_pending_theses(session, llm_client=fake)

    assert cached_stats == {"theses": 0, "llm_errors": 0}
    assert refreshed_stats == {"theses": 1, "llm_errors": 0}
    assert len(fake.calls) == 2


@pytest.mark.asyncio
async def test_change_feed_impact_filters_and_manual_enrichment(
    client, db_session_factory, monkeypatch
) -> None:
    import app.api.v1.intelligence as intelligence

    monkeypatch.setattr(settings, "llm_enabled", True)
    monkeypatch.setattr(intelligence, "check_ollama", lambda: _async_result((True, True)))

    async def fake_enrich(session, change, competitor, profile):
        change.impact_score = 8
        change.summary = "Acme launched a new feature."
        change.recommended_action = "Compare the feature."
        change.impact_justification = "It affects shared customers."
        change.llm_status = LLMStatus.DONE
        return True

    monkeypatch.setattr(intelligence, "enrich_one", fake_enrich)
    async with db_session_factory() as session:
        competitor, lower = await _new_change(
            session, llm_status=LLMStatus.DONE, impact_score=4
        )
        _, higher = await _new_change(
            session,
            llm_status=LLMStatus.PENDING,
            impact_score=9,
            competitor=competitor,
        )
        await session.commit()

    feed = await client.get("/api/v1/changes", params={"sort": "impact"})
    assert [item["id"] for item in feed.json()] == [str(higher.id), str(lower.id)]
    filtered = await client.get(
        "/api/v1/changes", params={"sort": "impact", "min_impact": 8}
    )
    assert [item["id"] for item in filtered.json()] == [str(higher.id)]

    detail = await client.get(f"/api/v1/changes/{higher.id}")
    assert detail.status_code == 200
    assert "impact_justification" in detail.json()
    enriched = await client.post(f"/api/v1/changes/{higher.id}/enrich")
    assert enriched.status_code == 200
    assert enriched.json()["llm_status"] == "done"


async def _async_result(result):
    return result


@pytest.mark.asyncio
async def test_llm_endpoints_report_disabled_and_unreachable(
    client, db_session_factory, monkeypatch
) -> None:
    import app.api.v1.intelligence as intelligence

    async with db_session_factory() as session:
        competitor, change = await _new_change(session)
        await session.commit()

    monkeypatch.setattr(settings, "llm_enabled", False)
    disabled = await client.post(f"/api/v1/changes/{change.id}/enrich")
    assert disabled.status_code == 503
    assert "disabled" in disabled.json()["detail"].lower()
    disabled_thesis = await client.post(
        f"/api/v1/competitors/{competitor.id}/thesis/refresh"
    )
    assert disabled_thesis.status_code == 503

    monkeypatch.setattr(settings, "llm_enabled", True)
    monkeypatch.setattr(intelligence, "check_ollama", lambda: _async_result((False, False)))
    unreachable = await client.post(f"/api/v1/changes/{change.id}/enrich")
    assert unreachable.status_code == 503
    assert "unreachable" in unreachable.json()["detail"].lower()
    unreachable_thesis = await client.post(
        f"/api/v1/competitors/{competitor.id}/thesis/refresh"
    )
    assert unreachable_thesis.status_code == 503

    missing_thesis = await client.get(f"/api/v1/competitors/{competitor.id}/thesis")
    assert missing_thesis.status_code == 404
    assert missing_thesis.json()["detail"] == "Not enough changes yet"
    status_response = await client.get("/api/v1/llm/status")
    assert status_response.status_code == 200
    assert status_response.json()["reachable"] is False

    monkeypatch.setattr(intelligence, "check_ollama", lambda: _async_result((True, False)))
    missing_model = await client.post(f"/api/v1/changes/{change.id}/enrich")
    assert missing_model.status_code == 503
    assert "model" in missing_model.json()["detail"].lower()
