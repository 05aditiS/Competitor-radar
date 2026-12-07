import secrets

from fastapi import HTTPException, Request, status

from app.core.config import settings


async def require_api_key(request: Request) -> None:
    if settings.auth_mode == "writes" and request.method == "GET":
        return
    if not settings.api_key:
        if settings.auth_mode == "writes":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Writes are disabled until API_KEY is configured",
            )
        return
    supplied = request.headers.get("X-API-Key", "")
    if not secrets.compare_digest(supplied, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
