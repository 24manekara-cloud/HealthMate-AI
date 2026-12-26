"""
Nutrition summary endpoints – daily totals and progress range queries.
"""
from datetime import date
from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_active_user, get_db
from app.models.food_log import FoodLog
from app.models.user import User
from app.schemas.meal_plan import NutritionSummaryRead, NutritionInsightsRead

router = APIRouter()


@router.get("/daily", response_model=NutritionSummaryRead)
def get_daily_summary(
    log_date: date = Query(..., description="Date to summarize (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Aggregate food logs for a single day."""
    row = (
        db.query(
            func.coalesce(func.sum(FoodLog.calories), 0).label("total_calories"),
            func.coalesce(func.sum(FoodLog.protein_g), 0).label("total_protein_g"),
            func.coalesce(func.sum(FoodLog.carbs_g), 0).label("total_carbs_g"),
            func.coalesce(func.sum(FoodLog.fat_g), 0).label("total_fat_g"),
            func.coalesce(func.sum(FoodLog.fiber_g), 0).label("total_fiber_g"),
            func.coalesce(func.sum(FoodLog.sugar_g), 0).label("total_sugar_g"),
            func.coalesce(func.sum(FoodLog.sodium_mg), 0).label("total_sodium_mg"),
        )
        .filter(FoodLog.user_id == current_user.id, FoodLog.logged_date == log_date)
        .one()
    )
    return NutritionSummaryRead(
        log_date=log_date,
        total_calories=row.total_calories,
        total_protein_g=row.total_protein_g,
        total_carbs_g=row.total_carbs_g,
        total_fat_g=row.total_fat_g,
        total_fiber_g=row.total_fiber_g,
        total_sugar_g=row.total_sugar_g,
        total_sodium_mg=row.total_sodium_mg,
    )


@router.get("/range", response_model=List[NutritionSummaryRead])
def get_range_summary(
    start_date: date = Query(...),
    end_date: date = Query(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Aggregate food logs grouped by day over a date range (for charts)."""
    rows = (
        db.query(
            FoodLog.logged_date.label("log_date"),
            func.coalesce(func.sum(FoodLog.calories), 0).label("total_calories"),
            func.coalesce(func.sum(FoodLog.protein_g), 0).label("total_protein_g"),
            func.coalesce(func.sum(FoodLog.carbs_g), 0).label("total_carbs_g"),
            func.coalesce(func.sum(FoodLog.fat_g), 0).label("total_fat_g"),
            func.coalesce(func.sum(FoodLog.fiber_g), 0).label("total_fiber_g"),
            func.coalesce(func.sum(FoodLog.sugar_g), 0).label("total_sugar_g"),
            func.coalesce(func.sum(FoodLog.sodium_mg), 0).label("total_sodium_mg"),
        )
        .filter(
            FoodLog.user_id == current_user.id,
            FoodLog.logged_date >= start_date,
            FoodLog.logged_date <= end_date,
        )
        .group_by(FoodLog.logged_date)
        .order_by(FoodLog.logged_date)
        .all()
    )
    return [
        NutritionSummaryRead(
            log_date=r.log_date,
            total_calories=r.total_calories,
            total_protein_g=r.total_protein_g,
            total_carbs_g=r.total_carbs_g,
            total_fat_g=r.total_fat_g,
            total_fiber_g=r.total_fiber_g,
            total_sugar_g=r.total_sugar_g,
            total_sodium_mg=r.total_sodium_mg,
        )
        for r in rows
    ]


@router.get("/insights", response_model=NutritionInsightsRead)
def get_nutrition_insights(
    days: int = Query(14, ge=7, le=90, description="Period in days to analyze"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Generate personalized AI nutrition insights based on logged meals,
    targets, and trend analysis.
    """
    from datetime import timedelta
    from app.models.profile import UserProfile
    from app.services.insights_service import generate_nutrition_insights

    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)

    # Fetch daily summaries
    rows = (
        db.query(
            FoodLog.logged_date.label("log_date"),
            func.coalesce(func.sum(FoodLog.calories), 0).label("total_calories"),
            func.coalesce(func.sum(FoodLog.protein_g), 0).label("total_protein_g"),
            func.coalesce(func.sum(FoodLog.carbs_g), 0).label("total_carbs_g"),
            func.coalesce(func.sum(FoodLog.fat_g), 0).label("total_fat_g"),
        )
        .filter(
            FoodLog.user_id == current_user.id,
            FoodLog.logged_date >= start_date,
            FoodLog.logged_date <= end_date,
        )
        .group_by(FoodLog.logged_date)
        .order_by(FoodLog.logged_date)
        .all()
    )

    daily_dicts = [
        {
            "log_date": str(r.log_date),
            "total_calories": float(r.total_calories),
            "total_protein_g": float(r.total_protein_g),
            "total_carbs_g": float(r.total_carbs_g),
            "total_fat_g": float(r.total_fat_g),
        }
        for r in rows
    ]

    # Recent food names
    recent_logs = (
        db.query(FoodLog.food_name)
        .filter(
            FoodLog.user_id == current_user.id,
            FoodLog.logged_date >= start_date,
        )
        .distinct()
        .limit(20)
        .all()
    )
    food_names = [f[0] for f in recent_logs]

    return generate_nutrition_insights(profile, daily_dicts, food_names, days)


@router.post("/seed-sample")
def seed_sample_food_logs(
    days: int = Query(7, ge=3, le=14),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Development/testing endpoint: seeds realistic food logs for the past N days
    so reviewers can test the charts immediately with real database data.
    """
    from datetime import timedelta
    import random

    sample_meals = [
        {"name": "Avocado & Poached Egg Toast", "type": "breakfast", "cal": 380, "p": 16, "c": 32, "f": 22},
        {"name": "Greek Yogurt with Berries & Honey", "type": "breakfast", "cal": 290, "p": 22, "c": 36, "f": 5},
        {"name": "Steel-Cut Oats with Chia Seeds", "type": "breakfast", "cal": 340, "p": 12, "c": 54, "f": 9},
        {"name": "Grilled Chicken Quinoa Bowl", "type": "lunch", "cal": 560, "p": 44, "c": 52, "f": 18},
        {"name": "Mediterranean Tuna Salad Wrap", "type": "lunch", "cal": 480, "p": 38, "c": 42, "f": 16},
        {"name": "Tofu Edamame Crunch Bowl", "type": "lunch", "cal": 490, "p": 28, "c": 46, "f": 20},
        {"name": "Baked Salmon with Roasted Sweet Potato", "type": "dinner", "cal": 620, "p": 46, "c": 48, "f": 26},
        {"name": "Lean Turkey Chili with Black Beans", "type": "dinner", "cal": 530, "p": 42, "c": 45, "f": 17},
        {"name": "Stir-Fried Veggies with Tempeh & Brown Rice", "type": "dinner", "cal": 510, "p": 30, "c": 58, "f": 16},
        {"name": "Handful of Mixed Almonds & Walnuts", "type": "snack", "cal": 180, "p": 6, "c": 6, "f": 16},
        {"name": "Whey Protein Shake with Almond Milk", "type": "snack", "cal": 210, "p": 28, "c": 8, "f": 4},
    ]

    today = date.today()
    created_count = 0

    for i in range(days):
        d = today - timedelta(days=i)
        # Check if already logged on this day
        exists = db.query(FoodLog).filter(FoodLog.user_id == current_user.id, FoodLog.logged_date == d).first()
        if exists:
            continue

        # Pick breakfast, lunch, dinner, snack with slight realistic variance
        b = random.choice([m for m in sample_meals if m["type"] == "breakfast"])
        l = random.choice([m for m in sample_meals if m["type"] == "lunch"])
        din = random.choice([m for m in sample_meals if m["type"] == "dinner"])
        s = random.choice([m for m in sample_meals if m["type"] == "snack"])

        for meal in [b, l, din, s]:
            var = random.uniform(0.95, 1.05)
            db.add(FoodLog(
                user_id=current_user.id,
                food_name=meal["name"],
                meal_type=meal["type"],
                quantity=1,
                unit="serving",
                calories=round(meal["cal"] * var, 1),
                protein_g=round(meal["p"] * var, 1),
                carbs_g=round(meal["c"] * var, 1),
                fat_g=round(meal["f"] * var, 1),
                logged_date=d,
            ))
            created_count += 1

    db.commit()
    return {"message": f"Successfully seeded {created_count} sample meal logs across {days} days.", "created_entries": created_count}


@router.delete("/clear-all")
def clear_all_food_logs(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Clear all food logs for current user (useful to re-test empty states)."""
    count = db.query(FoodLog).filter(FoodLog.user_id == current_user.id).delete()
    db.commit()
    return {"message": f"Deleted {count} food log entries.", "deleted_count": count}

