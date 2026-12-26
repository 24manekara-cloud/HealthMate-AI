"""
Node: calculate_targets – compute daily calorie & macro targets.

Uses the Mifflin-St Jeor equation for BMR, then applies an activity multiplier.
Macro split defaults to 30% protein / 40% carbs / 30% fat (configurable via profile).
"""
from typing import Any, Dict

from app.ai.graphs.meal_plan_state import MealPlanState

ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


def calculate_targets_node(state: MealPlanState) -> Dict[str, Any]:
    profile = state.get("user_profile") or {}

    # Use override if provided
    if state.get("override_calories"):
        calories = state["override_calories"]
    elif profile.get("target_calories"):
        calories = profile["target_calories"]
    else:
        calories = _estimate_calories(profile)

    # Macro split (protein 4 kcal/g, carbs 4, fat 9)
    protein_pct, carbs_pct, fat_pct = 0.30, 0.40, 0.30
    fiber_target = profile.get("target_fiber_g") or max(25.0, round((calories / 1000.0) * 14.0, 1))
    targets = {
        "calories": calories,
        "protein_g": profile.get("target_protein_g") or round((calories * protein_pct) / 4, 1),
        "carbs_g": profile.get("target_carbs_g") or round((calories * carbs_pct) / 4, 1),
        "fat_g": profile.get("target_fat_g") or round((calories * fat_pct) / 9, 1),
        "fiber_g": fiber_target,
    }
    return {"calculated_targets": targets}


def _estimate_calories(profile: dict) -> int:
    """Mifflin-St Jeor BMR + activity multiplier."""
    weight = profile.get("weight_kg") or 70
    height = profile.get("height_cm") or 170
    age = profile.get("age") or 30
    gender = (profile.get("gender") or "other").lower()
    activity = profile.get("activity_level") or "moderate"

    if gender == "male":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    elif gender == "female":
        bmr = 10 * weight + 6.25 * height - 5 * age - 161
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 78  # midpoint

    multiplier = ACTIVITY_MULTIPLIERS.get(activity, 1.55)
    return round(bmr * multiplier)
