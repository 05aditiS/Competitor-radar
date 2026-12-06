from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import settings
from app.pipeline import run_pipeline

scheduler = AsyncIOScheduler()


def start_scheduler() -> None:
    if scheduler.running:
        return
    scheduler.add_job(
        run_pipeline,
        "interval",
        minutes=settings.scrape_interval_minutes,
        id="competitor-radar-pipeline",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
