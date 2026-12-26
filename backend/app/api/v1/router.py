"""
API v1 router – collects all endpoint routers.
"""
from fastapi import APIRouter

from app.api.v1.endpoints import auth, users, profiles, food_logs, meal_plans, nutrition, swiggy

api_router = APIRouter()

api_router.include_router(auth.router,       prefix="/auth",       tags=["Auth"])
api_router.include_router(users.router,      prefix="/users",      tags=["Users"])
api_router.include_router(profiles.router,   prefix="/profiles",   tags=["Profiles"])
api_router.include_router(food_logs.router,  prefix="/food-logs",  tags=["Food Logs"])
api_router.include_router(meal_plans.router, prefix="/meal-plans", tags=["Meal Plans"])
api_router.include_router(nutrition.router,  prefix="/nutrition",  tags=["Nutrition"])
api_router.include_router(swiggy.router,     prefix="/swiggy",     tags=["Swiggy MCP"])
