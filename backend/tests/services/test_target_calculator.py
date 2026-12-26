"""
Tests for the target calculator node.
"""
from app.ai.agents.target_calculator import calculate_targets_node, _estimate_calories


def test_estimate_calories_male():
    profile = {
        "weight_kg": 80,
        "height_cm": 180,
        "age": 30,
        "gender": "male",
        "activity_level": "moderate",
    }
    result = _estimate_calories(profile)
    # BMR ≈ 1890, TDEE ≈ 2930 – sanity range
    assert 2500 < result < 3500


def test_estimate_calories_female():
    profile = {
        "weight_kg": 60,
        "height_cm": 165,
        "age": 25,
        "gender": "female",
        "activity_level": "light",
    }
    result = _estimate_calories(profile)
    assert 1500 < result < 2500


def test_override_calories():
    state = {
        "user_id": 1,
        "plan_date": "2024-01-01",
        "override_calories": 1500,
        "special_instructions": None,
        "user_profile": {},
        "retry_count": 0,
        "messages": [],
    }
    result = calculate_targets_node(state)
    assert result["calculated_targets"]["calories"] == 1500


def test_macro_split():
    state = {
        "user_id": 1,
        "plan_date": "2024-01-01",
        "override_calories": 2000,
        "special_instructions": None,
        "user_profile": {},
        "retry_count": 0,
        "messages": [],
    }
    targets = calculate_targets_node(state)["calculated_targets"]
    # 30% of 2000 kcal / 4 kcal per gram = 150g protein
    assert abs(targets["protein_g"] - 150.0) < 1
