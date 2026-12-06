import json
from functools import lru_cache
from typing import Protocol

import structlog
from ollama import AsyncClient
from pydantic import ValidationError

from app.core.config import settings
from app.models.change import Change, ChangeCategory
from app.models.competitor import Competitor
from app.models.profile import BusinessProfile
from app.schemas.intelligence import ChangeAssessment, ThesisAssessment
from app.services.structured import format_diff

logger = structlog.get_logger(__name__)


class LLMClient(Protocol):
    async def chat_json(self, system: str, user: str, schema: dict[str, object]) -> dict[str, object]:
        ...


class OllamaLLMClient:
    def __init__(self) -> None:
        self._client = AsyncClient(host=settings.ollama_host, timeout=settings.llm_timeout_seconds)

    async def chat_json(
        self, system: str, user: str, schema: dict[str, object]
    ) -> dict[str, object]:
        response = await self._client.chat(
            model=settings.llm_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            format=schema,
            options={"temperature": settings.llm_temperature},
        )
        content = response.message.content
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("Ollama response must be a JSON object")
        return parsed

    async def close(self) -> None:
        await self._client.close()


@lru_cache(maxsize=1)
def get_llm_client() -> LLMClient:
    return OllamaLLMClient()


async def close_llm_client() -> None:
    if get_llm_client.cache_info().currsize:
        client = get_llm_client()
        if isinstance(client, OllamaLLMClient):
            await client.close()
        get_llm_client.cache_clear()


def profile_is_empty(profile: BusinessProfile) -> bool:
    return not any(
        value.strip()
        for value in (
            profile.company_name,
            profile.product,
            profile.customers,
            profile.price_point,
            profile.differentiators,
        )
    )


def _profile_prompt(profile: BusinessProfile) -> str:
    return (
        f"Company: {profile.company_name}\n"
        f"Product: {profile.product}\n"
        f"Customers: {profile.customers}\n"
        f"Price point: {profile.price_point}\n"
        f"Differentiators: {profile.differentiators}"
    )


_SCORING_SYSTEM = (
    "You are a competitor-intelligence analyst. Return only data matching the supplied JSON schema. "
    "First compare the user's product and customers with the competitor change; score only after "
    "assessing that fit. Score impact relative to the user's business: 1-2 when it is irrelevant "
    "or targets different customers and solves a different problem, 3-4 for a weak connection, "
    "5-6 when worth watching, 7-8 when it directly affects the same customers or pricing, and "
    "9-10 only for an urgent competitive threat to the same market. A sophisticated or AI-powered "
    "feature is not inherently relevant. Calibration example: AI invoice matching for accounting "
    "teams is a 7-8 for accounting software selling to finance teams, but 1-2 for pet-food delivery "
    "sold to pet owners. Changes unrelated to the user's product must score low. Do not invent facts."
)


async def score_change(
    profile: BusinessProfile,
    competitor: Competitor,
    change: Change,
    llm_client: LLMClient | None = None,
) -> ChangeAssessment:
    client = llm_client or get_llm_client()
    empty_profile = profile_is_empty(profile)
    user = (
        f"Business profile:\n{_profile_prompt(profile)}\n\n"
        f"Competitor: {competitor.name}\nURL: {competitor.url}\n"
        f"Detector category: {(change.detector_category or change.category or ChangeCategory.OTHER).value}\n"
        f"Formatted price diff:\n{chr(10).join(format_diff(change.structured_diff))}\n"
        f"Signals: {', '.join(change.signals)}\n"
        f"Added text:\n{change.added_text[:2500]}\n"
        f"Removed text:\n{change.removed_text[:2500]}\n"
        "Compare target customers and product/problem overlap before scoring. Name the specific "
        "plan, price, feature, or role in the summary when the evidence supports it. The summary "
        "must be 1-2 complete sentences."
    )
    schema = ChangeAssessment.model_json_schema()
    retry_guidance = ""
    for attempt in range(2):
        try:
            data = await client.chat_json(_SCORING_SYSTEM, user + retry_guidance, schema)
            score = data.get("impact_score")
            if isinstance(score, int) and not isinstance(score, bool):
                data["impact_score"] = min(10, max(1, score))
            justification = data.get("impact_justification")
            if (
                empty_profile
                and isinstance(justification, str)
                and "no business profile set" not in justification.casefold()
            ):
                data["impact_justification"] = (
                    f"{justification.rstrip()} No business profile set."
                )
            assessment = ChangeAssessment.model_validate(data)
            return assessment
        except (json.JSONDecodeError, ValidationError, ValueError) as error:
            if attempt == 1:
                raise ValueError(f"Ollama returned an invalid change assessment: {error}") from error
            logger.warning("llm_invalid_assessment_retry", error=str(error))
            retry_guidance = (
                "\n\nYour prior response failed validation: "
                f"{error}. Correct this and return one valid JSON object matching the schema."
            )
    raise RuntimeError("Change assessment retry loop exited unexpectedly")


_THESIS_SYSTEM = (
    "You are a competitor-intelligence strategist. Return only data matching the supplied JSON schema. "
    "Connect the changes into one coherent strategy, not a list. Do not invent facts."
)


async def write_thesis(
    profile: BusinessProfile,
    competitor: Competitor,
    changes: list[Change],
    llm_client: LLMClient | None = None,
) -> ThesisAssessment:
    if len(changes) < 2:
        raise ValueError("A competitor thesis requires at least two enriched changes")
    client = llm_client or get_llm_client()
    changes_text = "\n".join(
        f"- {change.detected_at.isoformat()} | "
        f"{(change.category or ChangeCategory.OTHER).value} | "
        f"impact {change.impact_score}/10 | {change.summary}"
        for change in changes
    )
    user = (
        f"Business profile:\n{_profile_prompt(profile)}\n\n"
        f"Competitor: {competitor.name}\nURL: {competitor.url}\n"
        f"Enriched changes, oldest to newest:\n{changes_text}"
    )
    schema = ThesisAssessment.model_json_schema()
    retry_guidance = ""
    for attempt in range(2):
        try:
            result = await client.chat_json(
                _THESIS_SYSTEM, user + retry_guidance, schema
            )
            assessment = ThesisAssessment.model_validate(result)
            word_count = len(assessment.headline.split())
            if not 3 <= word_count <= 7:
                raise ValueError("Thesis headline must contain 3 to 7 words")
            return assessment
        except (json.JSONDecodeError, ValidationError, ValueError) as error:
            if attempt == 1:
                raise ValueError(f"Ollama returned an invalid competitor thesis: {error}") from error
            logger.warning("llm_invalid_thesis_retry", error=str(error))
            retry_guidance = (
                "\n\nYour prior response failed validation: "
                f"{error}. Correct this and return one valid JSON object matching the schema."
            )
    raise RuntimeError("Thesis retry loop exited unexpectedly")


async def check_ollama() -> tuple[bool, bool]:
    client = AsyncClient(host=settings.ollama_host, timeout=settings.llm_timeout_seconds)
    try:
        response = await client.list()
    except Exception as error:
        logger.warning("ollama_status_check_failed", error=str(error))
        return False, False
    finally:
        await client.close()
    models = response.models if hasattr(response, "models") else response.get("models", [])
    available = any(
        (
            getattr(model, "model", None)
            or getattr(model, "name", None)
            or (model.get("name", "") if isinstance(model, dict) else "")
        ).split(":")[0]
        == settings.llm_model.split(":")[0]
        for model in models
    )
    return True, available
