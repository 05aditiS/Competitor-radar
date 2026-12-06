import httpx
import pytest
import respx

from app.services import embeddings

BASE = "/api/v1/competitors"
URL = "https://change-feed.test/"


@pytest.mark.asyncio
async def test_scrape_change_summary_and_change_feed_filters(client, monkeypatch) -> None:
    monkeypatch.setattr(
        embeddings,
        "_embedder",
        lambda texts: [[1.0] + [0.0] * (embeddings.VECTOR_SIZE - 1) for _ in texts],
    )
    created = await client.post(BASE, json={"name": "Feed competitor", "url": URL})
    assert created.status_code == 201
    competitor_id = created.json()["id"]

    page_versions = [
        "<article><h2>Pro</h2><p>$99</p><p>Advanced analytics for growing teams.</p></article>",
        "<article><h2>Pro</h2><p>$79</p><p>Advanced analytics for growing teams.</p></article>",
        (
            "<article><h2>Pro</h2><p>$79</p><p>Advanced analytics for growing teams.</p>"
            "<p>Updated on March 3.</p></article>"
        ),
    ]
    with respx.mock(assert_all_called=True) as router:
        router.get(URL).mock(
            side_effect=[httpx.Response(200, text=page) for page in page_versions]
        )
        first = await client.post(f"{BASE}/{competitor_id}/scrape")
        price_change = await client.post(f"{BASE}/{competitor_id}/scrape")
        cosmetic_change = await client.post(f"{BASE}/{competitor_id}/scrape")

    assert first.json()["change"] is None
    price_summary = price_change.json()["change"]
    assert price_summary["is_meaningful"] is True
    assert price_summary["category"] == "pricing"
    assert any("$99" in line and "$79" in line for line in price_summary["formatted_diff_lines"])
    assert cosmetic_change.json()["change"]["is_meaningful"] is False

    default_feed = await client.get("/api/v1/changes")
    assert default_feed.status_code == 200
    assert len(default_feed.json()) == 1
    assert default_feed.json()[0]["competitor_name"] == "Feed competitor"

    full_feed = await client.get("/api/v1/changes", params={"meaningful_only": False})
    assert len(full_feed.json()) == 2
    assert len((await client.get("/api/v1/changes", params={"category": "pricing"})).json()) == 1
    assert len(
        (
            await client.get(
                "/api/v1/changes",
                params={
                    "competitor_id": competitor_id,
                    "meaningful_only": False,
                    "unread_only": True,
                    "limit": 1,
                    "offset": 1,
                },
            )
        ).json()
    ) == 1
    assert len((await client.get(f"{BASE}/{competitor_id}/changes")).json()) == 1

    price_id = price_summary["id"]
    detail = await client.get(f"/api/v1/changes/{price_id}")
    assert detail.status_code == 200
    assert detail.json()["added_text"]
    marked_read = await client.post(f"/api/v1/changes/{price_id}/read")
    assert marked_read.json()["is_read"] is True
    unread_feed = await client.get("/api/v1/changes", params={"meaningful_only": False, "unread_only": True})
    assert len(unread_feed.json()) == 1
