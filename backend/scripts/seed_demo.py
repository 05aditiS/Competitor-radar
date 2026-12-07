"""Insert deterministic local demo data without scraping or LLM calls."""

import argparse
import asyncio
from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import delete, select

from app.core.database import SessionFactory
from app.models import (
    BusinessProfile,
    Change,
    Competitor,
    CompetitorThesis,
    PageSnapshot,
)
from app.models.change import ChangeCategory, CRMStatus, LLMStatus
from app.models.competitor import CompetitorStatus

DEMO_COMPETITORS = [
    {
        "id": "10000000-0000-4000-8000-000000000001",
        "name": "Northstar Analytics",
        "url": "https://northstar.example.com/pricing",
    },
    {
        "id": "10000000-0000-4000-8000-000000000002",
        "name": "Metric Harbor",
        "url": "https://metric-harbor.example.com/product",
    },
    {
        "id": "10000000-0000-4000-8000-000000000003",
        "name": "Signal Grove",
        "url": "https://signal-grove.example.com/company",
    },
    {
        "id": "10000000-0000-4000-8000-000000000004",
        "name": "Brightpath Data",
        "url": "https://brightpath.example.com/careers",
    },
]

CHANGE_EXAMPLES = [
    ("pricing", 9, "Pro plan price lowered", "Pro plan: $99 per month", "Pro plan: $79 per month"),
    ("product", 8, "Launched automated anomaly detection", "Manual review is available.", "Automated anomaly detection now flags unusual trends."),
    ("messaging", 5, "Updated the homepage positioning", "Analytics for every team.", "Forecasting intelligence for ambitious teams."),
    ("hiring", 6, "Opened a senior data role", "Our team is growing.", "We are hiring a senior data engineer."),
    ("pricing", 7, "Added an annual billing option", "Pro plan: $79 per month", "Pro plan: $79 per month\nAnnual plan: $790 per year"),
    ("product", 6, "Expanded dashboard exports", "Export CSV reports.", "Export CSV and scheduled PDF reports."),
    ("leadership", 7, "Named a new product leader", "Meet our leadership team.", "Jordan Lee joins as Chief Product Officer."),
    ("messaging", 4, "Refreshed the customer promise", "Reliable reporting for modern teams.", "Clear insights for teams moving faster."),
    ("pricing", 8, "Introduced a team plan", "Pro plan: $79 per month", "Pro plan: $79 per month\nTeam plan: $149 per month"),
    ("product", 9, "Added cross-workspace search", "Search within each project.", "Search customers, projects, and workspaces together."),
    ("hiring", 3, "Added a customer success position", "We support customers worldwide.", "We are hiring a customer success manager."),
    ("leadership", 5, "Added a board advisor", "Our advisors help guide the company.", "Taylor Morgan joins as an independent board advisor."),
]


def demo_uuid(value: str) -> uuid.UUID:
    return uuid.UUID(value)


async def seed(reset: bool = False) -> None:
    competitor_ids = [demo_uuid(item["id"]) for item in DEMO_COMPETITORS]
    async with SessionFactory() as session:
        if reset:
            await session.execute(
                delete(CompetitorThesis).where(CompetitorThesis.competitor_id.in_(competitor_ids))
            )
            await session.execute(delete(Change).where(Change.competitor_id.in_(competitor_ids)))
            await session.execute(
                delete(PageSnapshot).where(PageSnapshot.competitor_id.in_(competitor_ids))
            )
            await session.execute(delete(Competitor).where(Competitor.id.in_(competitor_ids)))
            await session.execute(
                delete(BusinessProfile).where(
                    BusinessProfile.id == 1,
                    BusinessProfile.company_name == "Northstar Ledger",
                )
            )
            await session.commit()

        profile = await session.get(BusinessProfile, 1)
        if profile is None:
            session.add(
                BusinessProfile(
                    id=1,
                    company_name="Northstar Ledger",
                    product="Cloud accounting and financial operations software",
                    customers="Small-business finance teams and independent accountants",
                    price_point="$40 per month",
                    differentiators="Automated bookkeeping, fast reconciliation, and clear reporting",
                )
            )

        existing_ids = set(
            (await session.scalars(select(Competitor.id))).all()
        )
        competitors: list[Competitor] = []
        for item in DEMO_COMPETITORS:
            competitor_id = demo_uuid(item["id"])
            if competitor_id not in existing_ids:
                competitor = Competitor(
                    id=competitor_id,
                    name=item["name"],
                    url=item["url"],
                    status=CompetitorStatus.ACTIVE,
                )
                session.add(competitor)
                competitors.append(competitor)

        if competitors:
            await session.flush()
            now = datetime.now(timezone.utc)
            for index, competitor in enumerate(competitors):
                snapshots = [
                    PageSnapshot(
                        id=uuid.uuid5(competitor.id, "snapshot-old"),
                        competitor_id=competitor.id,
                        scraped_at=now - timedelta(days=30),
                        clean_text=f"{competitor.name} provides business intelligence software.",
                        content_hash=uuid.uuid5(competitor.id, "old-hash").hex,
                        char_count=65,
                        http_status=200,
                        extraction_method="static",
                    ),
                    PageSnapshot(
                        id=uuid.uuid5(competitor.id, "snapshot-new"),
                        competitor_id=competitor.id,
                        scraped_at=now - timedelta(days=14),
                        clean_text=f"{competitor.name} offers new plans and product capabilities.",
                        content_hash=uuid.uuid5(competitor.id, "new-hash").hex,
                        char_count=70,
                        http_status=200,
                        extraction_method="static",
                    ),
                ]
                session.add_all(snapshots)
                competitor.last_checked_at = now - timedelta(hours=index + 2)

            await session.flush()
            for idx, example in enumerate(CHANGE_EXAMPLES):
                category, score, summary, old_text, new_text = example
                competitor = competitors[idx % len(competitors)]
                previous = uuid.uuid5(competitor.id, "snapshot-old")
                current = uuid.uuid5(competitor.id, "snapshot-new")
                diff = None
                if category == "pricing":
                    if idx == 0:
                        diff = {
                            "prices": {
                                "changed": [{
                                    "label": "Pro plan",
                                    "old": {"amount": 99.0, "currency": "USD", "raw": "$99"},
                                    "new": {"amount": 79.0, "currency": "USD", "raw": "$79"},
                                    "pct_change": -20.2,
                                }],
                                "added": [],
                                "removed": [],
                            }
                        }
                    else:
                        label, amount, raw = (
                            ("Annual plan", 790.0, "$790/year")
                            if idx == 4
                            else ("Team plan", 149.0, "$149/month")
                        )
                        diff = {
                            "prices": {
                                "changed": [],
                                "added": [{
                                    "label": label,
                                    "amount": amount,
                                    "currency": "USD",
                                    "raw": raw,
                                }],
                                "removed": [],
                            }
                        }
                detected = now - timedelta(days=idx * 1.1 + 1)
                session.add(
                    Change(
                        id=uuid.uuid5(uuid.NAMESPACE_URL, f"competitor-radar-demo-change-{idx}"),
                        competitor_id=competitor.id,
                        from_snapshot_id=previous,
                        to_snapshot_id=current,
                        detected_at=detected,
                        similarity=0.82 + idx * 0.01,
                        is_meaningful=True,
                        signals=["structured_price"] if diff else ["semantic", "new_content"],
                        category=ChangeCategory(category),
                        detector_category=ChangeCategory(category),
                        summary=summary,
                        impact_score=score,
                        impact_justification=f"This move could influence Northstar Ledger’s small-business customers because {summary.lower()}.",
                        recommended_action="Review the customer impact and compare it with our current roadmap.",
                        llm_status=LLMStatus.DONE,
                        llm_model="demo-seed",
                        enriched_at=detected,
                        crm_status=CRMStatus.PENDING,
                        structured_diff=diff,
                        added_text=new_text,
                        removed_text=old_text,
                        is_read=idx in (2, 5, 8),
                    )
                )

            session.add_all([
                CompetitorThesis(
                    competitor_id=competitors[0].id,
                    headline="Compete on value and automation",
                    narrative="Northstar Analytics is expanding its appeal through accessible pricing and practical automation. Its recent moves suggest a focus on simplifying financial workflows for growing teams.",
                    recommended_focus="Emphasize time saved through reliable reconciliation and highlight the full value of the current plan.",
                    change_count=4,
                    generated_at=now - timedelta(days=2),
                    llm_model="demo-seed",
                ),
                CompetitorThesis(
                    competitor_id=competitors[1].id,
                    headline="Broaden the analytics workbench",
                    narrative="Metric Harbor is making its product more useful across team workflows with deeper search and reporting. The company appears to be increasing product breadth to retain larger customer accounts.",
                    recommended_focus="Prioritize connected reporting workflows and communicate a clear path from analysis to action.",
                    change_count=3,
                    generated_at=now - timedelta(days=1),
                    llm_model="demo-seed",
                ),
            ])
        await session.commit()
        print(f"Demo data ready: {len(DEMO_COMPETITORS)} competitors, {len(CHANGE_EXAMPLES)} changes.")
        print("The .example.com competitor URLs are placeholders and are not scraped by this script.")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="Delete the deterministic demo rows before seeding")
    args = parser.parse_args()
    await seed(reset=args.reset)


if __name__ == "__main__":
    asyncio.run(main())
