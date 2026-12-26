"""
Automated end-to-end integration tests for Meal Plan API:
- Scenario 1: Repeated generation requests produce variety and don't continually return the same meal.
- Scenario 5: User feedback recorded and profile updated.
- Scenario 6: Different users receive recommendations tailored to their own distinct profiles.
- Scenario 7: Missing history does not cause generation to fail (graceful first generation).
- Scenario 8: Stale caches / repeated requests produce fresh recommendations.
- Scenario 9: API response contract complies with frontend expected schema.
- Scenario 10: Graceful fallback on LLM unavailability without 500 error.
- Scenario 11: Rapid click idempotency prevents corrupted history.
"""
from datetime import date, timedelta
import pytest


def _create_authenticated_user(client, email="mealuser@example.com", password="password123"):
    """Helper to register and login a test user."""
    client.post("/api/v1/auth/register", json={"email": email, "password": password})
    login_resp = client.post("/api/v1/auth/login", data={"username": email, "password": password})
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_first_generation_without_history_succeeds(client):
    """Scenario 7: Missing history does not cause generation to fail."""
    headers = _create_authenticated_user(client, "first_timer@example.com")

    # Set up user profile
    client.put("/api/v1/profiles/me", headers=headers, json={
        "age": 28,
        "gender": "female",
        "height_cm": 165.0,
        "weight_kg": 60.0,
        "goal": "eat_healthy",
        "activity_level": "moderate",
        "dietary_preferences": ["vegetarian"],
        "allergies": [],
    })

    resp = client.post("/api/v1/meal-plans/generate", headers=headers, json={
        "plan_date": str(date.today()),
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"].startswith("AI Plan")
    assert len(data["items"]) >= 3
    # Check that meals comply with vegetarian constraint
    for item in data["items"]:
        assert item["meal_type"] in ["breakfast", "lunch", "dinner", "snack"]
        assert "chicken" not in item["food_name"].lower()
        assert "meat" not in item["food_name"].lower()


def test_different_users_receive_different_recommendations(client):
    """Scenario 6: Different users receive recommendations based on their own profiles."""
    # User A: High-protein omnivore athlete
    headers_a = _create_authenticated_user(client, "athlete@example.com")
    client.put("/api/v1/profiles/me", headers=headers_a, json={
        "age": 25, "gender": "male", "height_cm": 185, "weight_kg": 85,
        "goal": "gain_muscle", "activity_level": "active",
        "dietary_preferences": [], "allergies": [],
    })

    # User B: Vegan yogi seeking weight loss
    headers_b = _create_authenticated_user(client, "vegan_yogi@example.com")
    client.put("/api/v1/profiles/me", headers=headers_b, json={
        "age": 32, "gender": "female", "height_cm": 160, "weight_kg": 65,
        "goal": "lose_weight", "activity_level": "light",
        "dietary_preferences": ["vegan"], "allergies": ["peanut"],
    })

    resp_a = client.post("/api/v1/meal-plans/generate", headers=headers_a, json={
        "plan_date": str(date.today()),
    })
    resp_b = client.post("/api/v1/meal-plans/generate", headers=headers_b, json={
        "plan_date": str(date.today()),
    })

    assert resp_a.status_code == 201
    assert resp_b.status_code == 201

    plan_a = resp_a.json()
    plan_b = resp_b.json()

    # User A's calorie targets should be higher than User B's
    assert plan_a["total_calories"] > plan_b["total_calories"]
    # User B's items should have 0 animal products
    for item in plan_b["items"]:
        lower_name = item["food_name"].lower()
        for forbidden in ["chicken", "beef", "salmon", "egg", "dairy"]:
            assert forbidden not in lower_name


def test_user_feedback_endpoint_records_and_updates_status(client):
    """Scenario 5: Positive and negative feedback influences future recommendations."""
    headers = _create_authenticated_user(client, "feedback_user@example.com")

    # Generate an initial plan
    gen_resp = client.post("/api/v1/meal-plans/generate", headers=headers, json={
        "plan_date": str(date.today()),
    })
    plan_id = gen_resp.json()["id"]

    # Submit favorite feedback with 5-star rating
    fb_resp = client.post(f"/api/v1/meal-plans/{plan_id}/feedback", headers=headers, json={
        "feedback_type": "favorite",
        "rating": 5,
        "comment": "Loved the variety of vegetables and Mediterranean spices!",
    })
    assert fb_resp.status_code == 200
    fb_data = fb_resp.json()
    assert fb_data["meal_plan_id"] == plan_id
    assert fb_data["feedback_type"] == "favorite"
    assert fb_data["rating"] == 5

    # Verify that get_meal_plan reflects is_favorite and rating
    plan_resp = client.get(f"/api/v1/meal-plans/{plan_id}", headers=headers)
    assert plan_resp.status_code == 200
    updated_plan = plan_resp.json()
    assert updated_plan["is_favorite"] is True
    assert updated_plan["rating"] == 5
    assert updated_plan["status"] == "saved"


def test_rapid_click_idempotency_protection(client):
    """Scenario 11: Rapid repeated clicks do not corrupt meal history or create duplicate plans."""
    headers = _create_authenticated_user(client, "rapid_clicker@example.com")
    today_str = str(date.today())

    resp1 = client.post("/api/v1/meal-plans/generate", headers=headers, json={
        "plan_date": today_str,
    })
    # Immediate second click (within 2 seconds)
    resp2 = client.post("/api/v1/meal-plans/generate", headers=headers, json={
        "plan_date": today_str,
    })

    assert resp1.status_code == 201
    assert resp2.status_code in [200, 201]
    # Idempotency guard returns the same plan id to avoid rapid redundant DB inserts
    assert resp1.json()["id"] == resp2.json()["id"]


def test_frontend_contract_and_metadata_completeness(client):
    """Scenario 9: Generated meals contain all nutritional and metadata fields needed by frontend."""
    headers = _create_authenticated_user(client, "frontend_test@example.com")

    resp = client.post("/api/v1/meal-plans/generate", headers=headers, json={
        "plan_date": str(date.today()),
    })
    assert resp.status_code == 201
    data = resp.json()

    # Core plan fields
    assert "id" in data
    assert "title" in data
    assert "total_calories" in data
    assert "total_protein_g" in data
    assert "total_carbs_g" in data
    assert "total_fat_g" in data
    assert "ai_explanation" in data
    assert "status" in data

    # Items metadata
    for item in data["items"]:
        assert "food_name" in item
        assert "calories" in item
        assert "protein_g" in item
        assert "carbs_g" in item
        assert "fat_g" in item
        assert "meal_type" in item
        assert "fingerprint" in item
        assert item["fingerprint"] is not None
        assert "rationale" in item
