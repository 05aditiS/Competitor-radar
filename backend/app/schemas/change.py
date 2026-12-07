import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.change import ChangeCategory, CRMStatus, LLMStatus


class ChangeFeedItem(BaseModel):
    id: uuid.UUID
    competitor_id: uuid.UUID
    competitor_name: str
    detected_at: datetime
    similarity: float
    is_meaningful: bool
    signals: list[str]
    category: ChangeCategory | None
    structured_diff: dict[str, Any] | None
    formatted_diff_lines: list[str]
    is_read: bool
    impact_score: int | None
    summary: str | None
    recommended_action: str | None
    llm_status: LLMStatus


class ChangeDetail(ChangeFeedItem):
    from_snapshot_id: uuid.UUID
    to_snapshot_id: uuid.UUID
    added_text: str
    removed_text: str
    impact_justification: str | None
    detector_category: ChangeCategory | None
    llm_error: str | None
    llm_attempts: int
    llm_model: str | None
    enriched_at: datetime | None
    crm_status: CRMStatus


class ChangeReadStatus(BaseModel):
    id: uuid.UUID
    is_read: bool
