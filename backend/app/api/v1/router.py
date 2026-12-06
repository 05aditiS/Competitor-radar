from fastapi import APIRouter

from app.api.v1.competitors import router as competitors_router

router = APIRouter()
router.include_router(competitors_router)
