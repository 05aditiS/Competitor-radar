from typing import Literal, TypedDict

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/auth", tags=["auth"])


class AuthConfig(TypedDict):
    auth_mode: Literal["all", "writes"]
    key_required_for_writes: bool


@router.get("/config", response_model=AuthConfig)
async def get_auth_config() -> AuthConfig:
    return {
        "auth_mode": settings.auth_mode,
        "key_required_for_writes": (
            settings.auth_mode == "writes" or bool(settings.api_key)
        ),
    }
