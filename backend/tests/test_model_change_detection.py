import httpx
import pytest
import respx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from app.models.page_snapshot import PageSnapshot
from app.services.embeddings import cosine_similarity, embed_async

BASE = "/api/v1/competitors"
URL = "https://real-model.test/"
LONG_BASE = " ".join(
    [
        "Acme helps growing teams organize their work, collaborate securely, and understand their business."
    ]
    * 38
)
FEATURE_ANNOUNCEMENT = (
    "The new analytics workspace lets customers compare performance across projects, "
    "build custom reports, and share live dashboards with teammates. The feature also "
    "adds scheduled exports, saved views, and real-time notifications for important "
    "business events, helping teams respond to results as they happen."
)
JOB_POSTING = (
    "We are hiring a senior software engineer to join our growing engineering team. "
    "The new role will design reliable data services, collaborate with product managers, "
    "review code, and mentor colleagues. Applicants can learn more about the position "
    "and apply through the careers page."
)


def _page(revision: str, price: str = "$99") -> str:
    return (
        "<html><body><main><h1>Acme Cloud Workspace</h1>"
        f"<p>{LONG_BASE}</p><p>Pro plan: {price} per month.</p>"
        f"<p>{revision}</p></main></body></html>"
    )


@pytest.mark.model
@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("case", "old_html", "new_html"),
    [
        ("identical", _page("Updated on March 3."), _page("Updated on March 3.")),
        (
            "cosmetic",
            _page("Updated on March 3."),
            _page("Last updated: 4 March."),
        ),
        (
            "price-drop",
            _page("Updated on March 3.", "$99"),
            _page("Updated on March 3.", "$79"),
        ),
        (
            "new-feature",
            _page("Updated on March 3."),
            _page(FEATURE_ANNOUNCEMENT),
        ),
        (
            "new-job",
            _page("Updated on March 3."),
            _page(JOB_POSTING),
        ),
    ],
)
async def test_real_model_five_case_change_detection(
    client: httpx.AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    case: str,
    old_html: str,
    new_html: str,
) -> None:
    created = await client.post(BASE, json={"name": "Real model", "url": URL})
    assert created.status_code == 201
    competitor_id = created.json()["id"]

    await embed_async("Warm up the real model before mocking page requests.")
    with respx.mock(assert_all_called=True) as router:
        router.get(URL).mock(
            side_effect=[
                httpx.Response(200, text=old_html),
                httpx.Response(200, text=new_html),
            ]
        )
        first = await client.post(f"{BASE}/{competitor_id}/scrape")
        second = await client.post(f"{BASE}/{competitor_id}/scrape")

    assert first.status_code == 200
    assert second.status_code == 200
    change = second.json()["change"]

    async with db_session_factory() as session:
        snapshots = list(
            await session.scalars(
                select(PageSnapshot)
                .where(PageSnapshot.competitor_id == competitor_id)
                .order_by(PageSnapshot.scraped_at)
            )
        )
    measured_similarity = (
        change["similarity"]
        if change is not None
        else cosine_similarity(snapshots[0].embedding, snapshots[1].embedding)
    )
    print(f"{case} cosine similarity: {measured_similarity:.4f}")

    if case == "identical":
        assert change is None
    elif case == "cosmetic":
        assert change is not None
        assert change["is_meaningful"] is False
        assert change["signals"] == []
    elif case == "price-drop":
        assert change is not None
        assert change["is_meaningful"] is True
        assert change["category"] == "pricing"
        assert "structured" in change["signals"]
    elif case == "new-feature":
        assert change is not None
        assert change["is_meaningful"] is True
        assert "new_content" in change["signals"]
        assert change["category"] == "product"
    else:
        assert change is not None
        assert change["is_meaningful"] is True
        assert change["category"] == "hiring"
