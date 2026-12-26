"""
HealthMate AI – FastAPI application entry point.
"""
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1.router import api_router
from app.db.session import engine
from app.db.base import Base  # noqa: F401 – imports all models for Alembic

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup / shutdown lifecycle."""
    logger.info("Starting HealthMate AI backend", environment=settings.ENVIRONMENT)
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables initialized successfully")

        # Auto-migrate any columns added to models for SQLite
        with engine.connect() as conn:
            migration_stmts = [
                # meal_plans
                "ALTER TABLE meal_plans ADD COLUMN status VARCHAR(30) DEFAULT 'generated'",
                "ALTER TABLE meal_plans ADD COLUMN rating INTEGER DEFAULT NULL",
                "ALTER TABLE meal_plans ADD COLUMN is_favorite BOOLEAN DEFAULT 0",
                "ALTER TABLE meal_plans ADD COLUMN total_fiber_g FLOAT DEFAULT NULL",
                "ALTER TABLE meal_plans ADD COLUMN target_comparison JSON DEFAULT NULL",
                "ALTER TABLE meal_plans ADD COLUMN rag_sources_used JSON DEFAULT NULL",
                # meal_plan_items
                "ALTER TABLE meal_plan_items ADD COLUMN cuisine VARCHAR(50) DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN primary_protein VARCHAR(50) DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN cooking_method VARCHAR(50) DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN prep_time_minutes INTEGER DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN fingerprint VARCHAR(64) DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN fiber_g FLOAT DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN ingredients_list JSON DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN source_citation VARCHAR(255) DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN source_url VARCHAR(500) DEFAULT NULL",
                "ALTER TABLE meal_plan_items ADD COLUMN confidence_level VARCHAR(50) DEFAULT 'standard_reference'",
                "ALTER TABLE meal_plan_items ADD COLUMN nutrition_verified BOOLEAN DEFAULT 1",
                # user_profiles
                "ALTER TABLE user_profiles ADD COLUMN target_fiber_g FLOAT DEFAULT NULL",
                "ALTER TABLE user_profiles ADD COLUMN country VARCHAR(100) DEFAULT NULL",
                "ALTER TABLE user_profiles ADD COLUMN region VARCHAR(100) DEFAULT NULL",
                "ALTER TABLE user_profiles ADD COLUMN preferred_cuisines JSON DEFAULT NULL",
                "ALTER TABLE user_profiles ADD COLUMN favorite_ingredients JSON DEFAULT NULL",
                "ALTER TABLE user_profiles ADD COLUMN cultural_restrictions JSON DEFAULT NULL",
                "ALTER TABLE user_profiles ADD COLUMN spice_level VARCHAR(30) DEFAULT 'medium'",
                "ALTER TABLE user_profiles ADD COLUMN budget_per_day FLOAT DEFAULT NULL",
                "ALTER TABLE user_profiles ADD COLUMN cooking_time_preference VARCHAR(30) DEFAULT NULL",
                "ALTER TABLE user_profiles ADD COLUMN food_source_preference VARCHAR(30) DEFAULT 'home_cooked'",
            ]
            for stmt in migration_stmts:
                try:
                    from sqlalchemy import text
                    conn.execute(text(stmt))
                    conn.commit()
                except Exception:
                    pass
    except Exception as e:
        logger.warning("Database tables auto-creation skipped or pending migration", error=str(e))
    yield
    logger.info("Shutting down HealthMate AI backend")


def create_application() -> FastAPI:
    application = FastAPI(
        title="HealthMate AI API",
        description="Personalized nutrition & meal-planning powered by LangGraph",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routes ────────────────────────────────────────────────────────────────
    application.include_router(api_router, prefix="/api/v1")

    return application


app = create_application()


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok", "version": "1.0.0"}
