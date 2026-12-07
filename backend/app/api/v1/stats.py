from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.models.app_state import AppState
from app.models.change import Change
from app.models.competitor import Competitor

router = APIRouter(tags=["stats"])


@router.get("/stats")
async def dashboard_stats(session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    since = datetime.now(timezone.utc) - timedelta(days=7)
    competitors = await session.scalar(select(func.count(Competitor.id))) or 0
    meaningful_7d = await session.scalar(
        select(func.count(Change.id)).where(
            Change.is_meaningful.is_(True),
            Change.detected_at >= since,
        )
    ) or 0
    high_impact_7d = await session.scalar(
        select(func.count(Change.id)).where(
            Change.is_meaningful.is_(True),
            Change.detected_at >= since,
            Change.impact_score >= 7,
        )
    ) or 0
    unread = await session.scalar(
        select(func.count(Change.id)).where(
            Change.is_meaningful.is_(True),
            Change.is_read.is_(False),
        )
    ) or 0
    state = await session.get(AppState, 1)
    return {
        "competitors": competitors,
        "meaningful_7d": meaningful_7d,
        "high_impact_7d": high_impact_7d,
        "unread": unread,
        "last_pipeline_run_at": state.last_pipeline_run_at if state else None,
    }
