"""
Pydantic schemas for UserProfile.
"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class ProfileCreate(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    goal: Optional[str] = None
    activity_level: Optional[str] = None
    target_calories: Optional[int] = None
    dietary_preferences: Optional[List[str]] = []
    allergies: Optional[List[str]] = []
    disliked_foods: Optional[List[str]] = []
    target_protein_g: Optional[float] = None
    target_carbs_g: Optional[float] = None
    target_fat_g: Optional[float] = None
    target_fiber_g: Optional[float] = None

    # Country & Regional Culture (Phase 1)
    country: Optional[str] = None
    region: Optional[str] = None
    preferred_cuisines: Optional[List[str]] = []

    # Ingredients & Culinary Preferences
    favorite_ingredients: Optional[List[str]] = []
    cultural_restrictions: Optional[List[str]] = []
    spice_level: Optional[str] = "medium"

    # Practical Preferences
    budget_per_day: Optional[float] = None
    cooking_time_preference: Optional[str] = None
    food_source_preference: Optional[str] = "home_cooked"

    notes: Optional[str] = None


class ProfileUpdate(ProfileCreate):
    pass


class ProfileRead(ProfileCreate):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
