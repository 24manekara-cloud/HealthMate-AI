"""
Unit tests for the Food Recommendation Service.

Tests cover:
- Nutrition gap calculation
- Carbs/fat/fiber scoring
- Eggetarian dietary filter
- Budget constraint enforcement
- Allergy hard-exclusion (never negotiable)
- Vegetarian/non-vegetarian filters
- Missing nutrition data handling
- Duplicate deduplication
- Combined dish scoring
- Empty candidate list
- Available/out-of-stock filtering
"""
import pytest
from unittest.mock import MagicMock, patch
from datetime import date

from app.schemas.food_recommendation import NutritionGap
from app.services.food_recommendation_service import (
    _tokenize,
    _extract_price,
    _check_is_veg,
    _has_egg_only,
    check_dish_eligibility,
    score_budget_fit,
    score_nutrition_suitability,
    score_meal_match,
    analyze_and_rank_dishes,
    evaluate_data_completeness,
    _generate_search_queries,
    _build_gap_context,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────

def make_dish(
    name="Dal Makhani",
    rest_id="rest_1",
    rest_name="Punjabi Dhaba",
    price=180,
    is_veg=True,
    calories=None,
    protein=None,
    carbs=None,
    fat=None,
    fiber=None,
    description="",
    in_stock=True,
):
    d = {
        "name": name,
        "restaurantId": rest_id,
        "restaurantName": rest_name,
        "price": price,
        "isVeg": is_veg,
        "description": description,
        "inStock": in_stock,
        "isAvailable": True,
    }
    if calories is not None:
        d["calories"] = calories
    if protein is not None:
        d["protein"] = protein
    if carbs is not None:
        d["carbs"] = carbs
    if fat is not None:
        d["fat"] = fat
    if fiber is not None:
        d["fiber"] = fiber
    return d


# ── Tokenizer ─────────────────────────────────────────────────────────────────

def test_tokenize_basic():
    tokens = _tokenize("Paneer Bhurji with Roti")
    assert "paneer" in tokens
    assert "bhurji" in tokens
    assert "roti" in tokens
    # stopword "with" should not be in tokens
    assert "with" not in tokens


def test_tokenize_empty():
    assert _tokenize("") == set()
    assert _tokenize(None) == set()


# ── Price Extraction ──────────────────────────────────────────────────────────

def test_extract_price_normal():
    assert _extract_price({"price": 150}) == 150.0


def test_extract_price_paise():
    # 25000 paise = ₹250
    assert _extract_price({"price": 25000}) == 250.0


def test_extract_price_missing():
    assert _extract_price({}) is None


def test_extract_price_fallback_fields():
    assert _extract_price({"defaultPrice": 200}) == 200.0
    assert _extract_price({"finalPrice": 300}) == 300.0


# ── Veg Detection ─────────────────────────────────────────────────────────────

def test_check_is_veg_true():
    assert _check_is_veg({"isVeg": True}) is True


def test_check_is_veg_false():
    assert _check_is_veg({"isVeg": False}) is False


def test_check_is_veg_keyword_detection():
    # No isVeg flag but name contains chicken
    assert _check_is_veg({"name": "Chicken Curry"}) is False


def test_check_is_veg_unknown():
    assert _check_is_veg({"name": "Mixed Salad"}) is None


def test_has_egg_only_true():
    assert _has_egg_only({"name": "Egg Bhurji", "description": ""}) is True


def test_has_egg_only_false_with_chicken():
    assert _has_egg_only({"name": "Chicken Egg Curry"}) is False


# ── Eligibility / Hard Exclusions ────────────────────────────────────────────

def test_eligibility_passes_for_veg_dish():
    dish = make_dish(name="Palak Paneer", is_veg=True)
    ok, reason = check_dish_eligibility(dish, require_veg=True, allow_egg=False, allergies=[], disliked_foods=[])
    assert ok is True
    assert reason is None


def test_eligibility_fails_non_veg_when_veg_required():
    dish = make_dish(name="Chicken Biryani", is_veg=False)
    ok, reason = check_dish_eligibility(dish, require_veg=True, allow_egg=False, allergies=[], disliked_foods=[])
    assert ok is False
    assert "vegetarian" in reason.lower()


def test_eligibility_allergy_exclusion_is_hard():
    """Peanut allergy must always exclude the dish — never a scoring factor."""
    dish = make_dish(name="Peanut Chaat", description="loaded with groundnuts")
    ok, reason = check_dish_eligibility(
        dish, require_veg=True, allow_egg=False,
        allergies=["peanut"], disliked_foods=[]
    )
    assert ok is False
    assert "allergen" in reason.lower()


def test_eligibility_dairy_allergy_excludes_paneer():
    dish = make_dish(name="Paneer Tikka", description="made with fresh paneer and cream")
    ok, reason = check_dish_eligibility(
        dish, require_veg=True, allow_egg=False,
        allergies=["dairy"], disliked_foods=[]
    )
    assert ok is False


def test_eligibility_gluten_allergy_excludes_naan():
    dish = make_dish(name="Naan Bread", description="freshly baked wheat naan")
    ok, reason = check_dish_eligibility(
        dish, require_veg=True, allow_egg=False,
        allergies=["gluten"], disliked_foods=[]
    )
    assert ok is False


def test_eligibility_disliked_food_excluded():
    dish = make_dish(name="Chana Masala", description="spicy chickpea curry")
    ok, reason = check_dish_eligibility(
        dish, require_veg=True, allow_egg=False,
        allergies=[], disliked_foods=["chana"]
    )
    assert ok is False
    assert "disliked" in reason.lower()


def test_eligibility_out_of_stock():
    dish = make_dish(name="Biryani", in_stock=False)
    ok, reason = check_dish_eligibility(dish, require_veg=False, allow_egg=False, allergies=[], disliked_foods=[])
    assert ok is False
    assert "stock" in reason.lower()


def test_eligibility_eggetarian_allows_egg_dish():
    dish = {"name": "Egg Bhurji", "isVeg": False, "description": "", "inStock": True, "isAvailable": True}
    ok, reason = check_dish_eligibility(
        dish, require_veg=True, allow_egg=True,
        allergies=[], disliked_foods=[]
    )
    assert ok is True


def test_eligibility_eggetarian_excludes_chicken():
    dish = make_dish(name="Chicken Curry", is_veg=False)
    ok, reason = check_dish_eligibility(
        dish, require_veg=True, allow_egg=True,
        allergies=[], disliked_foods=[]
    )
    assert ok is False


# ── Budget Scoring ────────────────────────────────────────────────────────────

def test_budget_within_budget_scores_100():
    assert score_budget_fit(price=200.0, budget=300.0) == 100.0


def test_budget_over_budget_penalized():
    score = score_budget_fit(price=400.0, budget=300.0)
    assert score < 100.0
    assert score >= 0.0


def test_budget_none_price_neutral():
    assert score_budget_fit(price=None, budget=300.0) == 65.0


def test_budget_no_budget_set():
    # Without a budget, moderate-priced dishes score well
    score = score_budget_fit(price=200.0, budget=None)
    assert score >= 90.0


# ── Nutrition Scoring ─────────────────────────────────────────────────────────

def test_nutrition_score_no_data_provisional():
    dish = make_dish(name="Dal Fry")
    score, has_nutrition, note = score_nutrition_suitability(
        dish, goal="maintain", target_cals=500, target_protein=20
    )
    assert has_nutrition is False
    assert "provisional" in note.lower()
    assert 0 <= score <= 100


def test_nutrition_score_exact_calories_match():
    dish = make_dish(calories=500, protein=25, carbs=60, fat=15)
    score, has_nutrition, note = score_nutrition_suitability(
        dish, goal="maintain", target_cals=500, target_protein=25
    )
    assert has_nutrition is True
    assert score >= 90.0


def test_nutrition_score_carbs_target():
    dish = make_dish(calories=400, protein=20, carbs=50, fat=10)
    score, has_nutrition, note = score_nutrition_suitability(
        dish, goal="maintain",
        target_cals=400, target_protein=20,
        target_carbs=50
    )
    assert has_nutrition is True
    assert score >= 85.0


def test_nutrition_score_fat_target():
    dish = make_dish(calories=400, protein=20, carbs=50, fat=15)
    score, has_nutrition, note = score_nutrition_suitability(
        dish, goal="maintain",
        target_cals=400, target_protein=20,
        target_fat=15
    )
    assert has_nutrition is True
    assert score >= 80.0


def test_nutrition_score_fiber_target_met():
    dish = make_dish(calories=300, protein=10, carbs=40, fat=8, fiber=8)
    score, has_nutrition, note = score_nutrition_suitability(
        dish, goal="eat_healthy",
        target_cals=300, target_protein=10,
        target_fiber=6  # dish has 8g, target is 6g → fully met
    )
    assert has_nutrition is True
    assert score >= 85.0


def test_nutrition_score_high_protein_goal():
    dish = make_dish(calories=400, protein=35, carbs=30, fat=10)
    score, has_nutrition, note = score_nutrition_suitability(
        dish, goal="gain_muscle", target_cals=400, target_protein=30
    )
    assert has_nutrition is True
    assert score >= 80.0


# ── Data Completeness ─────────────────────────────────────────────────────────

def test_data_completeness_full():
    dish = make_dish(calories=400, protein=20, description="Rich creamy curry")
    cat, pct = evaluate_data_completeness(dish, has_nutrition=True)
    assert cat == "complete"
    assert pct >= 85


def test_data_completeness_minimal():
    dish = {"name": "Unknown Dish"}
    cat, pct = evaluate_data_completeness(dish, has_nutrition=False)
    assert cat == "minimal"


# ── Query Generation ──────────────────────────────────────────────────────────

def test_generate_queries_no_duplicates():
    queries = _generate_search_queries(
        meal_name="Dal Makhani",
        meal_type="dinner",
        goal="maintain",
        require_veg=True,
    )
    assert len(queries) == len(set(q.lower() for q in queries))


def test_generate_queries_includes_meal_name():
    queries = _generate_search_queries("Paneer Tikka", "lunch", "maintain", True)
    assert "Paneer Tikka" in queries


# ── Nutrition Gap Context ─────────────────────────────────────────────────────

def test_gap_context_with_verified_dish():
    dish = make_dish(calories=400, protein=20, carbs=50)
    gap = NutritionGap(
        calories=600.0, protein_g=40.0, carbs_g=80.0
    )
    context = _build_gap_context(dish, gap)
    assert context is not None
    assert "%" in context


def test_gap_context_without_gap():
    dish = make_dish(calories=400)
    assert _build_gap_context(dish, None) is None


# ── Full Ranking Engine ───────────────────────────────────────────────────────

def test_ranking_returns_top_5():
    candidates = [
        make_dish(name=f"Dish {i}", rest_id=f"rest_{i}", calories=300 + i * 10, protein=20)
        for i in range(8)
    ]
    top, alternatives, excluded = analyze_and_rank_dishes(
        candidates=candidates,
        planned_meal_name="Dal",
        meal_type="lunch",
        goal="maintain",
        require_veg=True,
        allow_egg=False,
        allergies=[],
        disliked_foods=[],
        budget=None,
        target_cals=None,
        target_protein=None,
    )
    assert len(top) <= 5
    assert all(t.rank <= 5 for t in top)


def test_ranking_deduplicates_same_name_same_restaurant():
    # Two identical dishes from the same restaurant: only one should appear
    candidates = [
        make_dish(name="Paneer Butter Masala", rest_id="rest_x"),
        make_dish(name="Paneer Butter Masala", rest_id="rest_x"),
    ]
    top, alts, excluded = analyze_and_rank_dishes(
        candidates=candidates,
        planned_meal_name="Paneer",
        meal_type="dinner",
        goal="maintain",
        require_veg=True,
        allow_egg=False,
        allergies=[],
        disliked_foods=[],
        budget=None,
        target_cals=None,
        target_protein=None,
    )
    all_dishes = top + alts
    names = [d.dish_name for d in all_dishes]
    assert names.count("Paneer Butter Masala") == 1


def test_ranking_excludes_allergen_dishes():
    candidates = [
        make_dish(name="Peanut Gravy Dal", description="rich peanut sauce"),
        make_dish(name="Palak Dal", description="fresh spinach lentil"),
    ]
    top, alts, excluded = analyze_and_rank_dishes(
        candidates=candidates,
        planned_meal_name="Dal",
        meal_type="lunch",
        goal="maintain",
        require_veg=True,
        allow_egg=False,
        allergies=["peanut"],
        disliked_foods=[],
        budget=None,
        target_cals=None,
        target_protein=None,
    )
    all_names = [d.dish_name for d in top + alts]
    assert "Peanut Gravy Dal" not in all_names
    assert "Palak Dal" in all_names
    assert excluded == 1


def test_ranking_budget_over_budget_still_included_with_warning():
    """Over-budget dishes are not excluded, just scored lower and flagged."""
    candidates = [
        make_dish(name="Premium Biryani", price=800, calories=650, protein=30),
    ]
    top, alts, excluded = analyze_and_rank_dishes(
        candidates=candidates,
        planned_meal_name="Biryani",
        meal_type="dinner",
        goal="maintain",
        require_veg=False,
        allow_egg=False,
        allergies=[],
        disliked_foods=[],
        budget=300.0,
        target_cals=650,
        target_protein=30,
    )
    assert excluded == 0
    # Should appear in top or alternatives
    found = [d for d in top + alts if d.dish_name == "Premium Biryani"]
    assert len(found) == 1
    assert any("budget" in w.lower() for w in found[0].warnings)


def test_ranking_empty_candidates():
    top, alts, excluded = analyze_and_rank_dishes(
        candidates=[],
        planned_meal_name="Anything",
        meal_type="lunch",
        goal="maintain",
        require_veg=False,
        allow_egg=False,
        allergies=[],
        disliked_foods=[],
        budget=None,
        target_cals=None,
        target_protein=None,
    )
    assert top == []
    assert alts == []
    assert excluded == 0


def test_ranking_sorted_descending_by_score():
    candidates = [
        make_dish(name="Low Score Dish", price=999, is_veg=False),
        make_dish(name="Exact Calorie Match", calories=400, protein=25, carbs=50, fat=15, price=200),
    ]
    top, alts, excluded = analyze_and_rank_dishes(
        candidates=candidates,
        planned_meal_name="Healthy meal",
        meal_type="lunch",
        goal="maintain",
        require_veg=False,
        allow_egg=False,
        allergies=[],
        disliked_foods=[],
        budget=300,
        target_cals=400,
        target_protein=25,
        target_carbs=50,
        target_fat=15,
    )
    if len(top) >= 2:
        assert top[0].total_score >= top[1].total_score


def test_ranking_with_nutrition_gap_adds_context():
    candidates = [
        make_dish(name="High Protein Thali", calories=500, protein=35, carbs=60, fat=12),
    ]
    gap = NutritionGap(calories=600.0, protein_g=40.0, carbs_g=80.0)
    top, alts, excluded = analyze_and_rank_dishes(
        candidates=candidates,
        planned_meal_name="Thali",
        meal_type="lunch",
        goal="gain_muscle",
        require_veg=True,
        allow_egg=False,
        allergies=[],
        disliked_foods=[],
        budget=None,
        target_cals=600,
        target_protein=40,
        nutrition_gap=gap,
    )
    if top:
        assert top[0].nutrition_gap_context is not None


def test_ranking_non_veg_excluded_for_vegetarian():
    candidates = [
        make_dish(name="Chicken Tikka Masala", is_veg=False),
        make_dish(name="Veg Biryani", is_veg=True),
    ]
    top, alts, excluded = analyze_and_rank_dishes(
        candidates=candidates,
        planned_meal_name="Biryani",
        meal_type="lunch",
        goal="maintain",
        require_veg=True,
        allow_egg=False,
        allergies=[],
        disliked_foods=[],
        budget=None,
        target_cals=None,
        target_protein=None,
    )
    all_names = [d.dish_name for d in top + alts]
    assert "Chicken Tikka Masala" not in all_names
    assert "Veg Biryani" in all_names
    assert excluded == 1
