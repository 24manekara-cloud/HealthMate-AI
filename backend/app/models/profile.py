"""
UserProfile model – personal details, dietary preferences, and health goals.
"""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)

    # Personal
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    age: Mapped[Optional[int]] = mapped_column(Integer)
    gender: Mapped[Optional[str]] = mapped_column(String(20))   # male|female|other
    height_cm: Mapped[Optional[float]] = mapped_column(Float)
    weight_kg: Mapped[Optional[float]] = mapped_column(Float)

    # Health goals
    goal: Mapped[Optional[str]] = mapped_column(String(50))     # lose_weight|gain_muscle|maintain|eat_healthy
    activity_level: Mapped[Optional[str]] = mapped_column(String(30))  # sedentary|light|moderate|active|very_active
    target_calories: Mapped[Optional[int]] = mapped_column(Integer)

    # Dietary preferences & restrictions (stored as JSON arrays)
    dietary_preferences: Mapped[Optional[list]] = mapped_column(JSON, default=list)  # ["vegan","gluten_free",...]
    allergies: Mapped[Optional[list]] = mapped_column(JSON, default=list)            # ["peanuts","dairy",...]
    disliked_foods: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    # Macro targets (grams/day)
    target_protein_g: Mapped[Optional[float]] = mapped_column(Float)
    target_carbs_g: Mapped[Optional[float]] = mapped_column(Float)
    target_fat_g: Mapped[Optional[float]] = mapped_column(Float)
    target_fiber_g: Mapped[Optional[float]] = mapped_column(Float)

    # Country & Regional Food Culture (Phase 1: Never infer from language alone)
    country: Mapped[Optional[str]] = mapped_column(String(100))
    region: Mapped[Optional[str]] = mapped_column(String(100))
    preferred_cuisines: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    # Ingredients & Culinary Preferences
    favorite_ingredients: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    cultural_restrictions: Mapped[Optional[list]] = mapped_column(JSON, default=list)  # ["halal", "jain", "kosher", "no_beef", "no_pork"]
    spice_level: Mapped[Optional[str]] = mapped_column(String(30), default="medium")  # mild | medium | spicy

    # Practical Preferences
    budget_per_day: Mapped[Optional[float]] = mapped_column(Float)
    cooking_time_preference: Mapped[Optional[str]] = mapped_column(String(30))  # quick_15 | medium_30 | elaborate_60
    food_source_preference: Mapped[Optional[str]] = mapped_column(String(30))   # home_cooked | restaurant | mixed

    notes: Mapped[Optional[str]] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationship
    user: Mapped["User"] = relationship("User", back_populates="profile")  # noqa: F821
