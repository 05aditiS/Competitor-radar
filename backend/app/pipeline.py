import asyncio
import json
from datetime import datetime, timezone

import structlog
from sqlalchemy import select

from app.core.database import SessionFactory, wait_for_database
from app.models.app_state import AppState
from app.models.competitor import Competitor, CompetitorStatus
from app.services.enrich import enrich_pending
from app.services.crm import crm_sync_pending
from app.services.ingest import ingest
from app.services.scraper import ScrapeError
from app.services.thesis import generate_pending_theses

logger = structlog.get_logger(__name__)


async def run_pipeline() -> dict[str, int]:
    async with SessionFactory() as session:
        competitor_ids = list(
            await session.scalars(
                select(Competitor.id)
                .where(Competitor.status != CompetitorStatus.PAUSED)
                .order_by(Competitor.created_at, Competitor.id)
            )
        )

    stats = {
        "competitors": len(competitor_ids),
        "scraped": 0,
        "errors": 0,
        "changes": 0,
        "meaningful": 0,
        "filtered": 0,
        "scored": 0,
        "llm_errors": 0,
        "theses": 0,
        "synced": 0,
        "crm_failed": 0,
    }
    for competitor_id in competitor_ids:
        try:
            async with SessionFactory() as session:
                competitor = await session.get(Competitor, competitor_id)
                if competitor is None or competitor.status == CompetitorStatus.PAUSED:
                    continue
                result = await ingest(session, competitor)
            stats["scraped"] += 1
            if result.change is not None:
                stats["changes"] += 1
                if result.change.is_meaningful:
                    stats["meaningful"] += 1
                else:
                    stats["filtered"] += 1
        except ScrapeError:
            stats["errors"] += 1
        except Exception:
            stats["errors"] += 1
            logger.exception("pipeline_competitor_failed", competitor_id=str(competitor_id))

    async with SessionFactory() as session:
        enrichment = await enrich_pending(session)
        theses = await generate_pending_theses(session)
        crm = await crm_sync_pending(session)
    stats["scored"] = enrichment["scored"]
    stats["llm_errors"] = enrichment["llm_errors"] + theses["llm_errors"]
    stats["theses"] = theses["theses"]
    stats["synced"] = crm["synced"]
    stats["crm_failed"] = crm["crm_failed"]

    async with SessionFactory() as session:
        state = await session.get(AppState, 1)
        if state is None:
            state = AppState(id=1, last_pipeline_run_at=datetime.now(timezone.utc))
            session.add(state)
        else:
            state.last_pipeline_run_at = datetime.now(timezone.utc)
        await session.commit()

    logger.info("pipeline_completed", **stats)
    return stats


async def main() -> None:
    await wait_for_database()
    print(json.dumps(await run_pipeline(), sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
