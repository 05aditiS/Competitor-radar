import asyncio
import re
from functools import lru_cache

from app.core.config import settings
from app.models.change import ChangeCategory
from app.services.embeddings import cosine_similarity, embed, embed_async

_EXAMPLES: dict[ChangeCategory, tuple[str, ...]] = {
    ChangeCategory.PRICING: (
        "The subscription price for this plan has changed.",
        "A new monthly fee and annual billing option are available.",
        "The company adjusted its pricing tiers and product costs.",
        "Customers can now purchase this service at a lower price.",
    ),
    ChangeCategory.PRODUCT: (
        "The product now includes a new feature and improved functionality.",
        "A new integration and analytics capability has launched.",
        "The company released an update to its software platform.",
        "Customers can now use a redesigned product workflow.",
    ),
    ChangeCategory.HIRING: (
        "The company is hiring and has posted a new job opening.",
        "A new engineering role is available on the careers page.",
        "The team is recruiting employees for several open positions.",
        "Applicants can apply for the advertised product manager position.",
    ),
    ChangeCategory.MESSAGING: (
        "The company changed its brand message and marketing copy.",
        "The homepage now describes a different customer value proposition.",
        "A new campaign and tagline communicate the company's benefits.",
        "The website updated its positioning and promotional language.",
    ),
    ChangeCategory.LEADERSHIP: (
        "The company announced a new chief executive and leadership change.",
        "A new executive has joined the senior management team.",
        "The board named a new president and company director.",
        "A founder stepped down from a leadership role.",
    ),
}
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


def _units(text: str) -> list[str]:
    units: list[str] = []
    for line in text.splitlines():
        units.extend(sentence.strip() for sentence in _SENTENCE_BOUNDARY.split(line) if sentence.strip())
    return units


def changed_text(old: str, new: str) -> str:
    old_units = {" ".join(unit.split()).casefold() for unit in _units(old)}
    return "\n".join(
        unit
        for unit in _units(new)
        if " ".join(unit.split()).casefold() not in old_units
    )


@lru_cache(maxsize=1)
def _centroids() -> dict[ChangeCategory, list[float]]:
    centroids: dict[ChangeCategory, list[float]] = {}
    for category, examples in _EXAMPLES.items():
        vectors = [embed(example) for example in examples]
        average = [
            sum(vector[index] for vector in vectors) / len(vectors)
            for index in range(len(vectors[0]))
        ]
        norm = sum(value * value for value in average) ** 0.5
        centroids[category] = (
            [value / norm for value in average] if norm else average
        )
    return centroids


def clear_centroid_cache() -> None:
    _centroids.cache_clear()


async def classify_change(
    text: str,
    structured_diff: dict[str, object] | None = None,
) -> tuple[ChangeCategory, float]:
    prices = (structured_diff or {}).get("prices", {})
    if isinstance(prices, dict) and any(prices.get(key) for key in ("changed", "added", "removed")):
        return ChangeCategory.PRICING, 1.0
    if not text.strip():
        return ChangeCategory.OTHER, 0.0

    vector = await embed_async(text)
    centroids = await asyncio.to_thread(_centroids)
    similarities = {
        category: cosine_similarity(vector, centroid)
        for category, centroid in centroids.items()
    }
    category = max(similarities, key=lambda candidate: similarities[candidate])
    confidence = similarities[category]
    if confidence < settings.classifier_min_confidence:
        return ChangeCategory.OTHER, confidence
    return category, confidence
