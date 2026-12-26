"""
Nutrition Gap Service – Calculate remaining daily nutritional requirements.

Given a user's daily targets and what they have already consumed (from food logs),
compute the remaining nutrition gap they need to fill for the day.

Usage:
    gap = calculate_nutrition_gap(
        db=db,
        user_id=current_user.id,
        log_date=date.today(),
        daily_target_calories=2000,
        daily_target_protein_g=80,
        daily_target_carbs_g=250,
        daily_target_fat_g=60,
    )
"""
from __future__ import annotations

from datetime import date
from typing import Optional

import structlog
from sqlalchemy.orm import Session

from app.models.food_log import FoodLog
from app.schemas.food_recommendation import NutritionGap

logger = structlog.get_logger(__name__)


def get_consumed_today(db: Session, user_id: int, log_date: date) -> dict:
    """
    Aggregate nutritional totals from all food log entries for the given user and date.
    Returns a dict with keys: calories, protein_g, carbs_g, fat_g, fiber_g.
    """
    logs = (
        db.query(FoodLog)
        .filter(FoodLog.user_id == user_id, FoodLog.logged_date == log_date)
        .all()
    )

    totals = {
        "calories": 0.0,
        "protein_g": 0.0,
        "carbs_g": 0.0,
        "fat_g": 0.0,
        "fiber_g": 0.0,
    }

    for log in logs:
        totals["calories"] += log.calories or 0.0
        totals["protein_g"] += log.protein_g or 0.0
        totals["carbs_g"] += log.carbs_g or 0.0
        totals["fat_g"] += log.fat_g or 0.0
        totals["fiber_g"] += log.fiber_g or 0.0

    logger.info(
        "nutrition_consumed_fetched",
        user_id=user_id,
        log_date=str(log_date),
        log_count=len(logs),
        consumed_calories=round(totals["calories"], 1),
        consumed_protein_g=round(totals["protein_g"], 1),
    )
    return totals


def calculate_nutrition_gap(
    db: Session,
    user_id: int,
    log_date: date,
    daily_target_calories: Optional[float] = None,
    daily_target_protein_g: Optional[float] = None,
    daily_target_carbs_g: Optional[float] = None,
    daily_target_fat_g: Optional[float] = None,
    daily_target_fiber_g: Optional[float] = None,
) -> NutritionGap:
    """
    Compute the remaining nutrition targets for the day.

    Remaining = max(0, daily_target - already_consumed)

    If a target is None (not set by the user), the gap for that macro is also None
    (meaning "no constraint") and is not factored into scoring.

    Never invents targets. If consumed > target, remaining = 0 (never negative).
    """
    consumed = get_consumed_today(db=db, user_id=user_id, log_date=log_date)

    def remaining(target: Optional[float], consumed_val: float) -> Optional[float]:
        if target is None:
            return None
        return max(0.0, round(target - consumed_val, 1))

    gap = NutritionGap(
        calories=remaining(daily_target_calories, consumed["calories"]),
        protein_g=remaining(daily_target_protein_g, consumed["protein_g"]),
        carbs_g=remaining(daily_target_carbs_g, consumed["carbs_g"]),
        fat_g=remaining(daily_target_fat_g, consumed["fat_g"]),
        fiber_g=remaining(daily_target_fiber_g, consumed["fiber_g"]),
        consumed_calories=round(consumed["calories"], 1),
        consumed_protein_g=round(consumed["protein_g"], 1),
        consumed_carbs_g=round(consumed["carbs_g"], 1),
        consumed_fat_g=round(consumed["fat_g"], 1),
        consumed_fiber_g=round(consumed["fiber_g"], 1),
        daily_target_calories=daily_target_calories,
        daily_target_protein_g=daily_target_protein_g,
        daily_target_carbs_g=daily_target_carbs_g,
        daily_target_fat_g=daily_target_fat_g,
    )

    logger.info(
        "nutrition_gap_calculated",
        user_id=user_id,
        log_date=str(log_date),
        remaining_calories=gap.calories,
        remaining_protein_g=gap.protein_g,
        remaining_carbs_g=gap.carbs_g,
        remaining_fat_g=gap.fat_g,
    )
    return gap
