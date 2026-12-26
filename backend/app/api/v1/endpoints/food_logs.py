"""
Food log CRUD endpoints.
"""
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_active_user, get_db
from app.models.food_log import FoodLog
from app.models.user import User
from app.schemas.food_log import FoodLogCreate, FoodLogRead, FoodLogUpdate

router = APIRouter()


@router.get("/", response_model=List[FoodLogRead])
def list_food_logs(
    log_date: Optional[date] = Query(None, description="Filter by date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    q = db.query(FoodLog).filter(FoodLog.user_id == current_user.id)
    if log_date:
        q = q.filter(FoodLog.logged_date == log_date)
    return q.order_by(FoodLog.logged_date.desc(), FoodLog.logged_at.desc()).all()


@router.post("/", response_model=FoodLogRead, status_code=status.HTTP_201_CREATED)
def create_food_log(
    body: FoodLogCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    log = FoodLog(user_id=current_user.id, **body.model_dump())
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


@router.get("/{log_id}", response_model=FoodLogRead)
def get_food_log(
    log_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    log = db.query(FoodLog).filter(
        FoodLog.id == log_id, FoodLog.user_id == current_user.id
    ).first()
    if not log:
        raise HTTPException(status_code=404, detail="Food log not found")
    return log


@router.put("/{log_id}", response_model=FoodLogRead)
def update_food_log(
    log_id: int,
    body: FoodLogUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    log = db.query(FoodLog).filter(
        FoodLog.id == log_id, FoodLog.user_id == current_user.id
    ).first()
    if not log:
        raise HTTPException(status_code=404, detail="Food log not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(log, field, value)
    db.commit()
    db.refresh(log)
    return log


@router.delete("/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_food_log(
    log_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    log = db.query(FoodLog).filter(
        FoodLog.id == log_id, FoodLog.user_id == current_user.id
    ).first()
    if not log:
        raise HTTPException(status_code=404, detail="Food log not found")
    db.delete(log)
    db.commit()
