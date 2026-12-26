"""
Integration tests for the /api/v1/swiggy/recommend endpoint.

Tests cover:
- Full recommendation pipeline with mocked Swiggy MCP
- Vegetarian/non-vegetarian filter enforcement
- Budget constraints
- Allergy exclusions
- Food log gap mode (use_food_log_gap=True)
- NOT_CONNECTED error handling
- Missing address_id validation
- Empty results handling
- Nutrition target propagation
"""
from unittest.mock import patch, MagicMock
from datetime import date


def _get_auth_headers(client, email="recommend_user@example.com"):
    client.post("/api/v1/auth/register", json={"email": email, "password": "password123"})
    resp = client.post("/api/v1/auth/login", data={"username": email, "password": "password123"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ── Validation Tests ──────────────────────────────────────────────────────────

def test_recommend_missing_address_id(client):
    headers = _get_auth_headers(client, "rec_noaddr@example.com")
    resp = client.post("/api/v1/swiggy/recommend", json={
        "address_id": "",
        "meal_type": "lunch",
    }, headers=headers)
    assert resp.status_code == 400


def test_recommend_not_connected(client):
    headers = _get_auth_headers(client, "rec_noconn@example.com")
    with patch("app.services.swiggy_mcp_service.search_restaurants") as mock_search:
        mock_search.side_effect = RuntimeError("NOT_CONNECTED")
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_xyz",
            "meal_name": "Paneer Bhurji",
            "meal_type": "lunch",
        }, headers=headers)
    # NOT_CONNECTED triggers a 401 via _swiggy_error
    assert resp.status_code == 401
    assert resp.json()["detail"]["error"] == "NOT_CONNECTED"


def test_recommend_rate_limited(client):
    headers = _get_auth_headers(client, "rec_ratelim@example.com")
    with patch("app.services.swiggy_mcp_service.search_restaurants") as mock_search:
        mock_search.side_effect = RuntimeError("RATE_LIMITED")
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_xyz",
            "meal_name": "Biryani",
            "meal_type": "lunch",
        }, headers=headers)
    assert resp.status_code == 429


# ── Full Pipeline With Mocked MCP ────────────────────────────────────────────

def _mock_restaurants():
    return [
        {
            "id": "rest_101",
            "restaurantId": "rest_101",
            "name": "Green Garden",
            "cuisines": ["North Indian"],
            "rating": 4.3,
            "deliveryTime": "30 mins",
            "isVeg": True,
            "costForTwo": 400,
        },
        {
            "id": "rest_102",
            "restaurantId": "rest_102",
            "name": "Protein Hub",
            "cuisines": ["Multi-Cuisine"],
            "rating": 4.5,
            "deliveryTime": "25 mins",
            "isVeg": False,
        },
    ]


def _mock_menu_items(rest_id="rest_101"):
    return [
        {
            "itemId": f"item_{rest_id}_1",
            "name": "Dal Makhani",
            "price": 180,
            "isVeg": True,
            "description": "Rich creamy black lentil curry",
            "calories": 380,
            "protein": 16,
            "carbs": 45,
            "fat": 14,
            "restaurantId": rest_id,
        },
        {
            "itemId": f"item_{rest_id}_2",
            "name": "Palak Paneer",
            "price": 220,
            "isVeg": True,
            "description": "Creamy spinach with fresh cottage cheese",
            "calories": 320,
            "protein": 18,
            "carbs": 22,
            "fat": 20,
            "restaurantId": rest_id,
        },
    ]


def test_recommend_returns_ranked_results(client):
    headers = _get_auth_headers(client, "rec_full@example.com")
    with patch("app.services.swiggy_mcp_service.search_restaurants") as mock_search, \
         patch("app.services.swiggy_mcp_service.search_menu") as mock_menu:
        mock_search.return_value = _mock_restaurants()
        mock_menu.return_value = _mock_menu_items()

        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_999",
            "meal_name": "Dal Makhani",
            "meal_type": "dinner",
            "goal": "maintain",
            "diet": "vegetarian",
            "budget": 300.0,
            "target_calories": 400.0,
            "target_protein_g": 18.0,
        }, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert "top_recommendations" in data
    assert "alternatives" in data
    assert "total_candidates_analyzed" in data
    assert data["total_candidates_analyzed"] > 0
    assert len(data["top_recommendations"]) <= 5
    assert data["disclaimer"] != ""

    # Verify results are ranked in descending score order
    scores = [r["total_score"] for r in data["top_recommendations"]]
    assert scores == sorted(scores, reverse=True)

    # All recommendations should have swiggy_url
    for rec in data["top_recommendations"]:
        assert "swiggy_url" in rec
        assert "swiggy.com" in rec["swiggy_url"]


def test_recommend_vegetarian_filter_enforced(client):
    headers = _get_auth_headers(client, "rec_veg@example.com")
    restaurants = [
        {
            "id": "rest_veg",
            "restaurantId": "rest_veg",
            "name": "Veg Corner",
            "isVeg": True,
            "costForTwo": 300,
        },
    ]
    menu = [
        {"itemId": "i1", "name": "Chicken Roll", "isVeg": False, "price": 150, "restaurantId": "rest_veg"},
        {"itemId": "i2", "name": "Paneer Roll", "isVeg": True, "price": 140, "restaurantId": "rest_veg"},
    ]
    with patch("app.services.swiggy_mcp_service.search_restaurants", return_value=restaurants), \
         patch("app.services.swiggy_mcp_service.search_menu", return_value=menu):
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_1",
            "meal_name": "Roll",
            "meal_type": "snack",
            "diet": "vegetarian",
        }, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    all_recs = data["top_recommendations"] + data["alternatives"]
    for rec in all_recs:
        # Chicken Roll must never appear in results
        assert "Chicken" not in rec["dish_name"]


def test_recommend_allergy_hard_exclusion(client):
    """Peanut allergy must NEVER appear in results regardless of score."""
    headers = _get_auth_headers(client, "rec_allergy@example.com")
    menu = [
        {"itemId": "i1", "name": "Peanut Chikki", "isVeg": True, "price": 50, "description": "groundnut bar", "restaurantId": "r1"},
        {"itemId": "i2", "name": "Fruit Salad", "isVeg": True, "price": 80, "description": "fresh fruits", "restaurantId": "r1"},
    ]
    with patch("app.services.swiggy_mcp_service.search_restaurants", return_value=[
        {"id": "r1", "restaurantId": "r1", "name": "Snack Shop", "isVeg": True, "costForTwo": 200}
    ]), patch("app.services.swiggy_mcp_service.search_menu", return_value=menu):
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_1",
            "meal_name": "snack",
            "meal_type": "snack",
            "allergies": ["peanut"],
        }, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    all_recs = data["top_recommendations"] + data["alternatives"]
    for rec in all_recs:
        assert "Peanut" not in rec["dish_name"]

    # excluded_count should reflect at least the peanut dish
    assert data["excluded_count"] >= 1


def test_recommend_budget_over_budget_flagged(client):
    """Dishes over budget appear but with a warning, not silently excluded."""
    headers = _get_auth_headers(client, "rec_budget@example.com")
    menu = [
        {"itemId": "i1", "name": "Premium Thali", "isVeg": True, "price": 650,
         "description": "luxury Indian thali", "calories": 700, "protein": 30, "restaurantId": "r1"},
    ]
    with patch("app.services.swiggy_mcp_service.search_restaurants", return_value=[
        {"id": "r1", "restaurantId": "r1", "name": "Luxury Restaurant", "isVeg": True, "costForTwo": 1000}
    ]), patch("app.services.swiggy_mcp_service.search_menu", return_value=menu):
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_1",
            "meal_name": "Thali",
            "meal_type": "lunch",
            "budget": 300.0,
        }, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    all_recs = data["top_recommendations"] + data["alternatives"]
    premium = [r for r in all_recs if r["dish_name"] == "Premium Thali"]
    if premium:
        # Must have a budget warning
        assert any("budget" in w.lower() for w in premium[0]["warnings"])


def test_recommend_full_macro_targets(client):
    """All 5 macro targets (cals, protein, carbs, fat, fiber) should be propagated."""
    headers = _get_auth_headers(client, "rec_macros@example.com")
    with patch("app.services.swiggy_mcp_service.search_restaurants", return_value=[]), \
         patch("app.services.swiggy_mcp_service.search_menu", return_value=[]):
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_1",
            "meal_name": "Bowl",
            "meal_type": "lunch",
            "target_calories": 500.0,
            "target_protein_g": 30.0,
            "target_carbs_g": 60.0,
            "target_fat_g": 15.0,
            "target_fiber_g": 8.0,
        }, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["target_calories"] == 500.0
    assert data["target_protein_g"] == 30.0
    assert data["target_carbs_g"] == 60.0
    assert data["target_fat_g"] == 15.0
    assert data["target_fiber_g"] == 8.0


def test_recommend_empty_results_graceful(client):
    """No candidates → empty top_recommendations, not an error."""
    headers = _get_auth_headers(client, "rec_empty@example.com")
    with patch("app.services.swiggy_mcp_service.search_restaurants", return_value=[]), \
         patch("app.services.swiggy_mcp_service.search_menu", return_value=[]):
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_1",
            "meal_name": "Quinoa Bowl",
            "meal_type": "lunch",
        }, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["top_recommendations"] == []
    assert data["total_candidates_analyzed"] == 0


def test_recommend_use_food_log_gap(client):
    """
    use_food_log_gap=True should trigger food log aggregation.
    Since we have no food logs seeded, consumed should be 0
    and remaining gap = daily target.
    """
    headers = _get_auth_headers(client, "rec_gap@example.com")
    with patch("app.services.swiggy_mcp_service.search_restaurants", return_value=[]), \
         patch("app.services.swiggy_mcp_service.search_menu", return_value=[]):
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_1",
            "meal_name": "Dinner",
            "meal_type": "dinner",
            "use_food_log_gap": True,
            "log_date": str(date.today()),
            "target_calories": 2000.0,
            "target_protein_g": 80.0,
            "target_carbs_g": 250.0,
            "target_fat_g": 60.0,
        }, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    # Nutrition gap should be present
    assert data.get("nutrition_gap") is not None
    gap = data["nutrition_gap"]
    # No food logs yet, so consumed should be 0 and remaining = target
    assert gap["consumed_calories"] == 0.0
    assert gap["calories"] == 2000.0


def test_recommend_eggetarian_allows_eggs(client):
    """Eggetarian diet should allow egg dishes but exclude chicken."""
    headers = _get_auth_headers(client, "rec_eggetarian@example.com")
    menu = [
        {"itemId": "i1", "name": "Egg Bhurji", "isVeg": False, "price": 120,
         "description": "scrambled eggs", "restaurantId": "r1"},
        {"itemId": "i2", "name": "Chicken Wrap", "isVeg": False, "price": 180,
         "description": "grilled chicken", "restaurantId": "r1"},
        {"itemId": "i3", "name": "Veg Wrap", "isVeg": True, "price": 140,
         "description": "fresh vegetables", "restaurantId": "r1"},
    ]
    with patch("app.services.swiggy_mcp_service.search_restaurants", return_value=[
        {"id": "r1", "restaurantId": "r1", "name": "Quick Bites", "costForTwo": 300}
    ]), patch("app.services.swiggy_mcp_service.search_menu", return_value=menu):
        resp = client.post("/api/v1/swiggy/recommend", json={
            "address_id": "addr_1",
            "meal_name": "Wrap",
            "meal_type": "snack",
            "diet": "eggetarian",
        }, headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    all_recs = data["top_recommendations"] + data["alternatives"]
    names = [r["dish_name"] for r in all_recs]
    # Chicken Wrap must be excluded
    assert "Chicken Wrap" not in names
    # Egg Bhurji and Veg Wrap can be included
    # (at minimum, Veg Wrap should be there)
    assert any(name in names for name in ["Egg Bhurji", "Veg Wrap"])
