from datetime import datetime, timezone
import uuid

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.change import Change, LLMStatus
from app.models.competitor import Competitor
from app.models.thesis import CompetitorThesis
from app.services.enrich import get_business_profile
from app.services.llm import LLMClient, write_thesis

logger = structlog.get_logger(__name__)


async def enriched_changes(
    session: AsyncSession, competitor_id: uuid.UUID
) -> list[Change]:
    return list(
        await session.scalars(
            select(Change)
            .where(
                Change.competitor_id == competitor_id,
                Change.llm_status == LLMStatus.DONE,
            )
            .order_by(Change.detected_at, Change.id)
        )
    )


async def generate_thesis(
    session: AsyncSession,
    competitor_id: uuid.UUID,
    *,
    force: bool = False,
    llm_client: LLMClient | None = None,
) -> CompetitorThesis | None:
    competitor = await session.get(Competitor, competitor_id)
    if competitor is None:
        return None
    changes = await enriched_changes(session, competitor_id)
    if len(changes) < 2:
        return None

    thesis = await session.get(CompetitorThesis, competitor_id)
    if thesis is not None and thesis.change_count == len(changes) and not force:
        return thesis
    result = await write_thesis(
        await get_business_profile(session),
        competitor,
        changes,
        llm_client=llm_client,
    )
    if thesis is None:
        thesis = CompetitorThesis(
            competitor_id=competitor_id,
            headline=result.headline,
            narrative=result.narrative,
            recommended_focus=result.recommended_focus,
            change_count=len(changes),
            generated_at=datetime.now(timezone.utc),
            llm_model=settings.llm_model,
        )
        session.add(thesis)
    else:
        thesis.headline = result.headline
        thesis.narrative = result.narrative
        thesis.recommended_focus = result.recommended_focus
        thesis.change_count = len(changes)
        thesis.generated_at = datetime.now(timezone.utc)
        thesis.llm_model = settings.llm_model
    await session.commit()
    await session.refresh(thesis)
    return thesis


async def generate_pending_theses(
    session: AsyncSession,
    llm_client: LLMClient | None = None,
) -> dict[str, int]:
    if not settings.llm_enabled:
        return {"theses": 0, "llm_errors": 0}

    competitor_ids = list(
        await session.scalars(select(Competitor.id).order_by(Competitor.id))
    )
    thesis_count = 0
    llm_errors = 0
    for competitor_id in competitor_ids:
        change_count = await session.scalar(
            select(func.count(Change.id)).where(
                Change.competitor_id == competitor_id,
                Change.llm_status == LLMStatus.DONE,
            )
        )
        cached = await session.get(CompetitorThesis, competitor_id)
        if change_count is None or change_count < 2:
            continue
        if cached is not None and cached.change_count == change_count:
            continue
        try:
            result = await generate_thesis(
                session, competitor_id, llm_client=llm_client
            )
            thesis_count += int(result is not None)
        except Exception as error:
            llm_errors += 1
            logger.exception(
                "competitor_thesis_generation_failed",
                competitor_id=str(competitor_id),
                error=str(error),
            )
    return {"theses": thesis_count, "llm_errors": llm_errors}
