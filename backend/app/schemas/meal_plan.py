"""
Pydantic schemas for MealPlan, MealPlanItem, MealFeedback, and UserPreferenceProfile.
"""
from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class MealPlanItemRead(BaseModel):
    id: int
    meal_type: str
    food_name: str
    quantity: float
    unit: str
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    fiber_g: Optional[float] = None
    ingredients_list: Optional[list] = []
    source_citation: Optional[str] = None
    source_url: Optional[str] = None
    confidence_level: Optional[str] = "standard_reference"
    nutrition_verified: bool = True
    cuisine: Optional[str] = None
    primary_protein: Optional[str] = None
    cooking_method: Optional[str] = None
    prep_time_minutes: Optional[int] = None
    fingerprint: Optional[str] = None
    substitutions: Optional[list] = []
    instructions: Optional[list] = []
    serving_size: Optional[str] = None
    image_url: Optional[str] = None
    image_attribution: Optional[str] = None
    recipe_id: Optional[str] = None
    rationale: Optional[str] = None
    sort_order: int

    model_config = {"from_attributes": True}


class MealPlanRead(BaseModel):
    id: int
    user_id: int
    title: str
    description: Optional[str] = None
    plan_date: date
    total_calories: Optional[float] = None
    total_protein_g: Optional[float] = None
    total_carbs_g: Optional[float] = None
    total_fat_g: Optional[float] = None
    total_fiber_g: Optional[float] = None
    target_comparison: Optional[dict] = None
    rag_sources_used: Optional[list] = []
    ai_explanation: Optional[str] = None
    langgraph_run_id: Optional[str] = None
    generation_latency_ms: Optional[int] = None
    status: str = "generated"
    rating: Optional[int] = None
    is_favorite: bool = False
    is_active: bool
    created_at: datetime
    items: List[MealPlanItemRead] = []

    model_config = {"from_attributes": True}


class MealPlanGenerateRequest(BaseModel):
    """Request body for AI meal plan generation."""
    plan_date: date
    override_calories: Optional[int] = None
    special_instructions: Optional[str] = None
    cooldown_days: Optional[int] = Field(default=7, ge=1, le=30, description="Cooldown window for repeating meals")
    candidate_count: Optional[int] = Field(default=3, ge=1, le=5, description="Number of internal candidates to evaluate")
    novelty_weight: Optional[float] = Field(default=0.20, ge=0.0, le=1.0, description="Weight given to novelty in ranking")

    # Explicit user culture and food context (Phase 1: Never infer nationality from language alone)
    country: Optional[str] = None
    region: Optional[str] = None
    preferred_cuisines: Optional[List[str]] = None
    spice_level: Optional[str] = None
    cultural_restrictions: Optional[List[str]] = None
    budget: Optional[float] = None
    food_source_preference: Optional[str] = None
    include_snacks: Optional[bool] = True


class MealPlanItemSwapRequest(BaseModel):
    """Request body for swapping an item in a meal plan."""
    new_food_name: str
    new_quantity: float
    new_unit: str = "grams"
    new_calories: float
    new_protein_g: Optional[float] = 0.0
    new_carbs_g: Optional[float] = 0.0
    new_fat_g: Optional[float] = 0.0
    new_rationale: Optional[str] = None


class MealPlanFeedbackRequest(BaseModel):
    """Submit feedback on a meal plan or specific meal recommendation."""
    feedback_type: str = Field(..., description="'like', 'dislike', 'favorite', 'consumed', 'rejected', 'skipped'")
    rating: Optional[int] = Field(None, ge=1, le=5, description="1 to 5 star rating")
    comment: Optional[str] = None


class MealFeedbackRead(BaseModel):
    id: int
    user_id: int
    meal_plan_id: int
    feedback_type: str
    rating: Optional[int] = None
    comment: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class UserPreferenceProfileRead(BaseModel):
    preferred_cuisines: Optional[Dict[str, float]] = {}
    disliked_ingredients: Optional[List[str]] = []
    preferred_proteins: Optional[Dict[str, float]] = {}
    preferred_cooking_methods: Optional[Dict[str, float]] = {}
    avg_prep_time_preference: Optional[int] = None
    diversity_score: float = 0.5
    last_updated: Optional[datetime] = None

    model_config = {"from_attributes": True}


class WhatIfSimulatorRequest(BaseModel):
    """Simulate nutritional impact of swapping a food."""
    original_food: str
    substitute_food: str
    quantity: float
    unit: str = "grams"


class WhatIfSimulatorResponse(BaseModel):
    original_nutrition: dict
    substitute_nutrition: dict
    delta: dict
    ai_commentary: str


class MealChatMessageRead(BaseModel):
    id: int
    role: str
    content: str
    extra_data: Optional[dict] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class MealChatHistoryRead(BaseModel):
    conversation_id: int
    meal_plan_id: int
    meal_item_id: int
    meal_name: str
    messages: List[MealChatMessageRead] = []


class MealChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    confirm_replacement: bool = False


class MealReplacementProposal(BaseModel):
    recipe_id: Optional[str] = None
    food_name: str
    meal_type: str
    quantity: float = 1
    unit: str = "grams"
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    fiber_g: Optional[float] = None
    ingredients_list: Optional[list] = []
    instructions: Optional[list] = []
    serving_size: Optional[str] = None
    image_url: Optional[str] = None
    image_attribution: Optional[str] = None
    source_citation: Optional[str] = None
    source_url: Optional[str] = None
    confidence_level: Optional[str] = None
    nutrition_verified: bool = False
    cuisine: Optional[str] = None
    prep_time_minutes: Optional[int] = None
    rationale: Optional[str] = None
    nutrition_disclaimer: str = (
        "Nutrition figures are copied from stored recipe data. Values marked estimated are not lab-verified."
    )


class MealChatResponse(BaseModel):
    conversation_id: int
    meal_plan_id: int
    meal_item_id: int
    meal_name: str
    reply: str
    intent: str
    messages: List[MealChatMessageRead] = []
    proposed_replacement: Optional[MealReplacementProposal] = None
    plan: Optional[MealPlanRead] = None
    nutrition_disclaimer: Optional[str] = None
    sources: List[str] = []


class MealReplaceRequest(BaseModel):
    confirm: bool = False
    recipe_id: Optional[str] = None


class MealReplaceResponse(BaseModel):
    proposed_replacement: Optional[MealReplacementProposal] = None
    alternatives: List[MealReplacementProposal] = []
    plan: Optional[MealPlanRead] = None
    applied: bool = False
    message: str


class NutritionSummaryRead(BaseModel):
    log_date: date
    total_calories: float
    total_protein_g: float
    total_carbs_g: float
    total_fat_g: float
    total_fiber_g: float
    total_sugar_g: float
    total_sodium_mg: float

    model_config = {"from_attributes": True}


class NutritionInsightsRead(BaseModel):
    summary: str
    highlights: List[str] = []
    recommendations: List[str] = []
    goal_alignment: str
    is_ai_generated: bool = False
    period_days: int = 14
    logged_days: int = 0
