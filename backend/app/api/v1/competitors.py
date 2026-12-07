import uuid

import structlog
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.models.change import Change
from app.models.competitor import Competitor
from app.models.page_snapshot import PageSnapshot
from app.schemas.competitor import CompetitorCreate, CompetitorListItem, CompetitorRead, CompetitorUpdate
from app.schemas.snapshot import SnapshotRead, SnapshotSummary
from app.services.ingest import ingest
from app.services.scraper import ScrapeError
from app.services.structured import format_diff

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/competitors", tags=["competitors"])


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Competitor not found")


@router.post("", response_model=CompetitorRead, status_code=status.HTTP_201_CREATED)
async def create_competitor(
    payload: CompetitorCreate, session: AsyncSession = Depends(get_session)
) -> Competitor:
    url = str(payload.url)
    existing = await session.scalar(select(Competitor.id).where(Competitor.url == url))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="URL is already monitored")
    competitor = Competitor(
        name=payload.name,
        url=url,
        css_selector=payload.css_selector,
    )
    session.add(competitor)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        logger.info("duplicate_competitor_url", url=url)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="URL is already monitored"
        ) from error
    await session.refresh(competitor)
    return competitor


@router.get("", response_model=list[CompetitorListItem])
async def list_competitors(
    url: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[CompetitorListItem]:
    statement = (
        select(
            Competitor,
            func.count(func.distinct(PageSnapshot.id)).label("snapshot_count"),
            func.count(func.distinct(Change.id)).label("change_count"),
        )
        .outerjoin(PageSnapshot, PageSnapshot.competitor_id == Competitor.id)
        .outerjoin(Change, Change.competitor_id == Competitor.id)
        .group_by(Competitor.id)
        .order_by(Competitor.created_at.desc(), Competitor.id.desc())
    )
    if url is not None:
        statement = statement.where(Competitor.url == url)
    result = await session.execute(statement)
    return [
        CompetitorListItem(
            **CompetitorRead.model_validate(competitor).model_dump(),
            snapshot_count=snapshot_count,
            change_count=change_count,
        )
        for competitor, snapshot_count, change_count in result.all()
    ]


@router.get("/{competitor_id}", response_model=CompetitorRead)
async def get_competitor(
    competitor_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> Competitor:
    competitor = await session.get(Competitor, competitor_id)
    if competitor is None:
        raise _not_found()
    return competitor


@router.patch("/{competitor_id}", response_model=CompetitorRead)
async def update_competitor(
    competitor_id: uuid.UUID,
    payload: CompetitorUpdate,
    session: AsyncSession = Depends(get_session),
) -> Competitor:
    competitor = await session.get(Competitor, competitor_id)
    if competitor is None:
        raise _not_found()
    changes = payload.model_dump(exclude_unset=True)
    if ("name" in changes and changes["name"] is None) or (
        "url" in changes and changes["url"] is None
    ) or ("status" in changes and changes["status"] is None):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Field cannot be null")
    if "url" in changes:
        changes["url"] = str(payload.url)
        duplicate = await session.scalar(
            select(Competitor.id).where(
                Competitor.url == changes["url"],
                Competitor.id != competitor_id,
            )
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="URL is already monitored"
            )
    for field, value in changes.items():
        setattr(competitor, field, value)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        logger.info("duplicate_competitor_url", competitor_id=str(competitor_id))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="URL is already monitored"
        ) from error
    await session.refresh(competitor)
    return competitor


@router.delete("/{competitor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_competitor(
    competitor_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> Response:
    competitor = await session.get(Competitor, competitor_id)
    if competitor is None:
        raise _not_found()
    await session.delete(competitor)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{competitor_id}/scrape")
async def scrape_competitor_now(
    competitor_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> dict[str, object]:
    competitor = await session.get(Competitor, competitor_id)
    if competitor is None:
        raise _not_found()
    try:
        result = await ingest(session, competitor)
    except ScrapeError as error:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(error)) from error
    return {
        **SnapshotSummary.model_validate(result.snapshot).model_dump(mode="json"),
        "is_first": result.is_first,
        "content_changed": result.content_changed,
        "change": (
            {
                "id": str(result.change.id),
                "is_meaningful": result.change.is_meaningful,
                "signals": result.change.signals,
                "category": (
                    result.change.category.value if result.change.category is not None else None
                ),
                "similarity": result.change.similarity,
                "formatted_diff_lines": format_diff(result.change.structured_diff),
            }
            if result.change is not None
            else None
        ),
    }


@router.get("/{competitor_id}/snapshots", response_model=list[SnapshotSummary])
async def list_snapshots(
    competitor_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> list[PageSnapshot]:
    if await session.get(Competitor, competitor_id) is None:
        raise _not_found()
    result = await session.scalars(
        select(PageSnapshot)
        .where(PageSnapshot.competitor_id == competitor_id)
        .order_by(PageSnapshot.scraped_at.desc(), PageSnapshot.id.desc())
    )
    return list(result.all())


@router.get(
    "/{competitor_id}/snapshots/{snapshot_id}",
    response_model=SnapshotRead,
)
async def get_snapshot(
    competitor_id: uuid.UUID,
    snapshot_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> PageSnapshot:
    snapshot = await session.scalar(
        select(PageSnapshot).where(
            PageSnapshot.id == snapshot_id,
            PageSnapshot.competitor_id == competitor_id,
        )
    )
    if snapshot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found")
    return snapshot
