from fastapi import APIRouter, Depends

from app.api.v1.auth import router as auth_router
from app.api.v1.changes import router as changes_router
from app.api.v1.competitors import router as competitors_router
from app.api.v1.intelligence import router as intelligence_router
from app.api.v1.pipeline import router as pipeline_router
from app.api.v1.stats import router as stats_router
from app.core.security import require_api_key

router = APIRouter(dependencies=[Depends(require_api_key)])
router.include_router(auth_router)
router.include_router(competitors_router)
router.include_router(changes_router)
router.include_router(pipeline_router)
router.include_router(stats_router)
router.include_router(intelligence_router)
