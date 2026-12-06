from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.change import Change
    from app.models.page_snapshot import PageSnapshot


class CompetitorStatus(str, enum.Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    ERROR = "error"


class Competitor(Base):
    __tablename__ = "competitors"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False, unique=True)
    css_selector: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[CompetitorStatus] = mapped_column(
        Enum(
            CompetitorStatus,
            name="competitor_status",
            values_callable=lambda members: [member.value for member in members],
        ),
        nullable=False,
        default=CompetitorStatus.ACTIVE,
        server_default=CompetitorStatus.ACTIVE.value,
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    snapshots: Mapped[list[PageSnapshot]] = relationship(
        back_populates="competitor",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PageSnapshot.scraped_at.desc()",
    )
    changes: Mapped[list[Change]] = relationship(
        back_populates="competitor",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Change.detected_at.desc()",
    )
