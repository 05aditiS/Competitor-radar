import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SnapshotSummary(BaseModel):
    id: uuid.UUID
    scraped_at: datetime
    char_count: int
    content_hash: str
    http_status: int

    model_config = ConfigDict(from_attributes=True)


class SnapshotRead(SnapshotSummary):
    clean_text: str
