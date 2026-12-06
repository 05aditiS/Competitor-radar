from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol
import uuid

import aiosmtplib
import structlog
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.app_state import AppState
from app.models.change import Change, LLMStatus
from app.models.competitor import Competitor
from app.models.thesis import CompetitorThesis
from app.services.structured import format_diff

logger = structlog.get_logger(__name__)
APP_STATE_ID = 1
TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "templates"


class EmailSender(Protocol):
    async def send(self, subject: str, html: str, text: str) -> None:
        ...


class AioSMTPEmailSender:
    async def send(self, subject: str, html: str, text: str) -> None:
        if not smtp_configured():
            raise RuntimeError("SMTP is not configured")
        message = (
            f'From: {settings.smtp_from or settings.smtp_user}\r\n'
            f'To: {", ".join(digest_recipients())}\r\n'
            f'Subject: {subject}\r\n'
            "MIME-Version: 1.0\r\n"
            'Content-Type: multipart/alternative; boundary="competitor-radar-digest"\r\n\r\n'
            '--competitor-radar-digest\r\n'
            'Content-Type: text/plain; charset="UTF-8"\r\n\r\n'
            f"{text}\r\n\r\n"
            '--competitor-radar-digest\r\n'
            'Content-Type: text/html; charset="UTF-8"\r\n\r\n'
            f"{html}\r\n\r\n"
            '--competitor-radar-digest--'
        )
        await aiosmtplib.send(
            message,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user or None,
            password=settings.smtp_password or None,
            start_tls=True,
        )


def smtp_configured() -> bool:
    return bool(
        settings.smtp_host
        and digest_recipients()
    )


def digest_recipients() -> list[str]:
    return [item.strip() for item in settings.digest_to.split(",") if item.strip()]


async def get_app_state(session: AsyncSession) -> AppState:
    state = await session.get(AppState, APP_STATE_ID)
    if state is None:
        state = AppState(
            id=APP_STATE_ID,
            last_digest_at=None,
            last_digest_count=0,
        )
        session.add(state)
        await session.flush()
    return state


def impact_badge_class(score: int) -> str:
    if score <= 4:
        return "impact-grey"
    if score <= 6:
        return "impact-amber"
    return "impact-red"


def impact_badge_style(score: int) -> str:
    if score <= 4:
        return "background:#e5e7eb;color:#374151;"
    if score <= 6:
        return "background:#fef3c7;color:#92400e;"
    return "background:#fee2e2;color:#991b1b;"


async def build_digest(
    session: AsyncSession,
) -> dict[str, object]:
    state = await get_app_state(session)
    if state.last_digest_at is not None:
        since = state.last_digest_at
    else:
        days = 7 if settings.digest_frequency == "weekly" else 1
        since = datetime.now(timezone.utc) - timedelta(days=days)

    rows = (
        await session.execute(
            select(Change, Competitor, CompetitorThesis)
            .join(Competitor, Competitor.id == Change.competitor_id)
            .outerjoin(
                CompetitorThesis,
                CompetitorThesis.competitor_id == Competitor.id,
            )
            .where(
                Change.is_meaningful.is_(True),
                Change.llm_status == LLMStatus.DONE,
                Change.detected_at >= since,
                Change.impact_score >= settings.digest_min_impact,
            )
            .order_by(Change.impact_score.desc(), Change.detected_at.desc(), Change.id.desc())
        )
    ).all()

    grouped: dict[uuid.UUID, dict[str, object]] = {}
    for change, competitor, thesis in rows:
        item = {
            "competitor": competitor.name,
            "category": change.category.value if change.category else "other",
            "impact_score": change.impact_score,
            "summary": change.summary or "",
            "recommended_action": change.recommended_action or "",
            "price_diff": format_diff(change.structured_diff),
            "badge_class": impact_badge_class(change.impact_score or 0),
            "badge_style": impact_badge_style(change.impact_score or 0),
            "change_id": str(change.id),
        }
        if competitor.id not in grouped:
            grouped[competitor.id] = {
                "competitor": competitor.name,
                "thesis": thesis.headline if thesis else None,
                "changes": [],
            }
        grouped[competitor.id]["changes"].append(item)

    competitor_groups = list(grouped.values())
    for group in competitor_groups:
        group["changes"].sort(
            key=lambda item: (
                item["impact_score"] or 0,
                item["change_id"],
            ),
            reverse=True,
        )

    all_items = [
        item
        for group in competitor_groups
        for item in group["changes"]
    ]
    highlights = all_items[:3]

    environment = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = environment.get_template("digest.html")
    html = template.render(
        groups=competitor_groups,
        highlights=highlights,
        public_base_url=settings.public_base_url.rstrip("/"),
    )
    text_lines = ["Competitor Radar Digest", ""]
    if highlights:
        text_lines.extend(["Top highlights"])
        for item in highlights:
            text_lines.append(
                f'- {item["competitor"]}: {item["summary"]} '
                f'(impact {item["impact_score"]}/10)'
            )
        text_lines.append("")
    for group in competitor_groups:
        text_lines.append(str(group["competitor"]))
        if group["thesis"]:
            text_lines.append(f'Thesis: {group["thesis"]}')
        for item in group["changes"]:
            text_lines.append(
                f'- [{item["impact_score"]}/10] {item["summary"]}'
            )
            if item["recommended_action"]:
                text_lines.append(f'  Action: {item["recommended_action"]}')
            for line in item["price_diff"]:
                text_lines.append(f"  Price: {line}")
        text_lines.append("")
    text = "\n".join(text_lines).strip()
    return {
        "count": len(all_items),
        "groups": competitor_groups,
        "highlights": highlights,
        "html": html,
        "text": text,
    }


async def send_digest(
    session: AsyncSession,
    *,
    force: bool = False,
    sender: EmailSender | None = None,
) -> dict[str, object]:
    digest = await build_digest(session)
    count = int(digest["count"])
    if not force and count == 0:
        return {"status": "suppressed", "count": 0}
    if not smtp_configured():
        return {"status": "not_configured", "count": count}

    email_sender = sender or AioSMTPEmailSender()
    await email_sender.send(
        "Competitor Radar Digest",
        str(digest["html"]),
        str(digest["text"]),
    )
    state = await get_app_state(session)
    state.last_digest_at = datetime.now(timezone.utc)
    state.last_digest_count = count
    await session.commit()
    return {"status": "sent", "count": count}
