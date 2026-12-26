"""
Pydantic schemas for the Goal-Based Food Recommendation Engine.
"""
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class ScoreBreakdown(BaseModel):
    nutrition_suitability: float = Field(..., description="Nutrition alignment score (0-100), weighted 35%")
    meal_match: float = Field(..., description="Match with planned meal (0-100), weighted 25%")
    dietary_compatibility: float = Field(..., description="Dietary and allergen safety (0-100), weighted 20%")
    budget_fit: float = Field(..., description="Budget suitability (0-100), weighted 10%")
    portion_suitability: float = Field(..., description="Portion size alignment (0-100), weighted 10%")


class ScoredDishRecommendation(BaseModel):
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    price: Optional[float] = None
    is_veg: Optional[bool] = None
    description: Optional[str] = None
    rating: Optional[float] = None
    delivery_time: Optional[str] = None
    image_url: Optional[str] = None
    in_stock: bool = True
    portion_size: Optional[str] = None

    # Nutrition & Data Completeness
    nutrition_data_available: bool = False
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    fiber_g: Optional[float] = None
    data_completeness: str = "partial"  # "complete" | "partial" | "minimal"
    data_completeness_pct: int = 50
    provisional: bool = True

    # Scoring & Explanation
    total_score: float = Field(..., description="Combined normalized score (0-100)")
    score_breakdown: ScoreBreakdown
    rank: int = 1
    recommendation_badge: str = "Top Match"
    explanation: str
    warnings: List[str] = []
    swiggy_url: str

    # Nutrition gap context (how well this fills the remaining daily gap)
    nutrition_gap_context: Optional[str] = None


class NutritionGap(BaseModel):
    """Remaining daily nutrition targets after accounting for already-consumed food."""
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    fiber_g: Optional[float] = None
    consumed_calories: float = 0.0
    consumed_protein_g: float = 0.0
    consumed_carbs_g: float = 0.0
    consumed_fat_g: float = 0.0
    consumed_fiber_g: float = 0.0
    daily_target_calories: Optional[float] = None
    daily_target_protein_g: Optional[float] = None
    daily_target_carbs_g: Optional[float] = None
    daily_target_fat_g: Optional[float] = None


class FoodRecommendationRequest(BaseModel):
    address_id: str = Field(..., description="Swiggy delivery address ID")
    meal_id: Optional[int] = Field(None, description="Meal plan item ID if associated with a saved plan")
    meal_name: Optional[str] = Field(None, description="Planned dish name (e.g. Paneer Bhurji)")
    meal_type: Optional[str] = Field("lunch", description="breakfast | lunch | dinner | snack")
    goal: Optional[str] = Field(None, description="lose_weight | gain_muscle | maintain | eat_healthy")
    diet: Optional[str] = Field(None, description="vegetarian | vegan | eggetarian | non-vegetarian")
    budget: Optional[float] = Field(None, description="Maximum budget in INR")

    # Nutrition targets for this meal
    target_calories: Optional[float] = Field(None, description="Target calories for this meal")
    target_protein_g: Optional[float] = Field(None, description="Target protein in grams")
    target_carbs_g: Optional[float] = Field(None, description="Target carbohydrates in grams")
    target_fat_g: Optional[float] = Field(None, description="Target fat in grams")
    target_fiber_g: Optional[float] = Field(None, description="Target fiber in grams")

    # Dietary restrictions
    allergies: Optional[List[str]] = Field(default_factory=list, description="Allergens to exclude (hard filter)")
    disliked_foods: Optional[List[str]] = Field(default_factory=list, description="Foods to avoid")

    # Food log gap mode: compute remaining nutrition from today's food log
    use_food_log_gap: bool = Field(False, description="If True, subtract already-consumed nutrition from targets")
    log_date: Optional[str] = Field(None, description="Date to fetch food logs for (YYYY-MM-DD). Defaults to today.")


class FoodRecommendationResponse(BaseModel):
    meal_id: Optional[int] = None
    meal_name: str
    meal_type: str
    goal: str
    budget: Optional[float] = None
    diet: Optional[str] = None
    target_calories: Optional[float] = None
    target_protein_g: Optional[float] = None
    target_carbs_g: Optional[float] = None
    target_fat_g: Optional[float] = None
    target_fiber_g: Optional[float] = None
    top_recommendations: List[ScoredDishRecommendation] = []
    alternatives: List[ScoredDishRecommendation] = []
    total_candidates_analyzed: int = 0
    excluded_count: int = 0
    general_summary: str
    disclaimer: str
    nutrition_gap: Optional[NutritionGap] = None
