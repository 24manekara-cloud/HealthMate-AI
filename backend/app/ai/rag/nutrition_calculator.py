"""
Deterministic Nutrition Calculation & Target Validation Engine.

Performs exact arithmetic on ingredient quantities, macro totals, and fiber targets.
Never relies on the LLM for arithmetic.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


CLINICAL_DISCLAIMER = (
    "Recommendations are calculated using authoritative reference composition tables "
    "and deterministic portion math. They provide educational nutrition support and do not "
    "constitute clinical dietetics or medical advice. Consult a healthcare provider for medical conditions."
)


def calculate_recipe_nutrition_from_ingredients(
    ingredients: List[Dict[str, Any]],
    serving_scale: float = 1.0,
) -> Dict[str, float]:
    """
    Deterministically sum calories, protein, carbs, fat, and fiber
    from itemized ingredient quantities and composition weights.
    """
    totals = {
        "calories": 0.0,
        "protein_g": 0.0,
        "carbs_g": 0.0,
        "fat_g": 0.0,
        "fiber_g": 0.0,
    }

    for ing in ingredients:
        totals["calories"] += (ing.get("calories") or 0.0) * serving_scale
        totals["protein_g"] += (ing.get("protein") or 0.0) * serving_scale
        totals["carbs_g"] += (ing.get("carbs") or 0.0) * serving_scale
        totals["fat_g"] += (ing.get("fat") or 0.0) * serving_scale
        totals["fiber_g"] += (ing.get("fiber") or 0.0) * serving_scale

    return {k: round(v, 1) for k, v in totals.items()}


def compare_plan_against_targets(
    plan_totals: Dict[str, float],
    targets: Dict[str, float],
) -> Dict[str, Any]:
    """
    Compare actual aggregated plan nutrients against user daily targets.
    Returns structured comparison with deltas and percentage adherence.
    """
    target_cal = targets.get("calories", 2000.0)
    target_p = targets.get("protein_g", 150.0)
    target_c = targets.get("carbs_g", 200.0)
    target_f = targets.get("fat_g", 67.0)
    target_fib = targets.get("fiber_g", 30.0)

    actual_cal = plan_totals.get("calories", 0.0)
    actual_p = plan_totals.get("protein_g", 0.0)
    actual_c = plan_totals.get("carbs_g", 0.0)
    actual_f = plan_totals.get("fat_g", 0.0)
    actual_fib = plan_totals.get("fiber_g", 0.0)

    def calc_delta(actual: float, target: float) -> Tuple[float, float]:
        diff = actual - target
        pct = (diff / target * 100) if target > 0 else 0.0
        return round(diff, 1), round(pct, 1)

    cal_diff, cal_pct = calc_delta(actual_cal, target_cal)
    p_diff, p_pct = calc_delta(actual_p, target_p)
    c_diff, c_pct = calc_delta(actual_c, target_c)
    f_diff, f_pct = calc_delta(actual_f, target_f)
    fib_diff, fib_pct = calc_delta(actual_fib, target_fib)

    # Combined macro adherence score (0 - 100)
    adherence_scores = [
        max(0.0, 100.0 - abs(cal_pct)),
        max(0.0, 100.0 - abs(p_pct)),
        max(0.0, 100.0 - abs(c_pct)),
        max(0.0, 100.0 - abs(f_pct)),
    ]
    macro_adherence = round(sum(adherence_scores) / len(adherence_scores), 1)

    return {
        "calories": {"actual": actual_cal, "target": target_cal, "delta": cal_diff, "delta_pct": cal_pct},
        "protein_g": {"actual": actual_p, "target": target_p, "delta": p_diff, "delta_pct": p_pct},
        "carbs_g": {"actual": actual_c, "target": target_c, "delta": c_diff, "delta_pct": c_pct},
        "fat_g": {"actual": actual_f, "target": target_f, "delta": f_diff, "delta_pct": f_pct},
        "fiber_g": {"actual": actual_fib, "target": target_fib, "delta": fib_diff, "delta_pct": fib_pct},
        "macro_adherence_score": macro_adherence,
        "is_within_tolerances": abs(cal_pct) <= 15.0 and abs(p_pct) <= 20.0,
        "disclaimer": CLINICAL_DISCLAIMER,
    }


def scale_recipe_to_target_calories(
    recipe: Dict[str, Any],
    target_slot_calories: float,
) -> Dict[str, Any]:
    """
    Scale recipe ingredients proportionally to hit a target meal slot calorie goal
    while preserving verified macronutrient ratios.
    """
    base_cal = recipe.get("nutrition", {}).get("calories", 0.0)
    if base_cal <= 0 or target_slot_calories <= 0:
        return recipe

    ratio = target_slot_calories / base_cal
    # Clamp scale between 0.6x and 1.8x to prevent unrealistic portions
    clamped_ratio = max(0.6, min(1.8, ratio))

    scaled_ingredients = []
    for ing in recipe.get("ingredients", []):
        scaled_ingredients.append({
            "item": ing.get("item", ""),
            "quantity": round(ing.get("quantity", 0) * clamped_ratio, 1),
            "unit": ing.get("unit", "g"),
            "calories": round((ing.get("calories") or 0) * clamped_ratio, 1),
            "protein": round((ing.get("protein") or 0) * clamped_ratio, 1),
            "carbs": round((ing.get("carbs") or 0) * clamped_ratio, 1),
            "fat": round((ing.get("fat") or 0) * clamped_ratio, 1),
            "fiber": round((ing.get("fiber") or 0) * clamped_ratio, 1),
        })

    recalculated_nutrition = calculate_recipe_nutrition_from_ingredients(scaled_ingredients)
    scaled_recipe = dict(recipe)
    scaled_recipe["ingredients"] = scaled_ingredients
    scaled_recipe["nutrition"] = recalculated_nutrition
    scaled_recipe["portion_weight_g"] = round(recipe.get("portion_weight_g", 300) * clamped_ratio)
    return scaled_recipe
