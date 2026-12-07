import uuid
from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field

from app.models.competitor import CompetitorStatus


class CompetitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    url: AnyHttpUrl
    css_selector: str | None = Field(default=None, min_length=1, max_length=512)


class CompetitorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    url: AnyHttpUrl | None = None
    css_selector: str | None = Field(default=None, min_length=1, max_length=512)
    status: CompetitorStatus | None = None


class CompetitorRead(BaseModel):
    id: uuid.UUID
    name: str
    url: str
    css_selector: str | None
    status: CompetitorStatus
    last_checked_at: datetime | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CompetitorListItem(CompetitorRead):
    snapshot_count: int
    change_count: int
