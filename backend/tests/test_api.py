import httpx
import pytest
import respx

from app.services.scraper import ScrapeError, select_html


BASE = "/api/v1/competitors"
PAGE_URL = "https://competitor.test/"
PAGE_HTML = """
<html><body>
<nav>Primary navigation boilerplate</nav>
<main><article><h1>Product updates</h1><p>We launched a new analytics platform.</p></article></main>
<footer>Footer boilerplate and cookie policy</footer>
</body></html>
"""


def test_missing_css_selector_raises_clear_scrape_error() -> None:
    with pytest.raises(ScrapeError, match="did not match any page content"):
        select_html(PAGE_HTML, "#missing")


async def create_competitor(client: httpx.AsyncClient, **values: object) -> dict[str, object]:
    payload = {"name": "Acme", "url": PAGE_URL, **values}
    response = await client.post(BASE, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.asyncio
async def test_competitor_crud_and_snapshot_cascade(client: httpx.AsyncClient) -> None:
    competitor = await create_competitor(client)
    competitor_id = competitor["id"]

    listing = await client.get(BASE)
    assert listing.status_code == 200
    assert listing.json()[0]["snapshot_count"] == 0

    detail = await client.get(f"{BASE}/{competitor_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Acme"

    updated = await client.patch(f"{BASE}/{competitor_id}", json={"name": "Acme Labs", "status": "paused"})
    assert updated.status_code == 200
    assert updated.json()["name"] == "Acme Labs"
    assert updated.json()["status"] == "paused"

    missing = await client.get(f"{BASE}/00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404

    with respx.mock(assert_all_called=False) as router:
        router.get(PAGE_URL).mock(return_value=httpx.Response(200, text=PAGE_HTML))
        scraped = await client.post(f"{BASE}/{competitor_id}/scrape")
        assert scraped.status_code == 200
        snapshot_id = scraped.json()["id"]

    summaries = await client.get(f"{BASE}/{competitor_id}/snapshots")
    assert summaries.status_code == 200
    assert "clean_text" not in summaries.json()[0]
    snapshot = await client.get(f"{BASE}/{competitor_id}/snapshots/{snapshot_id}")
    assert snapshot.status_code == 200
    assert "new analytics platform" in snapshot.json()["clean_text"]

    listing = await client.get(BASE)
    assert listing.json()[0]["snapshot_count"] == 1
    deleted = await client.delete(f"{BASE}/{competitor_id}")
    assert deleted.status_code == 204
    assert (await client.get(f"{BASE}/{competitor_id}")).status_code == 404


@pytest.mark.asyncio
async def test_duplicate_url_and_invalid_url(client: httpx.AsyncClient) -> None:
    await create_competitor(client)

    duplicate = await client.post(BASE, json={"name": "Duplicate", "url": PAGE_URL})
    assert duplicate.status_code == 409

    invalid = await client.post(BASE, json={"name": "Invalid", "url": "ftp://competitor.test"})
    assert invalid.status_code == 422


@pytest.mark.asyncio
async def test_competitor_list_filters_by_exact_url(client: httpx.AsyncClient) -> None:
    await create_competitor(client, name="First")
    await create_competitor(
        client,
        name="Second",
        url="https://another.test/path",
    )

    exact = await client.get(BASE, params={"url": PAGE_URL})
    different_path = await client.get(BASE, params={"url": "https://competitor.test/other"})

    assert exact.status_code == 200
    assert [item["name"] for item in exact.json()] == ["First"]
    assert different_path.status_code == 200
    assert different_path.json() == []


@pytest.mark.asyncio
async def test_scrape_strips_boilerplate_and_css_selector_limits_content(
    client: httpx.AsyncClient,
) -> None:
    competitor = await create_competitor(client)
    with respx.mock(assert_all_called=False) as router:
        router.get(PAGE_URL).mock(return_value=httpx.Response(200, text=PAGE_HTML))
        response = await client.post(f"{BASE}/{competitor['id']}/scrape")
    assert response.status_code == 200
    snapshot = await client.get(
        f"{BASE}/{competitor['id']}/snapshots/{response.json()['id']}"
    )
    clean_text = snapshot.json()["clean_text"]
    assert "analytics platform" in clean_text
    assert "Primary navigation boilerplate" not in clean_text
    assert "Footer boilerplate" not in clean_text

    selected = await create_competitor(
        client,
        name="Selected",
        url="https://selected.test/",
        css_selector="#monitored",
    )
    selected_html = (
        "<html><body><div id='monitored'><h1>Tracked section</h1>"
        "<p>Watch this content.</p></div><aside>Untracked section</aside></body></html>"
    )
    with respx.mock(assert_all_called=False) as router:
        router.get("https://selected.test/").mock(
            return_value=httpx.Response(200, text=selected_html)
        )
        selected_response = await client.post(f"{BASE}/{selected['id']}/scrape")
    assert selected_response.status_code == 200
    selected_snapshot = await client.get(
        f"{BASE}/{selected['id']}/snapshots/{selected_response.json()['id']}"
    )
    selected_text = selected_snapshot.json()["clean_text"]
    assert "Watch this content." in selected_text
    assert "Untracked section" not in selected_text


@pytest.mark.asyncio
async def test_scrape_hash_comparison_reports_identical_and_changed_content(
    client: httpx.AsyncClient,
) -> None:
    competitor = await create_competitor(client)
    route_html = [PAGE_HTML, PAGE_HTML, PAGE_HTML.replace("new analytics", "updated analytics")]
    with respx.mock(assert_all_called=False) as router:
        route = router.get(PAGE_URL)
        route.side_effect = [
            httpx.Response(200, text=html)
            for html in route_html
        ]
        first = await client.post(f"{BASE}/{competitor['id']}/scrape")
        same = await client.post(f"{BASE}/{competitor['id']}/scrape")
        changed = await client.post(f"{BASE}/{competitor['id']}/scrape")

    assert first.json()["is_first"] is True
    assert first.json()["content_changed"] is False
    assert same.json()["is_first"] is False
    assert same.json()["content_changed"] is False
    assert changed.json()["content_changed"] is True


@pytest.mark.asyncio
async def test_scrape_error_sets_status_and_returns_bad_gateway(
    client: httpx.AsyncClient,
) -> None:
    competitor = await create_competitor(client)
    with respx.mock(assert_all_called=False) as router:
        router.get(PAGE_URL).mock(return_value=httpx.Response(500, text="Unavailable"))
        response = await client.post(f"{BASE}/{competitor['id']}/scrape")

    assert response.status_code == 502
    assert "HTTP 500" in response.json()["detail"]
    detail = await client.get(f"{BASE}/{competitor['id']}")
    assert detail.json()["status"] == "error"
    assert "HTTP 500" in detail.json()["last_error"]
