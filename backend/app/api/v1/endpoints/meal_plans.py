"""
Meal plan endpoints – AI generation, listing, what-if simulator,
and behavioral feedback loops.
"""
import uuid
from datetime import date, datetime, timezone, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_active_user, get_db
from app.models.meal_plan import MealFeedback, MealPlan, MealPlanItem, UserPreferenceProfile
from app.models.user import User
from app.schemas.meal_plan import (
    MealFeedbackRead,
    MealPlanFeedbackRequest,
    MealPlanGenerateRequest,
    MealPlanItemSwapRequest,
    MealPlanRead,
    UserPreferenceProfileRead,
    WhatIfSimulatorRequest,
    WhatIfSimulatorResponse,
)
from app.ai.graphs.meal_plan_graph import meal_plan_graph
from app.services.what_if_service import run_what_if_simulation

router = APIRouter()


@router.post(
    "/generate",
    response_model=MealPlanRead,
    status_code=status.HTTP_201_CREATED,
)
def generate_meal_plan(
    body: MealPlanGenerateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Invoke the LangGraph workflow to generate a personalized, variety-aware meal plan.
    Balances user nutrition targets, behavioral history, and duplicate prevention.
    """
    # Rapid duplicate click guard (idempotency within 2 seconds for exact same user & date)
    recent_identical = (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(
            MealPlan.user_id == current_user.id,
            MealPlan.plan_date == body.plan_date,
            MealPlan.created_at >= datetime.now(timezone.utc) - timedelta(seconds=2),
        )
        .first()
    )
    if recent_identical and not body.special_instructions:
        return recent_identical

    run_id = str(uuid.uuid4())

    initial_state = {
        "user_id": current_user.id,
        "db": db,
        "plan_date": str(body.plan_date),
        "override_calories": body.override_calories,
        "special_instructions": body.special_instructions,
        "cooldown_days": body.cooldown_days or 7,
        "candidate_count": body.candidate_count or 3,
        "novelty_weight": body.novelty_weight or 0.20,
        "country": body.country,
        "region": body.region,
        "preferred_cuisines": body.preferred_cuisines,
        "cultural_restrictions": body.cultural_restrictions,
        "spice_level": body.spice_level,
        "budget": body.budget,
        "food_source_preference": body.food_source_preference,
        "retry_count": 0,
        "messages": [],
    }

    result = meal_plan_graph.invoke(initial_state)

    if result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])

    final = result.get("final_plan")
    if not final or not final.get("items"):
        raise HTTPException(status_code=500, detail="Meal plan generation failed to produce valid meals")

    # Persist to DB with metadata
    plan = MealPlan(
        user_id=current_user.id,
        title=f"AI Plan – {body.plan_date}",
        plan_date=body.plan_date,
        total_calories=final.get("total_calories"),
        total_protein_g=final.get("total_protein_g"),
        total_carbs_g=final.get("total_carbs_g"),
        total_fat_g=final.get("total_fat_g"),
        total_fiber_g=final.get("total_fiber_g"),
        target_comparison=final.get("target_comparison") or {},
        rag_sources_used=final.get("rag_sources_used") or [],
        ai_explanation=result.get("ai_explanation"),
        langgraph_run_id=run_id,
        status="generated",
    )
    db.add(plan)
    db.flush()  # get plan.id

    for item_data in final["items"]:
        item = MealPlanItem(meal_plan_id=plan.id, **item_data)
        db.add(item)

    db.commit()
    db.refresh(plan)
    return plan


@router.get("/", response_model=List[MealPlanRead])
def list_meal_plans(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(MealPlan.user_id == current_user.id)
        .order_by(MealPlan.plan_date.desc(), MealPlan.created_at.desc())
        .all()
    )


@router.get("/{plan_id}", response_model=MealPlanRead)
def get_meal_plan(
    plan_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    plan = (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(MealPlan.id == plan_id, MealPlan.user_id == current_user.id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=404, detail="Meal plan not found")
    return plan


@router.post("/{plan_id}/feedback", response_model=MealFeedbackRead)
def record_meal_plan_feedback(
    plan_id: int,
    body: MealPlanFeedbackRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Record user feedback (favorite, like, dislike, consumed, rejected, skipped) on a meal plan.
    Directly trains future recommendation diversity and preference scoring.
    """
    plan = db.query(MealPlan).filter(
        MealPlan.id == plan_id, MealPlan.user_id == current_user.id
    ).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Meal plan not found")

    # Update plan status / flags
    if body.feedback_type == "favorite":
        plan.is_favorite = True
        plan.status = "saved"
    elif body.feedback_type in ["consumed", "rejected", "saved"]:
        plan.status = body.feedback_type
    elif body.feedback_type == "dislike":
        plan.status = "rejected"
        plan.is_favorite = False

    if body.rating:
        plan.rating = body.rating

    feedback_record = MealFeedback(
        user_id=current_user.id,
        meal_plan_id=plan.id,
        feedback_type=body.feedback_type,
        rating=body.rating,
        comment=body.comment,
    )
    db.add(feedback_record)
    db.commit()
    db.refresh(feedback_record)
    return feedback_record


@router.get("/preferences/profile", response_model=UserPreferenceProfileRead)
def get_user_preference_profile(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get the dynamic behavioral profile calculated from the user's historical actions."""
    profile = db.query(UserPreferenceProfile).filter(
        UserPreferenceProfile.user_id == current_user.id
    ).first()
    if not profile:
        return UserPreferenceProfileRead(
            preferred_cuisines={},
            disliked_ingredients=[],
            preferred_proteins={},
            preferred_cooking_methods={},
            diversity_score=1.0,
        )
    return profile


@router.post("/{plan_id}/items/{item_id}/swap", response_model=MealPlanRead)
def swap_meal_plan_item(
    plan_id: int,
    item_id: int,
    body: MealPlanItemSwapRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Swap an item in a meal plan with an alternative and recalculate plan totals."""
    plan = db.query(MealPlan).filter(
        MealPlan.id == plan_id, MealPlan.user_id == current_user.id
    ).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Meal plan not found")

    item = db.query(MealPlanItem).filter(
        MealPlanItem.id == item_id, MealPlanItem.meal_plan_id == plan_id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Meal plan item not found")

    # Update item
    item.food_name = body.new_food_name
    item.quantity = body.new_quantity
    item.unit = body.new_unit
    item.calories = body.new_calories
    item.protein_g = body.new_protein_g or 0.0
    item.carbs_g = body.new_carbs_g or 0.0
    item.fat_g = body.new_fat_g or 0.0
    if body.new_rationale:
        item.rationale = body.new_rationale

    db.flush()

    # Recalculate totals
    plan.total_calories = sum(i.calories or 0 for i in plan.items)
    plan.total_protein_g = sum(i.protein_g or 0 for i in plan.items)
    plan.total_carbs_g = sum(i.carbs_g or 0 for i in plan.items)
    plan.total_fat_g = sum(i.fat_g or 0 for i in plan.items)

    db.commit()
    db.refresh(plan)
    return plan


@router.post("/what-if", response_model=WhatIfSimulatorResponse)
def what_if_simulator(
    body: WhatIfSimulatorRequest,
    current_user: User = Depends(get_current_active_user),
):
    """Run an AI-powered what-if nutritional comparison between two foods."""
    return run_what_if_simulation(
        original_food=body.original_food,
        substitute_food=body.substitute_food,
        quantity=body.quantity,
        unit=body.unit,
    )
