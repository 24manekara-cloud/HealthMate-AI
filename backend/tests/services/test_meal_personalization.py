"""
Automated unit tests for Meal Personalization Service:
- Exact duplicate rejection within cooldown window
- Near-duplicate recipe detection
- Allergen and dietary restriction enforcement
- Behavioral profiling with recency decay
- Multi-criteria recommendation ranking (nutrition, preference, novelty, behavior, practicality)
- Novelty balancing vs nutritional suitability
"""
from datetime import date, timedelta
import pytest

from app.services.meal_personalization_service import (
    compute_recipe_fingerprint,
    is_exact_duplicate,
    is_near_duplicate,
    build_user_behavior_profile,
    score_candidate_meal_plan,
    extract_primary_protein,
    extract_cooking_method,
    tokenize_meal_text,
)


def test_recipe_fingerprint_deterministic():
    """Verify fingerprints are normalized, canonical, and order-independent."""
    fp1 = compute_recipe_fingerprint("Grilled Chicken Breast with Quinoa", meal_type="lunch")
    fp2 = compute_recipe_fingerprint("Quinoa with Grilled Chicken Breast", meal_type="lunch")
    assert fp1 == fp2, "Fingerprints should be invariant to token order"

    fp_different = compute_recipe_fingerprint("Salmon Teriyaki Bowl", meal_type="lunch")
    assert fp1 != fp_different


def test_exact_duplicate_detection_within_cooldown():
    """Scenario 2: Exact duplicates are rejected when within cooldown window."""
    today = date.today()
    recent_items = [
        {
            "food_name": "Greek Yogurt Parfait with Walnuts & Berries",
            "meal_type": "breakfast",
            "plan_date": today - timedelta(days=2),
            "fingerprint": compute_recipe_fingerprint("Greek Yogurt Parfait with Walnuts & Berries", meal_type="breakfast"),
        }
    ]

    # Test exact duplicate within 7-day cooldown
    is_dup, reason = is_exact_duplicate(
        candidate_name="Greek Yogurt Parfait with Walnuts & Berries",
        candidate_type="breakfast",
        recent_items=recent_items,
        cooldown_days=7,
        reference_date=today,
    )
    assert is_dup is True
    assert "Greek Yogurt Parfait" in reason

    # Test eligible again once cooldown expires (e.g. 10 days cooldown exceeded)
    is_dup_expired, _ = is_exact_duplicate(
        candidate_name="Greek Yogurt Parfait with Walnuts & Berries",
        candidate_type="breakfast",
        recent_items=recent_items,
        cooldown_days=1,  # Cooldown is only 1 day, but meal was 2 days ago
        reference_date=today,
    )
    assert is_dup_expired is False, "Meal should become eligible again after cooldown period expires"


def test_near_duplicate_detection():
    """Scenario 3: Near-duplicate recipes are detected based on high token overlap."""
    today = date.today()
    recent_items = [
        {
            "food_name": "Grilled Lemon Herb Chicken with Brown Rice",
            "meal_type": "dinner",
            "plan_date": today - timedelta(days=1),
        }
    ]

    # Substantially identical recipe with slight name variation
    is_near, reason = is_near_duplicate(
        candidate_name="Herb Lemon Grilled Chicken with Brown Rice",
        candidate_type="dinner",
        recent_items=recent_items,
        threshold=0.65,
        cooldown_days=5,
        reference_date=today,
    )
    assert is_near is True
    assert "Near duplicate" in reason

    # Completely different dish is not flagged as near duplicate
    is_near_diff, _ = is_near_duplicate(
        candidate_name="Tofu Veggie Stir Fry with Noodles",
        candidate_type="dinner",
        recent_items=recent_items,
        threshold=0.65,
        cooldown_days=5,
        reference_date=today,
    )
    assert is_near_diff is False


def test_allergen_and_dietary_restriction_enforcement():
    """Scenario 4: Hard filters strictly reject allergen and dietary violations."""
    targets = {"calories": 2000, "protein_g": 150, "carbs_g": 200, "fat_g": 67}
    user_profile = {
        "dietary_preferences": ["vegetarian"],
        "allergies": ["peanut"],
        "disliked_foods": [],
    }
    behavior = {"recent_foods_cooldown": [], "disliked_ingredients": []}

    # Candidate with allergen violation
    cand_allergen = {
        "candidate_id": 1,
        "meals": [
            {"meal_type": "breakfast", "food_name": "Oatmeal with Peanut Butter", "calories": 500},
            {"meal_type": "lunch", "food_name": "Lentil Soup", "calories": 700},
            {"meal_type": "dinner", "food_name": "Paneer Tikka", "calories": 800},
        ],
    }
    score, breakdown, rejections = score_candidate_meal_plan(cand_allergen, targets, user_profile, behavior)
    assert score == 0.0
    assert any("Allergen violation: 'peanut'" in r for r in rejections)

    # Candidate with vegetarian violation (contains chicken)
    cand_nonveg = {
        "candidate_id": 2,
        "meals": [
            {"meal_type": "breakfast", "food_name": "Scrambled Eggs", "calories": 500},
            {"meal_type": "lunch", "food_name": "Grilled Chicken Salad", "calories": 700},
            {"meal_type": "dinner", "food_name": "Tofu Stir-fry", "calories": 800},
        ],
    }
    score_nv, _, rejections_nv = score_candidate_meal_plan(cand_nonveg, targets, user_profile, behavior)
    assert score_nv == 0.0
    assert any("Dietary preference violation: non-veg item 'chicken'" in r for r in rejections_nv)


def test_behavior_profile_weighting_and_recency():
    """Scenario 5: Positive feedback (favorites/consumed) increases affinity; dislikes decrease it."""
    user_profile = {"disliked_foods": []}
    today = date.today()

    recent_plans = [
        {
            "id": 101,
            "plan_date": str(today - timedelta(days=1)),
            "status": "consumed",
            "is_favorite": True,
            "items": [
                {"food_name": "Mediterranean Quinoa Salad", "cuisine": "Mediterranean", "primary_protein": "quinoa"}
            ],
        },
        {
            "id": 102,
            "plan_date": str(today - timedelta(days=2)),
            "status": "rejected",
            "is_favorite": False,
            "items": [
                {"food_name": "Spicy Kale Smoothie with Celery", "cuisine": "American", "primary_protein": "greens"}
            ],
        },
    ]

    feedback = [
        {"meal_plan_id": 101, "feedback_type": "favorite", "rating": 5},
        {"meal_plan_id": 102, "feedback_type": "dislike", "rating": 1},
    ]

    profile = build_user_behavior_profile(
        user_id=1,
        user_profile=user_profile,
        recent_meal_plans=recent_plans,
        recent_food_logs=[],
        feedback_records=feedback,
    )

    # Favorite Mediterranean cuisine should have a positive score
    assert profile["cuisine_scores"].get("Mediterranean", 0) > 0
    # Disliked ingredients should capture words from disliked plan (celery, smoothie)
    assert any(term in profile["disliked_ingredients"] for term in ["celery", "smoothie", "spicy"])


def test_novelty_does_not_override_nutritional_suitability():
    """Scenario 12: High novelty candidate with poor nutrition loses to balanced candidate."""
    targets = {"calories": 2000, "protein_g": 150, "carbs_g": 200, "fat_g": 67}
    user_profile = {"dietary_preferences": [], "allergies": [], "disliked_foods": []}
    behavior = {"recent_foods_cooldown": [], "disliked_ingredients": [], "cuisine_scores": {}}

    # Candidate A: Nutritionally balanced (total 2000 kcal), moderate novelty
    cand_balanced = {
        "candidate_id": 1,
        "meals": [
            {"meal_type": "breakfast", "food_name": "Oatmeal with Berries", "calories": 500, "protein_g": 35, "carbs_g": 60, "fat_g": 15},
            {"meal_type": "lunch", "food_name": "Turkey & Avocado Wrap", "calories": 700, "protein_g": 55, "carbs_g": 70, "fat_g": 25},
            {"meal_type": "dinner", "food_name": "Baked Salmon with Quinoa", "calories": 800, "protein_g": 60, "carbs_g": 70, "fat_g": 27},
        ],
    }

    # Candidate B: Exotic dish names but extreme calorie deficiency (only 800 kcal total, 60% below target)
    cand_poor_nutrition = {
        "candidate_id": 2,
        "meals": [
            {"meal_type": "breakfast", "food_name": "Dragonfruit Chia Pudding", "calories": 200, "protein_g": 5, "carbs_g": 30, "fat_g": 5},
            {"meal_type": "lunch", "food_name": "Seaweed Cucumber Salad", "calories": 300, "protein_g": 8, "carbs_g": 35, "fat_g": 8},
            {"meal_type": "dinner", "food_name": "Miso Broth with Enoki", "calories": 300, "protein_g": 10, "carbs_g": 30, "fat_g": 8},
        ],
    }

    score_a, breakdown_a, _ = score_candidate_meal_plan(cand_balanced, targets, user_profile, behavior)
    score_b, breakdown_b, _ = score_candidate_meal_plan(cand_poor_nutrition, targets, user_profile, behavior)

    assert breakdown_a["nutritional"] > breakdown_b["nutritional"]
    assert score_a > score_b, "Nutritional suitability must outweigh novelty when nutrition is severely compromised"
