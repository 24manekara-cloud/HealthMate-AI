"""
Unit tests for the Nutrition RAG Pipeline:
1. Deterministic arithmetic calculation from ingredients.
2. Recipe portion scaling to target calories.
3. Target adherence & delta comparison.
4. Hybrid vector store retrieval with strict zero-tolerance hard filters (Allergies & Culture).
5. Web Grounding guideline lookup by country.
"""
import pytest
from app.ai.rag.nutrition_calculator import (
    calculate_recipe_nutrition_from_ingredients,
    scale_recipe_to_target_calories,
    compare_plan_against_targets,
)
from app.ai.rag.vector_store import nutrition_vector_store
from app.ai.rag.web_grounding import WebGroundingService


def test_deterministic_nutrition_summing():
    ingredients = [
        {"item": "Oats", "calories": 150.0, "protein": 5.0, "carbs": 27.0, "fat": 2.5, "fiber": 4.0},
        {"item": "Almond Milk", "calories": 30.0, "protein": 1.0, "carbs": 1.0, "fat": 2.5, "fiber": 0.5},
        {"item": "Chia Seeds", "calories": 60.0, "protein": 2.0, "carbs": 5.0, "fat": 3.0, "fiber": 4.0},
    ]
    res = calculate_recipe_nutrition_from_ingredients(ingredients, serving_scale=1.0)
    assert res["calories"] == 240.0
    assert res["protein_g"] == 8.0
    assert res["carbs_g"] == 33.0
    assert res["fat_g"] == 8.0
    assert res["fiber_g"] == 8.5


def test_scale_recipe_to_target_calories():
    recipe = {
        "name": "Paneer Bhurji",
        "portion_weight_g": 200,
        "nutrition": {"calories": 300.0, "protein_g": 20.0, "carbs_g": 10.0, "fat_g": 15.0, "fiber_g": 2.0},
        "ingredients": [
            {"item": "Paneer", "quantity": 100, "unit": "g", "calories": 250.0, "protein": 18.0, "carbs": 3.0, "fat": 15.0, "fiber": 0.0},
            {"item": "Onion & Tomato", "quantity": 100, "unit": "g", "calories": 50.0, "protein": 2.0, "carbs": 7.0, "fat": 0.0, "fiber": 2.0},
        ]
    }
    scaled = scale_recipe_to_target_calories(recipe, target_slot_calories=450.0)
    assert scaled["nutrition"]["calories"] == 450.0
    assert scaled["portion_weight_g"] == 300  # 1.5x of 200g
    assert scaled["ingredients"][0]["quantity"] == 150.0  # 100g * 1.5


def test_compare_plan_against_targets():
    plan_totals = {
        "calories": 2000.0,
        "protein_g": 150.0,
        "carbs_g": 200.0,
        "fat_g": 67.0,
        "fiber_g": 30.0,
    }
    targets = {
        "calories": 2000.0,
        "protein_g": 150.0,
        "carbs_g": 200.0,
        "fat_g": 67.0,
        "fiber_g": 30.0,
    }
    comp = compare_plan_against_targets(plan_totals, targets)
    assert comp["calories"]["delta"] == 0.0
    assert comp["macro_adherence_score"] == 100.0
    assert comp["is_within_tolerances"] is True
    assert "disclaimer" in comp


def test_vector_store_strict_allergy_exclusion():
    # Searching for breakfast with dairy allergy must exclude paneer and yogurt dishes
    results = nutrition_vector_store.retrieve_recipes(
        query="breakfast paneer yogurt high protein",
        meal_type="breakfast",
        allergies=["dairy", "milk"],
    )
    for r in results:
        allergens = [a.lower() for a in r.get("allergies", [])]
        assert "dairy" not in allergens
        assert "milk" not in allergens
        assert "paneer" not in r["name"].lower()


def test_vector_store_strict_dietary_vegan_filter():
    results = nutrition_vector_store.retrieve_recipes(
        query="lunch",
        meal_type="lunch",
        diet_type="vegan",
    )
    for r in results:
        assert r["diet_type"] == "vegan"


def test_web_grounding_guidelines_country_lookup():
    india_guide = WebGroundingService.get_guidelines_for_country("India")
    assert "ICMR" in india_guide["authority"]
    assert india_guide["default_macros"]["fiber_g"] == 35.0

    us_guide = WebGroundingService.get_guidelines_for_country("United States")
    assert "USDA" in us_guide["authority"]
    assert us_guide["default_macros"]["fiber_g"] == 28.0

    global_guide = WebGroundingService.get_guidelines_for_country(None)
    assert "WHO" in global_guide["authority"]
