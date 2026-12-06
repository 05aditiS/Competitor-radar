from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.change import Change, CRMStatus, LLMStatus
from app.models.competitor import Competitor
from app.models.profile import BusinessProfile
from app.services.llm import LLMClient, score_change

logger = structlog.get_logger(__name__)
PROFILE_ID = 1


async def get_business_profile(session: AsyncSession) -> BusinessProfile:
    profile = await session.get(BusinessProfile, PROFILE_ID)
    if profile is not None:
        return profile
    return BusinessProfile(
        id=PROFILE_ID,
        company_name="",
        product="",
        customers="",
        price_point="",
        differentiators="",
    )


async def enrich_one(
    session: AsyncSession,
    change: Change,
    competitor: Competitor,
    profile: BusinessProfile,
    llm_client: LLMClient | None = None,
) -> bool:
    change.llm_attempts += 1
    change.crm_status = CRMStatus.PENDING
    change.crm_error = None
    try:
        result = await score_change(profile, competitor, change, llm_client=llm_client)
    except Exception as error:
        change.llm_status = LLMStatus.FAILED
        change.llm_error = str(error)[:4000]
        logger.exception(
            "change_enrichment_failed",
            change_id=str(change.id),
            llm_attempts=change.llm_attempts,
        )
        return False

    change.summary = result.summary
    change.impact_score = result.impact_score
    change.impact_justification = result.impact_justification
    change.recommended_action = result.recommended_action
    change.category = result.category
    change.llm_status = LLMStatus.DONE
    change.llm_error = None
    change.llm_model = settings.llm_model
    change.enriched_at = datetime.now(timezone.utc)
    return True


async def enrich_pending(
    session: AsyncSession,
    limit: int = 20,
    llm_client: LLMClient | None = None,
) -> dict[str, int]:
    if not settings.llm_enabled:
        return {"scored": 0, "llm_errors": 0, "skipped": 0}

    skipped_changes = list(
        await session.scalars(
            select(Change).where(
                Change.is_meaningful.is_(False),
                Change.llm_status.in_((LLMStatus.PENDING, LLMStatus.FAILED)),
            )
        )
    )
    for change in skipped_changes:
        change.llm_status = LLMStatus.SKIPPED

    rows = (
        await session.execute(
            select(Change, Competitor)
            .join(Competitor, Competitor.id == Change.competitor_id)
            .where(
                Change.is_meaningful.is_(True),
                Change.llm_status.in_((LLMStatus.PENDING, LLMStatus.FAILED)),
                Change.llm_attempts < settings.llm_max_attempts,
            )
            .order_by(Change.detected_at, Change.id)
            .limit(limit)
        )
    ).all()
    profile = await get_business_profile(session)
    scored = 0
    errors = 0
    for change, competitor in rows:
        if await enrich_one(session, change, competitor, profile, llm_client=llm_client):
            scored += 1
        else:
            errors += 1
    await session.commit()
    return {"scored": scored, "llm_errors": errors, "skipped": len(skipped_changes)}
