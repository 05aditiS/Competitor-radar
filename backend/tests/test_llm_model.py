from datetime import datetime, timedelta, timezone
import time
import uuid

import pytest

from app.models.change import Change, ChangeCategory
from app.models.competitor import Competitor
from app.models.profile import BusinessProfile
from app.schemas.intelligence import ChangeAssessment
from app.services.llm import score_change, write_thesis

COMPETITOR = Competitor(
    id=uuid.uuid4(),
    name="InvoiceWorks",
    url="https://invoiceworks.example/",
)
CHANGE_TEXT = (
    "InvoiceWorks launched AI invoice-matching for accounting teams. "
    "The feature automatically matches supplier invoices to bank transactions."
)


def _profile(
    company: str,
    product: str,
    customers: str,
    differentiators: str,
) -> BusinessProfile:
    return BusinessProfile(
        id=1,
        company_name=company,
        product=product,
        customers=customers,
        price_point="$40 per month",
        differentiators=differentiators,
    )


def _change(index: int, summary: str) -> Change:
    detected_at = datetime.now(timezone.utc) + timedelta(seconds=index)
    return Change(
        id=uuid.uuid4(),
        competitor_id=COMPETITOR.id,
        from_snapshot_id=uuid.uuid4(),
        to_snapshot_id=uuid.uuid4(),
        detected_at=detected_at,
        similarity=0.8,
        is_meaningful=True,
        signals=["semantic", "new_content"],
        category=ChangeCategory.PRODUCT,
        detector_category=ChangeCategory.PRODUCT,
        added_text=summary,
        removed_text="",
        summary=summary,
        impact_score=7,
    )


@pytest.mark.llm
@pytest.mark.asyncio
async def test_live_ollama_scores_schema_relevance_and_thesis() -> None:
    accounting_profile = _profile(
        "Ledgerly",
        "Accounting software with invoice matching",
        "Small-business finance teams",
        "Automated bookkeeping and reconciliation",
    )
    pet_profile = _profile(
        "PawParcel",
        "Pet-food delivery subscription",
        "Pet owners",
        "Personalized food plans and home delivery",
    )
    competitor = Competitor(
        id=COMPETITOR.id,
        name=COMPETITOR.name,
        url=COMPETITOR.url,
    )
    change = _change(0, CHANGE_TEXT)
    start = time.perf_counter()
    accounting_result = await score_change(accounting_profile, competitor, change)
    accounting_seconds = time.perf_counter() - start
    start = time.perf_counter()
    pet_result = await score_change(pet_profile, competitor, change)
    pet_seconds = time.perf_counter() - start

    assert isinstance(accounting_result, ChangeAssessment)
    assert 1 <= accounting_result.impact_score <= 10
    assert accounting_result.summary.strip()
    assert accounting_result.impact_score > pet_result.impact_score

    changes = [
        _change(1, "InvoiceWorks introduced automated invoice matching."),
        _change(2, "InvoiceWorks added accounting workflow automation."),
        _change(3, "InvoiceWorks expanded its finance-team integrations."),
    ]
    start = time.perf_counter()
    thesis = await write_thesis(accounting_profile, competitor, changes)
    thesis_seconds = time.perf_counter() - start
    assert 3 <= len(thesis.headline.split()) <= 7
    assert thesis.narrative.strip()

    elapsed = [accounting_seconds, pet_seconds, thesis_seconds]
    print(
        "llama3.2 impact scores: "
        f"accounting={accounting_result.impact_score}, pet_food={pet_result.impact_score}; "
        f"seconds per call={elapsed}; average={sum(elapsed) / len(elapsed):.2f}"
    )
