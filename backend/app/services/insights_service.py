"""
Nutrition insights service – generates personalized AI dietary analysis with fallback.
"""
import json
from typing import List, Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings
from app.models.profile import UserProfile
from app.schemas.meal_plan import NutritionInsightsRead


SYSTEM_PROMPT = """You are an expert registered dietitian and sports nutritionist AI.
Analyze the user's logged nutrition data objectively and provide actionable, encouraging insights.
Always respond with valid JSON matching this schema:
{
  "summary": "2-3 concise sentences evaluating their trend, calorie balance, and macro distribution.",
  "highlights": ["3 concise key observations with numbers/milestones"],
  "recommendations": ["3 specific, actionable dietary tweaks to better hit their target/goal"],
  "goal_alignment": "1-2 sentences on how their current intake supports or hinders their goal"
}
Never recommend foods the user is allergic to.
"""


def generate_nutrition_insights(
    profile: Optional[UserProfile],
    daily_summaries: List[dict],
    recent_food_names: List[str],
    period_days: int,
) -> NutritionInsightsRead:
    """
    Generate personalized nutrition insights for the given period.
    Uses OpenRouter LLM when available, with a deterministic fallback.
    """
    goal_name = (profile.goal or "maintain").replace("_", " ") if profile and profile.goal else "general wellness"
    target_cal = profile.target_calories if profile and profile.target_calories else 2000
    logged_days = len(daily_summaries)

    # ── Case 1: No food logged in the period ──────────────────────────────────
    if logged_days == 0:
        return NutritionInsightsRead(
            summary=(
                f"No meals logged yet in the selected {period_days}-day period. "
                f"To unlock personalized metabolic trends and macro breakdowns, start logging your meals."
            ),
            highlights=[
                f"Active daily target: {target_cal:,} kcal/day." if (profile and profile.target_calories) else "No custom calorie target set yet.",
                f"Selected goal: {goal_name.title()}.",
                f"Tracking at least 3-5 days provides accurate nutrient baseline data.",
            ],
            recommendations=[
                "Log your breakfast or next meal in the Food Log to start your streak.",
                "Use the AI Meal Planner to generate a structured meal plan for tomorrow.",
                "Visit your Profile to set custom macro targets for protein, carbs, and fat.",
            ],
            goal_alignment=(
                f"Tracking is currently paused. Logging consistently will help calibrate recommendations for your {goal_name} goal."
            ),
            is_ai_generated=False,
            period_days=period_days,
            logged_days=0,
        )

    # ── Case 2: Data exists – compute metrics ─────────────────────────────────
    avg_cal = sum(d.get("total_calories", 0) for d in daily_summaries) / logged_days
    avg_protein = sum(d.get("total_protein_g", 0) for d in daily_summaries) / logged_days
    avg_carbs = sum(d.get("total_carbs_g", 0) for d in daily_summaries) / logged_days
    avg_fat = sum(d.get("total_fat_g", 0) for d in daily_summaries) / logged_days

    # Target adherence: within ±15% of target
    target_tolerance = target_cal * 0.15
    on_target_days = sum(
        1 for d in daily_summaries
        if abs(d.get("total_calories", 0) - target_cal) <= target_tolerance
    )
    adherence_pct = round((on_target_days / logged_days) * 100)

    # Attempt AI generation via OpenRouter
    if settings.effective_ai_api_key:
        try:
            llm_kwargs = {
                "model": settings.effective_ai_model,
                "temperature": 0.4,
                "api_key": settings.effective_ai_api_key,
                "model_kwargs": {"response_format": {"type": "json_object"}},
            }
            if settings.effective_ai_base_url:
                llm_kwargs["base_url"] = settings.effective_ai_base_url
            if settings.effective_ai_headers:
                llm_kwargs["default_headers"] = settings.effective_ai_headers

            llm = ChatOpenAI(**llm_kwargs)

            user_prompt = f"""
Analyze this nutrition progress report:
- Period: Last {period_days} days ({logged_days} days with food logged)
- Primary Goal: {goal_name}
- Target Calories: {target_cal} kcal/day
- Actual Average Calories: {avg_cal:.0f} kcal/day
- Actual Average Protein: {avg_protein:.1f}g/day
- Actual Average Carbs: {avg_carbs:.1f}g/day
- Actual Average Fat: {avg_fat:.1f}g/day
- Target Adherence: {on_target_days}/{logged_days} days ({adherence_pct}%) within ±15% of calorie target.
- Recent Foods Logged: {', '.join(recent_food_names[:12]) if recent_food_names else 'Whole foods'}
- Dietary Preferences: {profile.dietary_preferences if profile else []}
- Allergies to Avoid: {profile.allergies if profile else []}

Return valid JSON with summary, highlights, recommendations, and goal_alignment.
"""
            response = llm.invoke([
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=user_prompt),
            ])

            raw = response.content if isinstance(response.content, str) else str(response.content)
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                lines = cleaned.splitlines()
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]
                cleaned = "\n".join(lines).strip()

            parsed = json.loads(cleaned)
            return NutritionInsightsRead(
                summary=parsed.get("summary", ""),
                highlights=parsed.get("highlights", []),
                recommendations=parsed.get("recommendations", []),
                goal_alignment=parsed.get("goal_alignment", ""),
                is_ai_generated=True,
                period_days=period_days,
                logged_days=logged_days,
            )
        except Exception:
            # Fall back to deterministic calculation
            pass

    # ── Rule-based fallback ───────────────────────────────────────────────────
    diff_cal = avg_cal - target_cal
    cal_status = (
        f"{abs(diff_cal):.0f} kcal below target"
        if diff_cal < -50
        else f"{diff_cal:.0f} kcal above target"
        if diff_cal > 50
        else "right on target"
    )

    protein_cal = avg_protein * 4
    protein_pct = round((protein_cal / avg_cal * 100)) if avg_cal > 0 else 0

    highlights = [
        f"Averaging {avg_cal:.0f} kcal/day across {logged_days} logged days ({cal_status}).",
        f"Protein intake averaged {avg_protein:.0f}g/day ({protein_pct}% of total daily energy).",
        f"Target adherence is {adherence_pct}% ({on_target_days} of {logged_days} days within target range).",
    ]

    recs = []
    if diff_cal > 150 and "lose" in goal_name:
        recs.append("Consider reducing calorie density at dinner with extra non-starchy vegetables.")
    elif diff_cal < -200 and "gain" in goal_name:
        recs.append("Add nutrient-dense healthy fats (nuts, avocado, seeds) to meet your calorie surplus.")
    else:
        recs.append("Maintain your current meal timing to preserve consistent energy levels.")

    if protein_pct < 20:
        recs.append("Increase lean protein portions to at least 25% of energy to improve satiety.")
    else:
        recs.append("Great job maintaining adequate protein intake for lean mass retention.")

    recs.append(f"Continue logging meals daily to keep your {period_days}-day trend accurate.")

    goal_msg = (
        f"Your average daily intake of {avg_cal:.0f} kcal is {cal_status}, supporting your {goal_name} objective."
    )

    return NutritionInsightsRead(
        summary=(
            f"Over the last {period_days} days, you logged {logged_days} days with an average daily intake of {avg_cal:.0f} kcal "
            f"and {avg_protein:.0f}g of protein. Your overall target adherence is {adherence_pct}%."
        ),
        highlights=highlights,
        recommendations=recs,
        goal_alignment=goal_msg,
        is_ai_generated=False,
        period_days=period_days,
        logged_days=logged_days,
    )
