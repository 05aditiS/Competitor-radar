from fastapi import APIRouter

from app.pipeline import run_pipeline

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


@router.post("/run")
async def run_pipeline_now() -> dict[str, int]:
    return await run_pipeline()
