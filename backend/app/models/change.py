from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Text, func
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
    structured_diff: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    added_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    removed_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    competitor: Mapped[Competitor] = relationship(back_populates="changes")
