"""
LangGraph state definition for the meal planning workflow.

The state flows through these nodes:
  load_profile → calculate_targets → generate_meal_plan → validate_plan → format_output
"""
from typing import Annotated, Any, Dict, List, Optional, TypedDict

from langgraph.graph import add_messages


class MealPlanState(TypedDict):
    """
    Structured state for the LangGraph meal-planning graph.
    All nodes read from and write to this shared state.
    """

    # ── Input ─────────────────────────────────────────────────────────────────
    user_id: int
    db: Optional[Any]                        # Optional active DB session
    plan_date: str                           # ISO date string "YYYY-MM-DD"
    override_calories: Optional[int]         # user can override the calculated target
    special_instructions: Optional[str]      # free-text from the user
    cooldown_days: Optional[int]             # days to blacklist exact duplicates
    candidate_count: Optional[int]           # number of internal candidate plans to evaluate
    novelty_weight: Optional[float]          # weight of novelty in candidate ranking
    include_snacks: Optional[bool]           # include optional snack slot

    # ── Profile, History & Context ────────────────────────────────────────────
    user_profile: Optional[Dict[str, Any]]   # loaded from DB
    missing_fields: Optional[List[str]]      # e.g. ["country", "region"] if missing
    recent_food_logs: Optional[List[Dict]]   # last 7 days, for variety avoidance
    recent_meal_plans: Optional[List[Dict]]  # previously generated plans and items
    feedback_records: Optional[List[Dict]]   # user likes, dislikes, ratings
    behavior_profile: Optional[Dict[str, Any]]  # computed dynamic behavioral profile
    calculated_targets: Optional[Dict]       # {calories, protein_g, carbs_g, fat_g, fiber_g}

    # ── AI Intermediate & Candidates ──────────────────────────────────────────
    food_options: Optional[List[Dict]]       # retrieved/searched food items
    retrieved_recipes: Optional[Dict[str, Any]]  # RAG retrieved verified recipes per slot
    candidate_plans: Optional[List[Dict]]    # list of candidate meal plan dicts
    scored_candidates: Optional[List[Dict]]  # candidates evaluated with 5-dimension rubric
    draft_plan: Optional[List[Dict]]         # selected best candidate plan items
    target_comparison: Optional[Dict[str, Any]] # deterministic target vs actual comparisons
    rag_sources_used: Optional[List[str]]    # list of citations used in the plan

    # ── Validation ────────────────────────────────────────────────────────────
    validation_errors: Optional[List[str]]   # allergy/preference/duplicate violations
    retry_count: int                         # guard against infinite retry loops

    # ── Output ────────────────────────────────────────────────────────────────
    final_plan: Optional[Dict]               # structured plan ready for DB insertion
    ai_explanation: Optional[str]            # human-readable explanation of choices
    error: Optional[str]                     # fatal error message if graph fails

    # ── Chat history (for conversational refinement) ──────────────────────────
    messages: Annotated[list, add_messages]
