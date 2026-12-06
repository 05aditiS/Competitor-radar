from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.competitor import Competitor, CompetitorStatus
from app.models.page_snapshot import PageSnapshot
from app.services.scraper import ScrapeError, scrape_competitor

logger = structlog.get_logger(__name__)


async def ingest(
    session: AsyncSession, competitor: Competitor
) -> tuple[PageSnapshot, bool, bool]:
    try:
        scraped = await scrape_competitor(competitor)
    except ScrapeError as error:
        competitor.status = CompetitorStatus.ERROR
        competitor.last_checked_at = datetime.now(timezone.utc)
        competitor.last_error = str(error)
        await session.commit()
        logger.warning("competitor_scrape_failed", competitor_id=str(competitor.id), error=str(error))
        raise

    previous = await session.scalar(
        select(PageSnapshot)
        .where(PageSnapshot.competitor_id == competitor.id)
        .order_by(PageSnapshot.scraped_at.desc(), PageSnapshot.id.desc())
        .limit(1)
    )
    is_first = previous is None
    content_changed = previous is not None and previous.content_hash != scraped.content_hash
    scraped_at = datetime.now(timezone.utc)
    if previous is not None and scraped_at <= previous.scraped_at:
        scraped_at = previous.scraped_at + timedelta(microseconds=1)
    snapshot = PageSnapshot(
        competitor_id=competitor.id,
        scraped_at=scraped_at,
        clean_text=scraped.clean_text,
        content_hash=scraped.content_hash,
        char_count=len(scraped.clean_text),
        http_status=scraped.http_status,
        extraction_method=scraped.extraction_method,
    )
    session.add(snapshot)
    competitor.last_checked_at = scraped_at
    competitor.last_error = None
    if competitor.status != CompetitorStatus.PAUSED:
        competitor.status = CompetitorStatus.ACTIVE
    await session.commit()
    await session.refresh(snapshot)
    logger.info(
        "competitor_scraped",
        competitor_id=str(competitor.id),
        snapshot_id=str(snapshot.id),
        content_changed=content_changed,
    )
    return snapshot, is_first, content_changed
