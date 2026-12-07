import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.models.change import Change, ChangeCategory
from app.models.competitor import Competitor
from app.schemas.change import ChangeDetail, ChangeFeedItem, ChangeReadStatus
from app.services.structured import format_diff

router = APIRouter(tags=["changes"])


@router.get("/changes/unread-count")
async def unread_change_count(
    session: AsyncSession = Depends(get_session),
) -> dict[str, int]:
    return {
        "count": (
            await session.scalar(
                select(func.count(Change.id)).where(
                    Change.is_meaningful.is_(True),
                    Change.is_read.is_(False),
                )
            )
        )
        or 0
    }


@router.post("/changes/read-all")
async def read_all_changes(
    session: AsyncSession = Depends(get_session),
) -> dict[str, int]:
    result = await session.execute(
        update(Change)
        .where(Change.is_read.is_(False))
        .values(is_read=True)
    )
    await session.commit()
    return {"count": result.rowcount or 0}


async def _change_feed(
    session: AsyncSession,
    *,
    competitor_id: uuid.UUID | None,
    category: ChangeCategory | None,
    meaningful_only: bool,
    unread_only: bool,
    limit: int,
    offset: int,
    sort: Literal["newest", "impact"],
    min_impact: int | None,
    since: datetime | None,
) -> list[ChangeFeedItem]:
    statement = select(Change, Competitor.name).join(
        Competitor, Competitor.id == Change.competitor_id
    )
    if competitor_id is not None:
        statement = statement.where(Change.competitor_id == competitor_id)
    if category is not None:
        statement = statement.where(Change.category == category)
    if meaningful_only:
        statement = statement.where(Change.is_meaningful.is_(True))
    if unread_only:
        statement = statement.where(Change.is_read.is_(False))
    if min_impact is not None:
        statement = statement.where(Change.impact_score >= min_impact)
    if since is not None:
        statement = statement.where(Change.detected_at >= since)
    if sort == "impact":
        ordering = (
            Change.impact_score.desc().nullslast(),
            Change.detected_at.desc(),
            Change.id.desc(),
        )
    else:
        ordering = (Change.detected_at.desc(), Change.id.desc())
    result = await session.execute(
        statement.order_by(*ordering)
        .limit(limit)
        .offset(offset)
    )
    return [
        ChangeFeedItem(
            id=change.id,
            competitor_id=change.competitor_id,
            competitor_name=competitor_name,
            detected_at=change.detected_at,
            similarity=change.similarity,
            is_meaningful=change.is_meaningful,
            signals=change.signals,
            category=change.category,
            structured_diff=change.structured_diff,
            formatted_diff_lines=format_diff(change.structured_diff),
            is_read=change.is_read,
            impact_score=change.impact_score,
            summary=change.summary,
            recommended_action=change.recommended_action,
            llm_status=change.llm_status,
        )
        for change, competitor_name in result.all()
    ]


def _feed_parameters(
    category: ChangeCategory | None,
    meaningful_only: bool,
    unread_only: bool,
    limit: int,
    offset: int,
    sort: Literal["newest", "impact"],
    min_impact: int | None,
    since: datetime | None,
) -> dict[str, Any]:
    return {
        "category": category,
        "meaningful_only": meaningful_only,
        "unread_only": unread_only,
        "limit": limit,
        "offset": offset,
        "sort": sort,
        "min_impact": min_impact,
        "since": since,
    }


@router.get("/changes", response_model=list[ChangeFeedItem])
async def list_changes(
    competitor_id: uuid.UUID | None = None,
    category: ChangeCategory | None = None,
    meaningful_only: bool = True,
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    sort: Literal["newest", "impact"] = "newest",
    min_impact: Annotated[int | None, Query(ge=1, le=10)] = None,
    since: datetime | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[ChangeFeedItem]:
    return await _change_feed(
        session,
        competitor_id=competitor_id,
        **_feed_parameters(
            category, meaningful_only, unread_only, limit, offset, sort, min_impact, since
        ),
    )


@router.get("/changes/{change_id}", response_model=ChangeDetail)
async def get_change(
    change_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> ChangeDetail:
    result = await session.execute(
        select(Change, Competitor.name)
        .join(Competitor, Competitor.id == Change.competitor_id)
        .where(Change.id == change_id)
    )
    record = result.one_or_none()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Change not found")
    change, competitor_name = record
    return ChangeDetail(
        id=change.id,
        competitor_id=change.competitor_id,
        competitor_name=competitor_name,
        detected_at=change.detected_at,
        similarity=change.similarity,
        is_meaningful=change.is_meaningful,
        signals=change.signals,
        category=change.category,
        structured_diff=change.structured_diff,
        formatted_diff_lines=format_diff(change.structured_diff),
        is_read=change.is_read,
        impact_score=change.impact_score,
        summary=change.summary,
        recommended_action=change.recommended_action,
        llm_status=change.llm_status,
        from_snapshot_id=change.from_snapshot_id,
        to_snapshot_id=change.to_snapshot_id,
        added_text=change.added_text,
        removed_text=change.removed_text,
        impact_justification=change.impact_justification,
        detector_category=change.detector_category,
        llm_error=change.llm_error,
        llm_attempts=change.llm_attempts,
        llm_model=change.llm_model,
        enriched_at=change.enriched_at,
        crm_status=change.crm_status,
    )


@router.post("/changes/{change_id}/read", response_model=ChangeReadStatus)
async def mark_change_read(
    change_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> ChangeReadStatus:
    change = await session.get(Change, change_id)
    if change is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Change not found")
    change.is_read = True
    await session.commit()
    return ChangeReadStatus(id=change.id, is_read=change.is_read)


@router.get("/competitors/{competitor_id}/changes", response_model=list[ChangeFeedItem])
async def list_competitor_changes(
    competitor_id: uuid.UUID,
    category: ChangeCategory | None = None,
    meaningful_only: bool = True,
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    sort: Literal["newest", "impact"] = "newest",
    min_impact: Annotated[int | None, Query(ge=1, le=10)] = None,
    since: datetime | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[ChangeFeedItem]:
    if await session.get(Competitor, competitor_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Competitor not found")
    return await _change_feed(
        session,
        competitor_id=competitor_id,
        **_feed_parameters(
            category, meaningful_only, unread_only, limit, offset, sort, min_impact, since
        ),
    )
