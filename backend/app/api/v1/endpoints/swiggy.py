"""
Swiggy MCP integration endpoints for HealthMate AI.

Routes:
  GET  /api/v1/swiggy/status           – check if current user has connected Swiggy
  GET  /api/v1/swiggy/auth/start       – begin OAuth 2.1 + PKCE flow
  GET  /api/v1/swiggy/auth/callback    – OAuth redirect URI (handles code exchange)
  DELETE /api/v1/swiggy/disconnect     – revoke Swiggy session
  GET  /api/v1/swiggy/addresses        – fetch user's saved delivery addresses
  POST /api/v1/swiggy/search-restaurants  – search restaurants matching a meal
  POST /api/v1/swiggy/search-menu      – search a specific restaurant's menu
  POST /api/v1/swiggy/recommend        – Smart Nutrition Search Agent: full ranked recommendations

All MCP and OAuth calls stay server-side.
No tokens are ever sent to the React frontend.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_active_user, get_db
from app.models.user import User
from app.models.profile import UserProfile as UserProfileModel
from app.schemas.food_recommendation import (
    FoodRecommendationRequest,
    FoodRecommendationResponse,
    NutritionGap,
)
from app.services import swiggy_mcp_service as svc
from app.services import food_recommendation_service as rec_svc
from app.services import nutrition_gap_service as gap_svc

router = APIRouter()


# ── Schemas ──────────────────────────────────────────────────────────────────

class RestaurantSearchRequest(BaseModel):
    address_id: str = Field(..., description="Address ID returned by /addresses")
    meal_name: str = Field(..., description="Name of the planned meal")
    meal_type: str = Field(..., description="breakfast | lunch | dinner | snack")
    vegetarian: bool = Field(False, description="Restrict to vegetarian options")
    diet_preference: Optional[str] = Field(None, description="vegetarian | vegan | non-vegetarian")


class MenuSearchRequest(BaseModel):
    address_id: str
    restaurant_id: str = Field(..., description="Restaurant ID from search results")
    meal_name: str


# ── Helpers ───────────────────────────────────────────────────────────────────

def _is_veg(prefs: Optional[str]) -> bool:
    if prefs:
        return prefs.lower() in ("vegetarian", "vegan")
    return False


def _swiggy_error(exc: RuntimeError) -> HTTPException:
    msg = str(exc)
    if msg == "NOT_CONNECTED":
        return HTTPException(
            status_code=401,
            detail={
                "error": "NOT_CONNECTED",
                "message": "Connect your Swiggy account first.",
            },
        )
    if msg == "RATE_LIMITED":
        return HTTPException(
            status_code=429,
            detail={"error": "RATE_LIMITED", "message": "Swiggy API rate limit hit. Try again shortly."},
        )
    return HTTPException(status_code=502, detail={"error": "MCP_ERROR", "message": msg})


# ── Routes ───────────────────────────────────────────────────────────────────

@router.get("/status")
def swiggy_status(
    current_user: User = Depends(get_current_active_user),
):
    """Return whether the current HealthMate user has a connected Swiggy account."""
    return svc.get_connection_status(current_user.id)


@router.get("/auth/start")
def swiggy_auth_start(
    current_user: User = Depends(get_current_active_user),
):
    """
    Begin the Swiggy OAuth 2.1 + PKCE flow.
    Returns the Swiggy authorization URL for the frontend to open.
    """
    try:
        url = svc.build_authorization_url(current_user.id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"authorization_url": url}


@router.get("/auth/callback")
def swiggy_auth_callback(
    code: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    error: Optional[str] = Query(None),
    error_description: Optional[str] = Query(None),
):
    """
    OAuth 2.1 redirect URI. Swiggy redirects the user's browser here after login.
    Exchanges the authorization code for tokens using the stored PKCE verifier.
    Does NOT require a Bearer token dependency, because browser top-level redirects
    do not carry Authorization headers. Security is enforced via single-use PKCE state.
    """
    if error or not code or not state:
        # User denied access or Swiggy returned an error
        frontend_url = "http://localhost:5173/meal-plan?swiggy=denied"
        return RedirectResponse(url=frontend_url)

    try:
        svc.handle_oauth_callback(code=code, state=state)
    except (ValueError, RuntimeError):
        frontend_url = "http://localhost:5173/meal-plan?swiggy=error"
        return RedirectResponse(url=frontend_url)

    # Redirect the browser back to the meal plan page with a success flag
    frontend_url = "http://localhost:5173/meal-plan?swiggy=connected"
    return RedirectResponse(url=frontend_url)


@router.delete("/disconnect")
def swiggy_disconnect(
    current_user: User = Depends(get_current_active_user),
):
    """Revoke the current user's Swiggy session."""
    svc.disconnect(current_user.id)
    return {"message": "Swiggy account disconnected."}


@router.get("/addresses")
def swiggy_addresses(
    current_user: User = Depends(get_current_active_user),
):
    """
    Fetch the user's saved Swiggy delivery addresses via the MCP get_addresses tool.
    Returns the raw address list as returned by Swiggy (no fabrication).
    """
    try:
        addresses = svc.get_addresses(current_user.id)
    except RuntimeError as exc:
        raise _swiggy_error(exc) from exc

    return {
        "addresses": addresses,
        "count": len(addresses),
        "note": "Select an address ID to use for restaurant search.",
    }


@router.post("/search-restaurants")
def swiggy_search_restaurants(
    body: RestaurantSearchRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Search Swiggy restaurants matching the planned meal.
    Uses the real address_id from the /addresses endpoint.
    Results contain only fields actually provided by Swiggy.
    """
    if not body.address_id.strip():
        raise HTTPException(status_code=400, detail="address_id must not be empty.")
    if not body.meal_name.strip():
        raise HTTPException(status_code=400, detail="meal_name must not be empty.")

    is_veg = body.vegetarian or _is_veg(body.diet_preference)

    try:
        restaurants = svc.search_restaurants(
            user_id=current_user.id,
            address_id=body.address_id,
            query=body.meal_name,
            vegetarian=is_veg,
        )
    except RuntimeError as exc:
        raise _swiggy_error(exc) from exc

    return {
        "query": body.meal_name,
        "address_id": body.address_id,
        "vegetarian_filter": is_veg,
        "restaurants": restaurants,
        "count": len(restaurants),
        "disclaimer": (
            "Restaurant availability, prices, ratings, and delivery times are "
            "provided directly by Swiggy and may change at any time."
        ),
    }


@router.post("/search-menu")
def swiggy_search_menu(
    body: MenuSearchRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Search a specific restaurant's menu for items matching the planned meal.
    Falls back gracefully if the search_menu MCP tool is unavailable.
    """
    try:
        items = svc.search_menu(
            user_id=current_user.id,
            restaurant_id=body.restaurant_id,
            query=body.meal_name,
            address_id=body.address_id,
        )
    except RuntimeError as exc:
        raise _swiggy_error(exc) from exc

    return {
        "restaurant_id": body.restaurant_id,
        "query": body.meal_name,
        "items": items,
        "count": len(items),
        "disclaimer": "Prices and item availability reflect real-time Swiggy data.",
    }


@router.post("/recommend", response_model=FoodRecommendationResponse)
def swiggy_recommend(
    body: FoodRecommendationRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Smart Nutrition Search Agent.

    Full pipeline:
    1. Accepts user's nutritional targets (calories, protein, carbs, fat, fiber)
    2. If use_food_log_gap=True, computes the remaining nutrition from today's food log
    3. Generates queries and fetches live Swiggy restaurant/menu data via MCP
    4. Scores each dish using a 5-dimension nutrition-matching algorithm
    5. Returns the top 5 ranked dishes with explanation, warnings, and Swiggy links

    Hard exclusions (never negotiable):
    - Allergens specified in request.allergies or user profile
    - Dietary preference violations (vegetarian, vegan, eggetarian, non-vegetarian)

    All data comes from the live Swiggy Food MCP server.
    Nutritional scores are flagged as provisional when the restaurant
    does not publish verified lab nutrition.
    """
    if not body.address_id.strip():
        raise HTTPException(status_code=400, detail="address_id must not be empty.")

    # Load user profile for supplemental preferences
    user_profile = db.query(UserProfileModel).filter(
        UserProfileModel.user_id == current_user.id
    ).first()

    # Compute remaining nutrition gap from food logs if requested
    nutrition_gap: Optional[NutritionGap] = None
    if body.use_food_log_gap:
        try:
            log_date_parsed = (
                date.fromisoformat(body.log_date) if body.log_date else date.today()
            )
            # Determine daily targets: request overrides profile which overrides None
            daily_cals = (
                body.target_calories
                or (user_profile.target_calories if user_profile else None)
            )
            daily_protein = (
                body.target_protein_g
                or (user_profile.target_protein_g if user_profile else None)
            )
            daily_carbs = (
                body.target_carbs_g
                or (user_profile.target_carbs_g if user_profile else None)
            )
            daily_fat = (
                body.target_fat_g
                or (user_profile.target_fat_g if user_profile else None)
            )
            daily_fiber = body.target_fiber_g

            nutrition_gap = gap_svc.calculate_nutrition_gap(
                db=db,
                user_id=current_user.id,
                log_date=log_date_parsed,
                daily_target_calories=daily_cals,
                daily_target_protein_g=daily_protein,
                daily_target_carbs_g=daily_carbs,
                daily_target_fat_g=daily_fat,
                daily_target_fiber_g=daily_fiber,
            )
        except Exception as exc:
            # Gap calculation failure is non-fatal; proceed without gap
            import structlog
            logger = structlog.get_logger(__name__)
            logger.warning("nutrition_gap_calculation_failed", error=str(exc)[:150])

    # Run the recommendation pipeline
    try:
        response = rec_svc.get_recommendations_for_meal(
            user_id=current_user.id,
            request=body,
            user_profile=user_profile,
            planned_item=None,
            nutrition_gap=nutrition_gap,
        )
    except RuntimeError as exc:
        raise _swiggy_error(exc) from exc

    return response
