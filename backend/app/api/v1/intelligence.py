import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_session
from app.models.change import Change, LLMStatus
from app.models.competitor import Competitor
from app.models.profile import BusinessProfile
from app.models.thesis import CompetitorThesis
from app.schemas.intelligence import (
    ChangeEnrichmentRead,
    CompetitorThesisRead,
    LLMStatusRead,
)
from app.schemas.profile import BusinessProfileRead, BusinessProfileUpdate
from app.services.enrich import PROFILE_ID, enrich_one, get_business_profile
from app.services.llm import check_ollama
from app.services.thesis import generate_thesis
from app.services.crm import crm_status as get_crm_status, crm_sync_pending
from app.services.digest import build_digest, send_digest

router = APIRouter(tags=["business profile", "intelligence"])


@router.get("/crm/status")
async def crm_status_endpoint(
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    return await get_crm_status(session)


@router.post("/crm/sync")
async def crm_sync_endpoint(
    session: AsyncSession = Depends(get_session),
) -> dict[str, int]:
    return await crm_sync_pending(session)


@router.get("/digest/preview", response_class=HTMLResponse)
async def digest_preview(
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    digest = await build_digest(session)
    return HTMLResponse(content=str(digest["html"]))


@router.post("/digest/send")
async def digest_send(
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    return await send_digest(session)


@router.get("/profile", response_model=BusinessProfileRead)
async def get_profile(session: AsyncSession = Depends(get_session)) -> BusinessProfileRead:
    profile = await get_business_profile(session)
    return BusinessProfileRead.model_validate(profile)


@router.put("/profile", response_model=BusinessProfileRead)
async def update_profile(
    payload: BusinessProfileUpdate,
    session: AsyncSession = Depends(get_session),
) -> BusinessProfile:
    profile = await session.get(BusinessProfile, PROFILE_ID)
    if profile is None:
        profile = BusinessProfile(id=PROFILE_ID, **payload.model_dump())
        session.add(profile)
    else:
        for field, value in payload.model_dump().items():
            setattr(profile, field, value)
    await session.commit()
    await session.refresh(profile)
    return profile


@router.get("/llm/status", response_model=LLMStatusRead)
async def llm_status() -> LLMStatusRead:
    reachable, model_available = await check_ollama()
    return LLMStatusRead(
        enabled=settings.llm_enabled,
        host=settings.ollama_host,
        model=settings.llm_model,
        reachable=reachable,
        model_available=model_available,
    )


def _require_llm_enabled() -> None:
    if not settings.llm_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local LLM scoring is disabled",
        )


async def _require_ollama() -> None:
    reachable, model_available = await check_ollama()
    if not reachable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ollama is unreachable; start Ollama and try again",
        )
    if not model_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Ollama model '{settings.llm_model}' is not available",
        )


@router.post("/changes/{change_id}/enrich", response_model=ChangeEnrichmentRead)
async def enrich_change_now(
    change_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> ChangeEnrichmentRead:
    _require_llm_enabled()
    change = await session.get(Change, change_id)
    if change is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Change not found")
    if not change.is_meaningful:
        change.llm_status = LLMStatus.SKIPPED
        await session.commit()
        return ChangeEnrichmentRead.model_validate(change)
    await _require_ollama()
    competitor = await session.get(Competitor, change.competitor_id)
    if competitor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Competitor not found")
    succeeded = await enrich_one(
        session,
        change,
        competitor,
        await get_business_profile(session),
    )
    await session.commit()
    if not succeeded:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Ollama could not produce a valid change assessment",
        )
    return ChangeEnrichmentRead.model_validate(change)


@router.get(
    "/competitors/{competitor_id}/thesis",
    response_model=CompetitorThesisRead,
)
async def get_thesis(
    competitor_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> CompetitorThesis:
    if await session.get(Competitor, competitor_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Competitor not found")
    thesis = await session.get(CompetitorThesis, competitor_id)
    if thesis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not enough changes yet")
    return thesis


@router.post(
    "/competitors/{competitor_id}/thesis/refresh",
    response_model=CompetitorThesisRead,
)
async def refresh_thesis(
    competitor_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> CompetitorThesis:
    _require_llm_enabled()
    competitor = await session.get(Competitor, competitor_id)
    if competitor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Competitor not found")
    await _require_ollama()
    thesis = await generate_thesis(session, competitor_id, force=True)
    if thesis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not enough changes yet")
    return thesis
