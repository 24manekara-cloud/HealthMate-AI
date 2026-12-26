"""
Pydantic schemas for FoodLog entries.
"""
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class FoodLogCreate(BaseModel):
    food_name: str
    brand: Optional[str] = None
    meal_type: str                 # breakfast|lunch|dinner|snack
    quantity: float
    unit: str = "grams"
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    fiber_g: Optional[float] = None
    sugar_g: Optional[float] = None
    sodium_mg: Optional[float] = None
    logged_date: date


class FoodLogUpdate(BaseModel):
    food_name: Optional[str] = None
    meal_type: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    fiber_g: Optional[float] = None
    sugar_g: Optional[float] = None
    sodium_mg: Optional[float] = None
    logged_date: Optional[date] = None


class FoodLogRead(FoodLogCreate):
    id: int
    user_id: int
    logged_at: datetime

    model_config = {"from_attributes": True}
