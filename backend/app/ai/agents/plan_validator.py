"""
Node: validate_plan – check that the draft plan respects hard constraints:
  1. No allergen violations (strict zero-tolerance)
  2. Strict dietary preference compliance (e.g. vegetarian / vegan)
  3. Total calories within ±20% of target
  4. Minimum 3 meal types present
  5. No exact duplicate meals within the configured cooldown window
  6. Disliked ingredients avoidance
"""
import re
from typing import Any, Dict, List

from app.ai.graphs.meal_plan_state import MealPlanState
from app.services.meal_personalization_service import (
    STRICT_NON_VEG,
    is_exact_duplicate,
    tokenize_meal_text,
)


def validate_plan_node(state: MealPlanState) -> Dict[str, Any]:
    draft = state.get("draft_plan") or []
    targets = state.get("calculated_targets") or {}
    profile = state.get("user_profile") or {}
    behavior = state.get("behavior_profile") or {}
    cooldown_days = state.get("cooldown_days") or 7

    allergies = [a.lower() for a in (profile.get("allergies") or [])]
    dietary_prefs = [p.lower() for p in (profile.get("dietary_preferences") or [])]
    is_veg = any(dp in ["vegetarian", "vegan"] for dp in dietary_prefs)
    disliked_ingredients = set(behavior.get("disliked_ingredients") or [])

    errors: List[str] = []

    # 1. Allergen & Dislike check
    for item in draft:
        food_name = item.get("food_name", "")
        rationale = item.get("rationale", "")
        food_lower = f"{food_name} {rationale}".lower()

        for allergen in allergies:
            if allergen and allergen in food_lower:
                errors.append(f"Allergen '{allergen}' found in '{item.get('food_name')}'")

        # Disliked ingredients
        f_tokens = tokenize_meal_text(food_name)
        disliked_hit = disliked_ingredients.intersection(f_tokens)
        if disliked_hit:
            errors.append(f"Disliked ingredient(s) {list(disliked_hit)} in '{item.get('food_name')}'")

        # Vegetarian / Vegan safety
        if is_veg:
            for nv in STRICT_NON_VEG:
                if re.search(r"\b" + re.escape(nv) + r"\b", food_lower):
                    errors.append(
                        f"Non-vegetarian ingredient '{nv}' found in '{item.get('food_name')}' for vegetarian profile"
                    )

    # 2. Calorie bounds check
    total_cal = sum(item.get("calories") or 0 for item in draft)
    target_cal = targets.get("calories", 2000)
    if target_cal and total_cal:
        deviation = abs(total_cal - target_cal) / target_cal
        if deviation > 0.20:
            errors.append(
                f"Total calories {total_cal:.0f} deviates >20% from target {target_cal}"
            )

    # 3. Meal count check
    meal_types = {item.get("meal_type") for item in draft}
    if len(meal_types) < 3:
        errors.append(f"Plan only contains {len(meal_types)} meal types; minimum is 3")

    # 4. Duplicate checks against recent meal plans
    recent_cooldown = behavior.get("recent_foods_cooldown") or []
    for item in draft:
        is_dup, dup_reason = is_exact_duplicate(
            candidate_name=item.get("food_name", ""),
            candidate_type=item.get("meal_type", ""),
            recent_items=recent_cooldown,
            cooldown_days=cooldown_days,
        )
        if is_dup and dup_reason:
            errors.append(f"Duplicate rejected: {dup_reason}")

    return {"validation_errors": errors if errors else None}
