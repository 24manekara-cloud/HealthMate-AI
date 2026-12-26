"""
LangGraph meal-planning workflow graph.

Nodes:
  load_profile          → Load user profile & recent food logs from DB
  calculate_targets     → Calculate daily calorie & macro targets (Harris-Benedict + activity)
  generate_meal_plan    → LLM generates a draft meal plan as structured JSON
  validate_plan         → Check allergies, preferences, calorie bounds
  format_output         → Structure the validated plan for DB insertion

Edges:
  load_profile → calculate_targets → generate_meal_plan
  generate_meal_plan → validate_plan
  validate_plan → format_output  (if valid)
  validate_plan → generate_meal_plan  (if invalid, retry up to 3x)
"""
from langgraph.graph import StateGraph, END

from app.ai.graphs.meal_plan_state import MealPlanState
from app.ai.agents.profile_loader import load_profile_node
from app.ai.agents.target_calculator import calculate_targets_node
from app.ai.agents.meal_generator import generate_meal_plan_node
from app.ai.agents.plan_validator import validate_plan_node
from app.ai.agents.output_formatter import format_output_node


MAX_RETRIES = 3


def _should_retry(state: MealPlanState) -> str:
    """Conditional edge: retry generation or proceed to output."""
    if state.get("validation_errors") and state.get("retry_count", 0) < MAX_RETRIES:
        return "generate_meal_plan"
    return "format_output"


def build_meal_plan_graph() -> StateGraph:
    builder = StateGraph(MealPlanState)

    # Register nodes
    builder.add_node("load_profile", load_profile_node)
    builder.add_node("calculate_targets", calculate_targets_node)
    builder.add_node("generate_meal_plan", generate_meal_plan_node)
    builder.add_node("validate_plan", validate_plan_node)
    builder.add_node("format_output", format_output_node)

    # Linear edges
    builder.set_entry_point("load_profile")
    builder.add_edge("load_profile", "calculate_targets")
    builder.add_edge("calculate_targets", "generate_meal_plan")
    builder.add_edge("generate_meal_plan", "validate_plan")

    # Conditional: retry or proceed
    builder.add_conditional_edges(
        "validate_plan",
        _should_retry,
        {
            "generate_meal_plan": "generate_meal_plan",
            "format_output": "format_output",
        },
    )

    builder.add_edge("format_output", END)

    return builder.compile()


# Module-level compiled graph (singleton)
meal_plan_graph = build_meal_plan_graph()
