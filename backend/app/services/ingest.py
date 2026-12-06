from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.change import Change, ChangeCategory, LLMStatus
from app.models.competitor import Competitor, CompetitorStatus
from app.models.page_snapshot import PageSnapshot
from app.services.classifier import changed_text, classify_change
from app.services.embeddings import cosine_similarity, embed_async
from app.services.scraper import ScrapeError, scrape_competitor
from app.services.structured import diff_fields, extract_fields

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class IngestResult:
    snapshot: PageSnapshot
    is_first: bool
    content_changed: bool
    change: Change | None


async def ingest(session: AsyncSession, competitor: Competitor) -> IngestResult:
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
    structured = extract_fields(scraped.clean_text)

    if previous is not None and not content_changed and previous.embedding is not None:
        embedding = list(previous.embedding)
    else:
        embedding = await embed_async(scraped.clean_text)

    scraped_at = datetime.now(timezone.utc)
    if previous is not None and scraped_at <= previous.scraped_at:
        scraped_at = previous.scraped_at + timedelta(microseconds=1)
    snapshot = PageSnapshot(
        competitor_id=competitor.id,
        scraped_at=scraped_at,
        clean_text=scraped.clean_text,
        content_hash=scraped.content_hash,
        embedding=embedding,
        structured=structured,
        char_count=len(scraped.clean_text),
        http_status=scraped.http_status,
        extraction_method=scraped.extraction_method,
    )
    session.add(snapshot)
    await session.flush()

    change = None
    if content_changed and previous is not None:
        previous_embedding = previous.embedding
        if previous_embedding is None:
            previous_embedding = await embed_async(previous.clean_text)
            previous.embedding = previous_embedding
        similarity = cosine_similarity(previous_embedding, embedding)

        old_structured = previous.structured or extract_fields(previous.clean_text)
        previous.structured = old_structured
        structured_diff = diff_fields(old_structured, structured)
        added_text = changed_text(previous.clean_text, scraped.clean_text)
        removed_text = changed_text(scraped.clean_text, previous.clean_text)
        signals: list[str] = []
        if similarity < settings.semantic_change_threshold:
            signals.append("semantic")
        if structured_diff is not None:
            signals.append("structured")
        if len(added_text) - len(removed_text) >= settings.min_new_content_chars:
            signals.append("new_content")

        is_meaningful = bool(signals)
        category: ChangeCategory | None = None
        if is_meaningful:
            category, _ = await classify_change(added_text, structured_diff)
        change = Change(
            competitor_id=competitor.id,
            from_snapshot_id=previous.id,
            to_snapshot_id=snapshot.id,
            similarity=similarity,
            is_meaningful=is_meaningful,
            signals=signals,
            category=category,
            detector_category=category,
            llm_status=LLMStatus.PENDING if is_meaningful else LLMStatus.SKIPPED,
            structured_diff=structured_diff,
            added_text=added_text[:4000],
            removed_text=removed_text[:4000],
        )
        session.add(change)

    competitor.last_checked_at = scraped_at
    competitor.last_error = None
    if competitor.status != CompetitorStatus.PAUSED:
        competitor.status = CompetitorStatus.ACTIVE
    await session.commit()
    await session.refresh(snapshot)
    if change is not None:
        await session.refresh(change)
    logger.info(
        "competitor_scraped",
        competitor_id=str(competitor.id),
        snapshot_id=str(snapshot.id),
        content_changed=content_changed,
        is_meaningful=change.is_meaningful if change is not None else False,
    )
    return IngestResult(snapshot, is_first, content_changed, change)
