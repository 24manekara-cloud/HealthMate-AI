"""
Node: load_profile – fetch user profile, recent food logs, generated meal history,
and user feedback from DB to construct a rich dynamic behavioral profile.
"""
from datetime import date, timedelta
from typing import Any, Dict, List

from sqlalchemy.orm import Session, joinedload

from app.ai.graphs.meal_plan_state import MealPlanState
from app.db.session import SessionLocal
from app.models.food_log import FoodLog
from app.models.meal_plan import MealFeedback, MealPlan, MealPlanItem
from app.models.profile import UserProfile
from app.services.meal_personalization_service import build_user_behavior_profile


def load_profile_node(state: MealPlanState) -> Dict[str, Any]:
    """Load user profile, meal history, and feedback, then build dynamic behavior profile."""
    db_provided = state.get("db")
    db: Session = db_provided if db_provided is not None else SessionLocal()
    try:
        user_id = state["user_id"]
        profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()

        # 1. Recent 14-day food logs (for actual consumption data)
        cutoff_date = date.today() - timedelta(days=14)
        recent_logs = (
            db.query(FoodLog)
            .filter(
                FoodLog.user_id == user_id,
                FoodLog.logged_date >= cutoff_date,
            )
            .order_by(FoodLog.logged_date.desc())
            .limit(50)
            .all()
        )

        # 2. Recent generated meal plans with items
        recent_plans_records = (
            db.query(MealPlan)
            .options(joinedload(MealPlan.items))
            .filter(
                MealPlan.user_id == user_id,
                MealPlan.plan_date >= cutoff_date,
            )
            .order_by(MealPlan.plan_date.desc())
            .limit(30)
            .all()
        )

        # 3. User feedback records
        feedback_records_raw = (
            db.query(MealFeedback)
            .filter(MealFeedback.user_id == user_id)
            .order_by(MealFeedback.created_at.desc())
            .limit(50)
            .all()
        )

        # Format profile dict
        profile_dict = (
            {
                "full_name": profile.full_name,
                "age": profile.age,
                "gender": profile.gender,
                "height_cm": profile.height_cm,
                "weight_kg": profile.weight_kg,
                "goal": profile.goal,
                "activity_level": profile.activity_level,
                "target_calories": profile.target_calories,
                "dietary_preferences": profile.dietary_preferences or [],
                "allergies": profile.allergies or [],
                "disliked_foods": profile.disliked_foods or [],
                "target_protein_g": profile.target_protein_g,
                "target_carbs_g": profile.target_carbs_g,
                "target_fat_g": profile.target_fat_g,
                "target_fiber_g": getattr(profile, "target_fiber_g", None),
                "country": state.get("country") or getattr(profile, "country", None),
                "region": state.get("region") or getattr(profile, "region", None),
                "preferred_cuisines": state.get("preferred_cuisines") or getattr(profile, "preferred_cuisines", []) or [],
                "favorite_ingredients": getattr(profile, "favorite_ingredients", []) or [],
                "cultural_restrictions": state.get("cultural_restrictions") or getattr(profile, "cultural_restrictions", []) or [],
                "spice_level": state.get("spice_level") or getattr(profile, "spice_level", "medium"),
                "budget_per_day": state.get("budget") or getattr(profile, "budget_per_day", None),
                "cooking_time_preference": getattr(profile, "cooking_time_preference", None),
                "food_source_preference": state.get("food_source_preference") or getattr(profile, "food_source_preference", "home_cooked"),
            }
            if profile
            else {
                "country": state.get("country"),
                "region": state.get("region"),
                "preferred_cuisines": state.get("preferred_cuisines", []),
                "cultural_restrictions": state.get("cultural_restrictions", []),
                "spice_level": state.get("spice_level", "medium"),
                "dietary_preferences": [],
                "allergies": [],
                "disliked_foods": [],
            }
        )

        missing_fields = []
        if not profile_dict.get("country"):
            missing_fields.append("country")

        logs_list = [
            {
                "food_name": log.food_name,
                "meal_type": log.meal_type,
                "calories": log.calories,
                "logged_date": str(log.logged_date),
            }
            for log in recent_logs
        ]

        plans_list = [
            {
                "id": p.id,
                "plan_date": str(p.plan_date),
                "status": p.status or "generated",
                "rating": p.rating,
                "is_favorite": p.is_favorite or False,
                "items": [
                    {
                        "food_name": item.food_name,
                        "meal_type": item.meal_type,
                        "cuisine": item.cuisine,
                        "primary_protein": item.primary_protein,
                        "cooking_method": item.cooking_method,
                        "fingerprint": item.fingerprint,
                        "calories": item.calories,
                    }
                    for item in p.items
                ],
            }
            for p in recent_plans_records
        ]

        feedback_list = [
            {
                "meal_plan_id": fb.meal_plan_id,
                "feedback_type": fb.feedback_type,
                "rating": fb.rating,
                "comment": fb.comment,
            }
            for fb in feedback_records_raw
        ]

        # 4. Construct behavior profile
        behavior_profile = build_user_behavior_profile(
            user_id=user_id,
            user_profile=profile_dict,
            recent_meal_plans=plans_list,
            recent_food_logs=logs_list,
            feedback_records=feedback_list,
        )

        return {
            "user_profile": profile_dict,
            "missing_fields": missing_fields,
            "recent_food_logs": logs_list,
            "recent_meal_plans": plans_list,
            "feedback_records": feedback_list,
            "behavior_profile": behavior_profile,
        }
    finally:
        if db_provided is None:
            db.close()
