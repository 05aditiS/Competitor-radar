from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.core.database import Base


class ChangeCategory(str, enum.Enum):
    PRICING = "pricing"
    PRODUCT = "product"
    HIRING = "hiring"
    MESSAGING = "messaging"
    LEADERSHIP = "leadership"
    OTHER = "other"


class LLMStatus(str, enum.Enum):
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"


class CRMStatus(str, enum.Enum):
    PENDING = "pending"
    SYNCED = "synced"
    FAILED = "failed"
    SKIPPED = "skipped"


class Change(Base):
    __tablename__ = "changes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    competitor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("competitors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_snapshot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("page_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    to_snapshot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("page_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    similarity: Mapped[float] = mapped_column(Float, nullable=False)
    is_meaningful: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    signals: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    category: Mapped[ChangeCategory | None] = mapped_column(
        Enum(
            ChangeCategory,
            name="change_category",
            values_callable=lambda members: [member.value for member in members],
        ),
        nullable=True,
    )
    detector_category: Mapped[ChangeCategory | None] = mapped_column(
        Enum(
            ChangeCategory,
            name="change_category",
            values_callable=lambda members: [member.value for member in members],
        ),
        nullable=True,
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    impact_score: Mapped[int | None] = mapped_column(nullable=True)
    impact_justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommended_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_status: Mapped[LLMStatus] = mapped_column(
        Enum(
            LLMStatus,
            name="llm_status",
            values_callable=lambda members: [member.value for member in members],
        ),
        nullable=False,
        default=LLMStatus.PENDING,
        server_default=LLMStatus.PENDING.value,
        index=True,
    )
    llm_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_attempts: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    llm_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    enriched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    crm_status: Mapped[CRMStatus] = mapped_column(
        Enum(
            CRMStatus,
            name="crm_status",
            values_callable=lambda members: [member.value for member in members],
        ),
        nullable=False,
        default=CRMStatus.PENDING,
        server_default=CRMStatus.PENDING.value,
        index=True,
    )
    crm_page_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    crm_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    crm_attempts: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    crm_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    structured_diff: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    added_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    removed_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    competitor: Mapped[Competitor] = relationship(back_populates="changes")
