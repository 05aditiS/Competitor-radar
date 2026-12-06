import asyncio
from datetime import datetime, timezone
from typing import Any

import httpx
import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.change import Change, CRMStatus, LLMStatus
from app.models.competitor import Competitor
from app.services.structured import format_diff

logger = structlog.get_logger(__name__)
NOTION_VERSION = "2022-06-28"


def notion_configured() -> bool:
    return bool(settings.notion_token and settings.notion_database_id)


def _rich_text(value: str | None, limit: int = 2000) -> list[dict[str, Any]]:
    text = (value or "")[:limit]
    return [{"type": "text", "text": {"content": text}}] if text else []


def _truncate(value: str | None, limit: int) -> str:
    return (value or "")[:limit]


def notion_properties(
    change: Change,
    competitor: Competitor,
) -> dict[str, Any]:
    title_summary = _truncate(change.summary or "Competitor change", 90)
    category = (change.category.value if change.category else "other")
    price_diff = "\n".join(format_diff(change.structured_diff))
    detected = change.detected_at.isoformat()
    source = f"{settings.public_base_url}/api/v1/changes/{change.id}"
    return {
        "Name": {
            "title": [{"type": "text", "text": {"content": f"{competitor.name}: {title_summary}"}}],
        },
        "Competitor": {"select": {"name": competitor.name[:100]}},
        "Category": {"select": {"name": category}},
        "Impact": {"number": change.impact_score},
        "Summary": {"rich_text": _rich_text(change.summary)},
        "Why it matters": {"rich_text": _rich_text(change.impact_justification)},
        "Recommended action": {"rich_text": _rich_text(change.recommended_action)},
        "Price changes": {"rich_text": _rich_text(price_diff)},
        "Source": {"url": source},
        "Detected": {"date": {"start": detected}},
        "Change ID": {"rich_text": _rich_text(str(change.id))},
    }


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.notion_token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }


async def _notion_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    **kwargs: Any,
) -> httpx.Response:
    response = await client.request(method, url, **kwargs)
    if response.status_code in (429, *range(500, 600)) and response.status_code != 501:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                await asyncio.sleep(float(retry_after))
            except ValueError:
                pass
        response = await client.request(method, url, **kwargs)
    return response


async def _find_existing_page(
    client: httpx.AsyncClient,
    change_id: str,
) -> str | None:
    response = await _notion_request(
        client,
        "POST",
        f"https://api.notion.com/v1/databases/{settings.notion_database_id}/query",
        headers=_headers(),
        json={
            "filter": {
                "property": "Change ID",
                "rich_text": {"equals": change_id},
            },
            "page_size": 1,
        },
    )
    if response.is_error:
        response.raise_for_status()
    results = response.json().get("results", [])
    if not results:
        return None
    return results[0].get("id")


async def sync_change(
    change: Change,
    competitor: Competitor,
    *,
    client: httpx.AsyncClient | None = None,
) -> str:
    owns_client = client is None
    http = client or httpx.AsyncClient(
        timeout=settings.request_timeout_seconds,
    )
    try:
        properties = notion_properties(change, competitor)
        if change.crm_page_id:
            page_id = change.crm_page_id
            response = await _notion_request(
                http,
                "PATCH",
                f"https://api.notion.com/v1/pages/{page_id}",
                headers=_headers(),
                json={"properties": properties},
            )
        else:
            page_id = await _find_existing_page(http, str(change.id))
            if page_id:
                response = await _notion_request(
                    http,
                    "PATCH",
                    f"https://api.notion.com/v1/pages/{page_id}",
                    headers=_headers(),
                    json={"properties": properties},
                )
            else:
                response = await _notion_request(
                    http,
                    "POST",
                    "https://api.notion.com/v1/pages",
                    headers=_headers(),
                    json={
                        "parent": {"database_id": settings.notion_database_id},
                        "properties": properties,
                    },
                )
        if response.is_error:
            raise httpx.HTTPStatusError(
                f"Notion returned {response.status_code}: {response.text}",
                request=response.request,
                response=response,
            )
        if not page_id:
            page_id = response.json()["id"]
        return page_id
    finally:
        if owns_client:
            await http.aclose()


async def crm_sync_pending(
    session: AsyncSession,
    limit: int = 50,
    *,
    client: httpx.AsyncClient | None = None,
) -> dict[str, int]:
    if not notion_configured():
        return {"synced": 0, "crm_failed": 0}

    rows = (
        await session.execute(
            select(Change, Competitor)
            .join(Competitor, Competitor.id == Change.competitor_id)
            .where(
                Change.llm_status == LLMStatus.DONE,
                Change.crm_status.in_((CRMStatus.PENDING, CRMStatus.FAILED)),
                Change.crm_attempts < 5,
            )
            .order_by(Change.detected_at, Change.id)
            .limit(limit)
        )
    ).all()

    synced = 0
    failed = 0
    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=settings.request_timeout_seconds)
    try:
        for change, competitor in rows:
            change.crm_attempts += 1
            try:
                page_id = await sync_change(change, competitor, client=http)
                change.crm_page_id = page_id
                change.crm_status = CRMStatus.SYNCED
                change.crm_error = None
                change.crm_synced_at = datetime.now(timezone.utc)
                synced += 1
            except Exception as error:
                change.crm_status = CRMStatus.FAILED
                change.crm_error = str(error)[:4000]
                failed += 1
                logger.exception(
                    "crm_sync_failed",
                    change_id=str(change.id),
                    crm_attempts=change.crm_attempts,
                )
        await session.commit()
    finally:
        if owns_client:
            await http.aclose()
    return {"synced": synced, "crm_failed": failed}


async def crm_status(session: AsyncSession) -> dict[str, Any]:
    result = await session.execute(
        select(
            Change.crm_status,
            func.count(Change.id),
        )
        .select_from(Change)
        .group_by(Change.crm_status)
    )
    counts = {
        (status.value if hasattr(status, "value") else str(status)): count
        for status, count in result.all()
    }
    return {
        "configured": notion_configured(),
        "pending": counts.get(CRMStatus.PENDING.value, 0),
        "synced": counts.get(CRMStatus.SYNCED.value, 0),
        "failed": counts.get(CRMStatus.FAILED.value, 0),
    }
