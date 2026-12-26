"""
Declarative base – import all models here so Alembic can discover them.
"""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import models to register them with Base.metadata
# (used by Alembic autogenerate)
from app.models import user, profile, food_log, meal_plan, nutrition  # noqa: F401, E402
