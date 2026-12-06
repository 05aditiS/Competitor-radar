from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Integer

from app.core.database import Base


class BusinessProfile(Base):
    __tablename__ = "business_profiles"
    __table_args__ = (CheckConstraint("id = 1", name="ck_business_profiles_singleton_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    product: Mapped[str] = mapped_column(Text, nullable=False, default="")
    customers: Mapped[str] = mapped_column(Text, nullable=False, default="")
    price_point: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    differentiators: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
