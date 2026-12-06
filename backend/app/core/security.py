import secrets

from fastapi import HTTPException, Request, status

from app.core.config import settings


async def require_api_key(request: Request) -> None:
    if not settings.api_key:
        return
    supplied = request.headers.get("X-API-Key", "")
    if not secrets.compare_digest(supplied, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
