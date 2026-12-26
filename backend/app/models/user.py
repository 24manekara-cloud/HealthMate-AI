"""
User model – authentication identity.
"""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    profile: Mapped["UserProfile"] = relationship(  # noqa: F821
        "UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    food_logs: Mapped[list["FoodLog"]] = relationship(  # noqa: F821
        "FoodLog", back_populates="user", cascade="all, delete-orphan"
    )
    meal_plans: Mapped[list["MealPlan"]] = relationship(  # noqa: F821
        "MealPlan", back_populates="user", cascade="all, delete-orphan"
    )
    meal_feedback: Mapped[list["MealFeedback"]] = relationship(  # noqa: F821
        "MealFeedback", back_populates="user", cascade="all, delete-orphan"
    )
    preference_profile: Mapped[Optional["UserPreferenceProfile"]] = relationship(  # noqa: F821
        "UserPreferenceProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    meal_chats: Mapped[list["MealChatConversation"]] = relationship(  # noqa: F821
        "MealChatConversation", back_populates="user", cascade="all, delete-orphan"
    )
