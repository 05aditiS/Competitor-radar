import httpx
import pytest
import respx

from app.services import embeddings, ingest

BASE = "/api/v1/competitors"
URL = "https://signals.test/"


@pytest.mark.asyncio
async def test_identical_hash_reuses_embedding_and_creates_no_change(
    client,
    monkeypatch,
) -> None:
    embed_calls: list[list[str]] = []

    def fake_embedder(texts: list[str] | tuple[str, ...]):
        embed_calls.append(list(texts))
        return [[1.0] + [0.0] * (embeddings.VECTOR_SIZE - 1) for _ in texts]

    def unexpected_comparison(*_args):
        raise AssertionError("an identical content hash must skip cosine comparison")

    monkeypatch.setattr(embeddings, "_embedder", fake_embedder)
    monkeypatch.setattr(ingest, "cosine_similarity", unexpected_comparison)
    created = await client.post(BASE, json={"name": "Same", "url": URL})
    competitor_id = created.json()["id"]
    html = "<article><p>The product page is stable and has useful content.</p></article>"

    with respx.mock(assert_all_called=True) as router:
        router.get(URL).mock(
            side_effect=[httpx.Response(200, text=html), httpx.Response(200, text=html)]
        )
        first = await client.post(f"{BASE}/{competitor_id}/scrape")
        second = await client.post(f"{BASE}/{competitor_id}/scrape")

    assert first.json()["change"] is None
    assert second.json()["change"] is None
    assert len(embed_calls) == 1


@pytest.mark.asyncio
async def test_semantic_signal_marks_small_content_change_meaningful(
    client,
    monkeypatch,
) -> None:
    def fake_embedder(texts: list[str] | tuple[str, ...]):
        return [
            (
                [0.0, 1.0] + [0.0] * (embeddings.VECTOR_SIZE - 2)
                if "revised" in text.casefold()
                else [1.0, 0.0] + [0.0] * (embeddings.VECTOR_SIZE - 2)
            )
            for text in texts
        ]

    monkeypatch.setattr(embeddings, "_embedder", fake_embedder)
    created = await client.post(BASE, json={"name": "Semantic", "url": URL})
    competitor_id = created.json()["id"]
    versions = [
        "<article><p>Our established offering is available to every customer.</p></article>",
        "<article><p>Our revised offering is available to every customer.</p></article>",
    ]

    with respx.mock(assert_all_called=True) as router:
        router.get(URL).mock(
            side_effect=[httpx.Response(200, text=html) for html in versions]
        )
        await client.post(f"{BASE}/{competitor_id}/scrape")
        changed = await client.post(f"{BASE}/{competitor_id}/scrape")

    change = changed.json()["change"]
    assert change["is_meaningful"] is True
    assert change["signals"] == ["semantic"]
