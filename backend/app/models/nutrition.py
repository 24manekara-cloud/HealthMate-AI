"""
DailyNutritionSummary model – aggregated daily totals for progress tracking.
"""
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DailyNutritionSummary(Base):
    """
    Computed daily totals derived from food_logs.
    Refreshed on every food log create/update/delete.
    """
    __tablename__ = "daily_nutrition_summaries"
    __table_args__ = (
        UniqueConstraint("user_id", "log_date", name="uq_user_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    log_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    total_calories: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    total_protein_g: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    total_carbs_g: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    total_fat_g: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    total_fiber_g: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    total_sugar_g: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    total_sodium_mg: Mapped[Optional[float]] = mapped_column(Float, default=0.0)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user: Mapped["User"] = relationship("User")  # noqa: F821
