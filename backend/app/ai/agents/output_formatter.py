"""
Node: format_output – shape the validated draft plan into DB-ready structure,
including recipe fingerprints, cuisine, protein, cooking method metadata,
and grounded RAG citations, fiber, ingredients list, and target comparison.
"""
from typing import Any, Dict, List

from app.ai.graphs.meal_plan_state import MealPlanState
from app.ai.rag.nutrition_calculator import compare_plan_against_targets
from app.services.meal_personalization_service import (
    compute_recipe_fingerprint,
    extract_cooking_method,
    extract_primary_protein,
)


def format_output_node(state: MealPlanState) -> Dict[str, Any]:
    draft = state.get("draft_plan") or []
    targets = state.get("calculated_targets") or {}

    # Aggregate totals
    total_calories = sum(item.get("calories") or 0 for item in draft)
    total_protein = sum(item.get("protein_g") or 0 for item in draft)
    total_carbs = sum(item.get("carbs_g") or 0 for item in draft)
    total_fat = sum(item.get("fat_g") or 0 for item in draft)
    total_fiber = sum(item.get("fiber_g") or 0 for item in draft)

    # Assign sort order within each meal_type
    meal_order: Dict[str, int] = {}
    items_formatted = []
    rag_sources: List[str] = []

    for item in draft:
        mt = item.get("meal_type", "snack")
        order = meal_order.get(mt, 0)
        meal_order[mt] = order + 1

        food_name = item.get("food_name", "")
        fingerprint = item.get("fingerprint") or compute_recipe_fingerprint(food_name, meal_type=mt)
        protein = item.get("primary_protein") or extract_primary_protein(food_name)
        method = item.get("cooking_method") or extract_cooking_method(food_name, item.get("rationale"))

        citation = item.get("source_citation") or "National Food Composition Tables"
        if citation and citation not in rag_sources:
            rag_sources.append(citation)

        # Ensure ingredients_list is properly formatted
        ingredients = item.get("ingredients") or item.get("ingredients_list") or []

        items_formatted.append({
            "meal_type": mt,
            "food_name": food_name,
            "quantity": item.get("quantity") or item.get("portion_weight_g") or 100,
            "unit": item.get("unit", "grams"),
            "calories": item.get("calories"),
            "protein_g": item.get("protein_g"),
            "carbs_g": item.get("carbs_g"),
            "fat_g": item.get("fat_g"),
            "fiber_g": item.get("fiber_g", 0.0),
            "ingredients_list": ingredients,
            "instructions": item.get("instructions") or [],
            "serving_size": item.get("serving_size") or f"{item.get('quantity') or item.get('portion_weight_g') or 1} {item.get('unit', 'serving')}",
            "image_url": item.get("image_url") or "",
            "image_attribution": item.get("image_attribution") or "",
            "recipe_id": item.get("recipe_id") or item.get("id"),
            "source_citation": citation,
            "source_url": item.get("source_url") or "",
            "confidence_level": item.get("confidence_level", "verified"),
            "nutrition_verified": item.get("nutrition_verified", True),
            "cuisine": item.get("cuisine"),
            "primary_protein": protein,
            "cooking_method": method,
            "prep_time_minutes": item.get("prep_time_minutes", 20),
            "fingerprint": fingerprint,
            "substitutions": item.get("substitutions", []),
            "rationale": item.get("rationale", ""),
            "sort_order": order,
        })

    plan_totals = {
        "total_calories": round(total_calories, 1),
        "total_protein_g": round(total_protein, 1),
        "total_carbs_g": round(total_carbs, 1),
        "total_fat_g": round(total_fat, 1),
        "total_fiber_g": round(total_fiber, 1),
    }

    # Deterministic comparison against targets
    target_comp = state.get("target_comparison") or compare_plan_against_targets(plan_totals, targets)

    final_plan = {
        "plan_date": state["plan_date"],
        "total_calories": round(total_calories, 1),
        "total_protein_g": round(total_protein, 1),
        "total_carbs_g": round(total_carbs, 1),
        "total_fat_g": round(total_fat, 1),
        "total_fiber_g": round(total_fiber, 1),
        "target_comparison": target_comp,
        "rag_sources_used": rag_sources,
        "items": items_formatted,
    }

    return {
        "final_plan": final_plan,
        "target_comparison": target_comp,
        "rag_sources_used": rag_sources,
    }
