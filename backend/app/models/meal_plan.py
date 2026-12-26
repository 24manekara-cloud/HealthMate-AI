"""
MealPlan and MealPlanItem models – AI-generated personalized plans,
with feedback tracking, recipe fingerprints, and preference profiles.
"""
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class MealPlan(Base):
    __tablename__ = "meal_plans"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    plan_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # Aggregate nutrition targets for this plan
    total_calories: Mapped[Optional[float]] = mapped_column(Float)
    total_protein_g: Mapped[Optional[float]] = mapped_column(Float)
    total_carbs_g: Mapped[Optional[float]] = mapped_column(Float)
    total_fat_g: Mapped[Optional[float]] = mapped_column(Float)
    total_fiber_g: Mapped[Optional[float]] = mapped_column(Float)

    # RAG Grounding & Target Comparison metadata
    target_comparison: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    rag_sources_used: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    # AI rationale / explanation
    ai_explanation: Mapped[Optional[str]] = mapped_column(Text)

    # LangGraph run metadata
    langgraph_run_id: Mapped[Optional[str]] = mapped_column(String(100))
    generation_latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # User lifecycle & feedback status: "generated", "viewed", "saved", "consumed", "rejected"
    status: Mapped[str] = mapped_column(String(30), default="generated")
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)

    is_active: Mapped[bool] = mapped_column(default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="meal_plans")  # noqa: F821
    items: Mapped[list["MealPlanItem"]] = relationship(
        "MealPlanItem", back_populates="meal_plan", cascade="all, delete-orphan"
    )
    feedback: Mapped[list["MealFeedback"]] = relationship(
        "MealFeedback", back_populates="meal_plan", cascade="all, delete-orphan"
    )
    chat_conversations: Mapped[list["MealChatConversation"]] = relationship(
        "MealChatConversation", back_populates="meal_plan", cascade="all, delete-orphan"
    )


class MealPlanItem(Base):
    __tablename__ = "meal_plan_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    meal_plan_id: Mapped[int] = mapped_column(ForeignKey("meal_plans.id", ondelete="CASCADE"), index=True)

    meal_type: Mapped[str] = mapped_column(String(30))   # breakfast|lunch|dinner|snack
    food_name: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(30), default="grams")

    calories: Mapped[Optional[float]] = mapped_column(Float)
    protein_g: Mapped[Optional[float]] = mapped_column(Float)
    carbs_g: Mapped[Optional[float]] = mapped_column(Float)
    fat_g: Mapped[Optional[float]] = mapped_column(Float)
    fiber_g: Mapped[Optional[float]] = mapped_column(Float)

    # Detailed Ingredients with portion weights (Phase 3 & 4)
    ingredients_list: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    # RAG Provenance, Citations & Data Confidence (Phase 2 & 7)
    source_citation: Mapped[Optional[str]] = mapped_column(String(255))
    source_url: Mapped[Optional[str]] = mapped_column(String(500))
    confidence_level: Mapped[str] = mapped_column(String(50), default="standard_reference")  # verified_lab | standard_reference | estimated
    nutrition_verified: Mapped[bool] = mapped_column(Boolean, default=True)

    # Additional classification for personalization & diversity
    cuisine: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    primary_protein: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    cooking_method: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    prep_time_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fingerprint: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)

    # Possible substitutions provided by AI
    substitutions: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    # Recipe presentation
    instructions: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    serving_size: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    image_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    image_attribution: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    recipe_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)

    # AI reasoning for this specific item
    rationale: Mapped[Optional[str]] = mapped_column(Text)

    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    # Relationship
    meal_plan: Mapped["MealPlan"] = relationship("MealPlan", back_populates="items")
    chat_conversations: Mapped[list["MealChatConversation"]] = relationship(
        "MealChatConversation", back_populates="meal_item"
    )


class MealFeedback(Base):
    __tablename__ = "meal_feedback"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    meal_plan_id: Mapped[int] = mapped_column(ForeignKey("meal_plans.id", ondelete="CASCADE"), index=True)

    # "like", "dislike", "favorite", "consumed", "rejected", "skipped"
    feedback_type: Mapped[str] = mapped_column(String(30), nullable=False)
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-5
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="meal_feedback")  # noqa: F821
    meal_plan: Mapped["MealPlan"] = relationship("MealPlan", back_populates="feedback")


class UserPreferenceProfile(Base):
    __tablename__ = "user_preference_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)

    preferred_cuisines: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    disliked_ingredients: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    preferred_proteins: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    preferred_cooking_methods: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    avg_prep_time_preference: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    diversity_score: Mapped[float] = mapped_column(Float, default=0.5)

    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationship
    user: Mapped["User"] = relationship("User", back_populates="preference_profile")  # noqa: F821


class RecipeCache(Base):
    """Reusable recipe + nutrition cache so generation and chat skip repeated lookups."""
    __tablename__ = "recipe_cache"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    cache_key: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    recipe_id: Mapped[Optional[str]] = mapped_column(String(80), index=True)
    meal_type: Mapped[Optional[str]] = mapped_column(String(30), index=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(500))
    recipe_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class MealChatConversation(Base):
    """One conversation thread scoped to a single meal item and authenticated user."""
    __tablename__ = "meal_chat_conversations"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    meal_plan_id: Mapped[int] = mapped_column(ForeignKey("meal_plans.id", ondelete="CASCADE"), index=True)
    meal_item_id: Mapped[int] = mapped_column(ForeignKey("meal_plan_items.id", ondelete="CASCADE"), index=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user: Mapped["User"] = relationship("User", back_populates="meal_chats")  # noqa: F821
    meal_plan: Mapped["MealPlan"] = relationship("MealPlan", back_populates="chat_conversations")
    meal_item: Mapped["MealPlanItem"] = relationship("MealPlanItem", back_populates="chat_conversations")
    messages: Mapped[list["MealChatMessage"]] = relationship(
        "MealChatMessage", back_populates="conversation", cascade="all, delete-orphan"
    )


class MealChatMessage(Base):
    __tablename__ = "meal_chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("meal_chat_conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # user | assistant | system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    conversation: Mapped["MealChatConversation"] = relationship(
        "MealChatConversation", back_populates="messages"
    )
