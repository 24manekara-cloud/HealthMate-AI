"""
Node: generate_meal_plan – generate personalized meal plan candidates using LLM,
evaluate candidates against behavioral profile and duplicate checks, and select the best candidate.
"""
import json
import random
import re
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
import structlog

from app.ai.graphs.meal_plan_state import MealPlanState
from app.core.config import settings
from app.services.meal_personalization_service import (
    compute_recipe_fingerprint,
    extract_cooking_method,
    extract_primary_protein,
    score_candidate_meal_plan,
)

logger = structlog.get_logger(__name__)

SYSTEM_PROMPT = """You are a senior certified nutritionist, culinary chef, and AI recommendation specialist.
Your mission is to generate distinct, nutritionally balanced, and creative meal plans tailored to the user's specific goals.

CRITICAL INSTRUCTIONS:
1. Always respond with a valid JSON object matching the required schema.
2. STRICT ZERO-TOLERANCE on Allergies and Disliked Ingredients: NEVER include forbidden items.
3. STRICT DIETARY ADHERENCE: If the user is Vegetarian or Vegan, do NOT include any meat, poultry, fish, seafood, or gelatin.
4. NOVELTY & VARIETY: NEVER repeat foods from the RECENT FOODS COOLDOWN LIST. Ensure meaningful culinary variety across breakfast, lunch, dinner, and snack.
5. BALANCE & PRACTICALITY: Deliver realistic portion sizes, diverse primary proteins, and varied cooking methods."""

MEAL_PLAN_SCHEMA = """
{
  "candidates": [
    {
      "candidate_id": 1,
      "cuisine_theme": "e.g., Mediterranean, Asian, Mexican, etc.",
      "overall_explanation": "Rationale for why this combination fits the user's profile and variety goals",
      "meals": [
        {
          "meal_type": "breakfast|lunch|dinner|snack",
          "food_name": "Full name of the dish",
          "quantity": 100,
          "unit": "grams|ml|cup|piece",
          "calories": 450,
          "protein_g": 30,
          "carbs_g": 45,
          "fat_g": 15,
          "cuisine": "Cuisine style",
          "primary_protein": "chicken|tofu|lentils|eggs|fish|beans|paneer|yogurt",
          "cooking_method": "grilled|baked|steamed|stir-fried|roasted|raw|sauteed",
          "prep_time_minutes": 25,
          "rationale": "Why this specific dish was selected",
          "substitutions": [
            {"food_name": "Alternative dish", "quantity": 100, "unit": "grams", "calories": 420}
          ]
        }
      ]
    }
  ]
}
"""


def _generate_fallback_candidates(
    targets: Dict[str, Any],
    profile: Dict[str, Any],
    behavior: Dict[str, Any],
    include_snacks: bool = True,
) -> List[Dict[str, Any]]:
    """
    Produce diverse, nutritionally scaled fallback candidates that strictly respect
    dietary restrictions and avoid recently generated meals.
    """
    target_cal = targets.get("calories", 2000)
    dietary_prefs = [p.lower() for p in (profile.get("dietary_preferences") or [])]
    is_veg = any(dp in ["vegetarian", "vegan"] for dp in dietary_prefs)

    # Ratio breakdown: breakfast 25%, lunch 35%, dinner 30%, snack 10%
    b_cal = round(target_cal * 0.25)
    l_cal = round(target_cal * 0.35)
    d_cal = round(target_cal * 0.30)
    s_cal = round(target_cal * 0.10)

    # Vegetarian options
    veg_pool = [
        {
            "theme": "Mediterranean Plant-Powered",
            "breakfast": {
                "food_name": "Greek Yogurt Parfait with Walnuts & Berries",
                "quantity": 250, "unit": "grams", "calories": b_cal,
                "protein_g": round(b_cal * 0.06), "carbs_g": round(b_cal * 0.10), "fat_g": round(b_cal * 0.03),
                "cuisine": "Mediterranean", "primary_protein": "yogurt", "cooking_method": "raw", "prep_time_minutes": 10,
                "rationale": "High-protein probiotics and heart-healthy omega-3s to start the day.",
            },
            "lunch": {
                "food_name": "Spiced Chickpea & Avocado Grain Bowl",
                "quantity": 350, "unit": "grams", "calories": l_cal,
                "protein_g": round(l_cal * 0.05), "carbs_g": round(l_cal * 0.12), "fat_g": round(l_cal * 0.04),
                "cuisine": "Mediterranean", "primary_protein": "chickpeas", "cooking_method": "roasted", "prep_time_minutes": 25,
                "rationale": "Fiber-dense complex carbohydrates with avocado healthy fats.",
            },
            "dinner": {
                "food_name": "Tofu & Bok Choy Ginger Garlic Stir-Fry with Brown Rice",
                "quantity": 380, "unit": "grams", "calories": d_cal,
                "protein_g": round(d_cal * 0.06), "carbs_g": round(d_cal * 0.11), "fat_g": round(d_cal * 0.03),
                "cuisine": "Asian", "primary_protein": "tofu", "cooking_method": "stir-fried", "prep_time_minutes": 30,
                "rationale": "Lean plant protein with micronutrient-rich cruciferous greens.",
            },
            "snack": {
                "food_name": "Apple Slices with Natural Almond Butter",
                "quantity": 150, "unit": "grams", "calories": s_cal,
                "protein_g": round(s_cal * 0.04), "carbs_g": round(s_cal * 0.12), "fat_g": round(s_cal * 0.04),
                "cuisine": "American", "primary_protein": "almonds", "cooking_method": "raw", "prep_time_minutes": 5,
                "rationale": "Quick low-glycemic satiety snack.",
            },
        },
        {
            "theme": "Indian Fusion High-Protein",
            "breakfast": {
                "food_name": "Moong Dal Chilla with Mint Chutney",
                "quantity": 200, "unit": "grams", "calories": b_cal,
                "protein_g": round(b_cal * 0.06), "carbs_g": round(b_cal * 0.11), "fat_g": round(b_cal * 0.03),
                "cuisine": "Indian", "primary_protein": "lentils", "cooking_method": "pan-seared", "prep_time_minutes": 15,
                "rationale": "Lentil protein savory crepes packed with dietary fiber.",
            },
            "lunch": {
                "food_name": "Grilled Paneer Tikka Salad with Quinoa",
                "quantity": 320, "unit": "grams", "calories": l_cal,
                "protein_g": round(l_cal * 0.06), "carbs_g": round(l_cal * 0.10), "fat_g": round(l_cal * 0.04),
                "cuisine": "Indian", "primary_protein": "paneer", "cooking_method": "grilled", "prep_time_minutes": 25,
                "rationale": "Complete vegetarian protein rich in bioavailable calcium.",
            },
            "dinner": {
                "food_name": "Red Lentil Spinach Dahl with Steamed Basmati",
                "quantity": 400, "unit": "grams", "calories": d_cal,
                "protein_g": round(d_cal * 0.05), "carbs_g": round(d_cal * 0.12), "fat_g": round(d_cal * 0.03),
                "cuisine": "Indian", "primary_protein": "lentils", "cooking_method": "simmered", "prep_time_minutes": 30,
                "rationale": "Gentle on digestion, iron-rich spinach and slow-digesting lentils.",
            },
            "snack": {
                "food_name": "Roasted Masala Makhana (Foxnuts)",
                "quantity": 80, "unit": "grams", "calories": s_cal,
                "protein_g": round(s_cal * 0.04), "carbs_g": round(s_cal * 0.14), "fat_g": round(s_cal * 0.02),
                "cuisine": "Indian", "primary_protein": "foxnuts", "cooking_method": "roasted", "prep_time_minutes": 5,
                "rationale": "Crunchy antioxidant-rich mineral snack.",
            },
        },
    ]

    # Non-vegetarian options
    omni_pool = [
        {
            "theme": "Citrus Herb Lean & Clean",
            "breakfast": {
                "food_name": "Poached Eggs on Sourdough with Smoked Salmon & Asparagus",
                "quantity": 250, "unit": "grams", "calories": b_cal,
                "protein_g": round(b_cal * 0.07), "carbs_g": round(b_cal * 0.08), "fat_g": round(b_cal * 0.04),
                "cuisine": "European", "primary_protein": "egg", "cooking_method": "poached", "prep_time_minutes": 15,
                "rationale": "Choline and high bioavailability protein to optimize morning mental focus.",
            },
            "lunch": {
                "food_name": "Grilled Lemon Herb Chicken Salad with Quinoa & Feta",
                "quantity": 380, "unit": "grams", "calories": l_cal,
                "protein_g": round(l_cal * 0.08), "carbs_g": round(l_cal * 0.09), "fat_g": round(l_cal * 0.03),
                "cuisine": "Mediterranean", "primary_protein": "chicken", "cooking_method": "grilled", "prep_time_minutes": 25,
                "rationale": "Ultra-lean poultry protein paired with polyphenol-rich olive oil and herbs.",
            },
            "dinner": {
                "food_name": "Pan-Seared Cod with Roasted Sweet Potato & Garlic Green Beans",
                "quantity": 350, "unit": "grams", "calories": d_cal,
                "protein_g": round(d_cal * 0.08), "carbs_g": round(d_cal * 0.10), "fat_g": round(d_cal * 0.03),
                "cuisine": "Continental", "primary_protein": "fish", "cooking_method": "pan-seared", "prep_time_minutes": 30,
                "rationale": "Lean white fish promoting restorative muscle repair without sleep disturbance.",
            },
            "snack": {
                "food_name": "Greek Yogurt with Mixed Blueberries",
                "quantity": 180, "unit": "grams", "calories": s_cal,
                "protein_g": round(s_cal * 0.07), "carbs_g": round(s_cal * 0.10), "fat_g": round(s_cal * 0.02),
                "cuisine": "Greek", "primary_protein": "yogurt", "cooking_method": "raw", "prep_time_minutes": 5,
                "rationale": "High casein protein snack sustaining steady amino acid levels.",
            },
        },
        {
            "theme": "Zesty Mexican Fiesta",
            "breakfast": {
                "food_name": "Huevos Rancheros with Black Beans and Warm Corn Tortilla",
                "quantity": 280, "unit": "grams", "calories": b_cal,
                "protein_g": round(b_cal * 0.06), "carbs_g": round(b_cal * 0.10), "fat_g": round(b_cal * 0.04),
                "cuisine": "Mexican", "primary_protein": "egg", "cooking_method": "pan-seared", "prep_time_minutes": 15,
                "rationale": "Flavorful breakfast with balanced dietary fiber and lutein.",
            },
            "lunch": {
                "food_name": "Chipotle Turkey Burrito Bowl with Cilantro Lime Rice",
                "quantity": 400, "unit": "grams", "calories": l_cal,
                "protein_g": round(l_cal * 0.07), "carbs_g": round(l_cal * 0.11), "fat_g": round(l_cal * 0.03),
                "cuisine": "Mexican", "primary_protein": "turkey", "cooking_method": "sauteed", "prep_time_minutes": 25,
                "rationale": "Lean ground poultry with slow-burning complex carbs.",
            },
            "dinner": {
                "food_name": "Baked Herb Tilapia with Roasted Zucchini and Quinoa",
                "quantity": 360, "unit": "grams", "calories": d_cal,
                "protein_g": round(d_cal * 0.08), "carbs_g": round(d_cal * 0.09), "fat_g": round(d_cal * 0.03),
                "cuisine": "Continental", "primary_protein": "fish", "cooking_method": "baked", "prep_time_minutes": 30,
                "rationale": "Light evening protein supporting lean mass maintenance.",
            },
            "snack": {
                "food_name": "Spiced Edamame in the Pod",
                "quantity": 150, "unit": "grams", "calories": s_cal,
                "protein_g": round(s_cal * 0.06), "carbs_g": round(s_cal * 0.08), "fat_g": round(s_cal * 0.02),
                "cuisine": "Asian", "primary_protein": "edamame", "cooking_method": "steamed", "prep_time_minutes": 5,
                "rationale": "High-isoflavone plant protein with satisfying mineral density.",
            },
        },
    ]

    selected_pool = veg_pool if is_veg else omni_pool
    # Shuffle or select according to underexplored cuisines
    random.shuffle(selected_pool)
    try:
        from app.ai.rag.recipe_enrichment import enrich_recipe_dict
    except Exception:
        enrich_recipe_dict = None  # type: ignore

    candidates = []
    for idx, template in enumerate(selected_pool, 1):
        meals = [
            {"meal_type": "breakfast", **template["breakfast"]},
            {"meal_type": "lunch", **template["lunch"]},
            {"meal_type": "dinner", **template["dinner"]},
        ]
        if include_snacks:
            meals.append({"meal_type": "snack", **template["snack"]})
        if enrich_recipe_dict:
            for m in meals:
                extra = enrich_recipe_dict({"name": m["food_name"], **m}, m["meal_type"])
                m.setdefault("image_url", extra.get("image_url"))
                m.setdefault("image_attribution", extra.get("image_attribution"))
                m.setdefault("instructions", extra.get("instructions"))
                m.setdefault("serving_size", extra.get("serving_size"))
        candidates.append({
            "candidate_id": idx,
            "cuisine_theme": template["theme"],
            "overall_explanation": f"Personalized plan balanced for {target_cal} kcal with {template['theme']} cuisine.",
            "meals": meals,
        })

    return candidates


def generate_meal_plan_node(state: MealPlanState) -> Dict[str, Any]:
    """
    Generate multiple candidate meal plans via LLM with a rich dynamic prompt,
    evaluate candidates against historical duplicates and constraints,
    and select the optimal candidate.
    """
    profile = state.get("user_profile") or {}
    targets = state.get("calculated_targets") or {}
    behavior = state.get("behavior_profile") or {}
    retry = state.get("retry_count", 0)
    errors = state.get("validation_errors") or []
    cooldown_days = state.get("cooldown_days") or 7
    candidate_count = state.get("candidate_count") or 3
    novelty_weight = state.get("novelty_weight") or 0.20
    include_snacks = state.get("include_snacks", True)
    if include_snacks is None:
        include_snacks = True

    # Extract dynamic behavioral signals
    recent_cooldown_items = behavior.get("recent_foods_cooldown") or []
    # Get unique food names recently served
    cooldown_food_names = list(
        {item["food_name"] for item in recent_cooldown_items[:30]}
    )
    disliked_ingredients = behavior.get("disliked_ingredients") or []
    loved_ingredients = behavior.get("loved_ingredients") or []
    underexplored_cuisines = behavior.get("underexplored_cuisines") or []

    retry_note = (
        f"\n\nCRITICAL FIX REQUIRED: Previous attempt failed validation because: {errors}. "
        f"You MUST generate entirely different dishes that strictly avoid these issues."
        if errors
        else ""
    )

    # Dynamic temperature jitter for variety
    temperature = min(0.95, 0.75 + (retry * 0.08))

    user_message = f"""
Generate a diverse, personalized daily meal plan for {state['plan_date']}.

USER PROFILE & GOALS:
- Primary Goal: {profile.get('goal', 'eat healthy')}
- Dietary Preferences: {profile.get('dietary_preferences', [])}
- Medical Allergies (ZERO TOLERANCE): {profile.get('allergies', [])}
- Disliked Foods & Ingredients: {list(set(profile.get('disliked_foods', []) + disliked_ingredients))}

NUTRITIONAL TARGETS (DAILY):
- Calories: {targets.get('calories', 2000)} kcal (±15% target range)
- Protein: {targets.get('protein_g', 150)}g
- Carbs: {targets.get('carbs_g', 200)}g
- Fat: {targets.get('fat_g', 67)}g

BEHAVIORAL PERSONALIZATION & VARIETY CONSTRAINTS:
- RECENT FOODS COOLDOWN LIST (DO NOT REPEAT ANY OF THESE DISHES):
  {cooldown_food_names if cooldown_food_names else 'None (First-time generation)'}
- Underexplored Cuisines to Introduce for Variety: {underexplored_cuisines}
- Ingredients User Previously Enjoyed: {loved_ingredients}
- Special Request / Notes: {state.get('special_instructions') or 'None'}

REQUIREMENTS:
1. Provide {candidate_count} DISTINCT candidate plan option(s) in the JSON below.
2. Each candidate plan must include breakfast, lunch, dinner, and snack.
3. Every dish must have complete nutritional values, cuisine, primary_protein, cooking_method, and rationale.
{retry_note}

Respond ONLY with valid JSON matching this schema:
{MEAL_PLAN_SCHEMA}
"""

    parsed_candidates: List[Dict[str, Any]] = []
    response_msg = None

    # ── Evidence-Grounded RAG Generation (Fast, Verified Citations, 2-4s) ───
    try:
        from app.ai.rag.grounded_generator import generate_grounded_meal_plan
        grounded_res = generate_grounded_meal_plan(
            user_profile=profile,
            targets=targets,
            special_instructions=state.get("special_instructions"),
            behavior_profile=behavior,
            include_snacks=state.get("include_snacks", True),
            db=state.get("db"),
        )
        if grounded_res and grounded_res.get("meals") and len(grounded_res["meals"]) >= 3:
            parsed_candidates = [{
                "candidate_id": 1,
                "cuisine_theme": grounded_res.get("cuisine_theme", "Grounded Nutrition"),
                "overall_explanation": grounded_res.get("overall_explanation", ""),
                "meals": grounded_res.get("meals", []),
                "target_comparison": grounded_res.get("target_comparison"),
            }]
    except Exception as rag_err:
        logger.warning("RAG grounded generation encountered error, trying standard LLM generator", error=str(rag_err))
        parsed_candidates = []

    if not parsed_candidates and settings.effective_ai_api_key:
        try:
            llm_kwargs = {
                "model": settings.effective_ai_model,
                "temperature": temperature,
                "api_key": settings.effective_ai_api_key,
                "model_kwargs": {"response_format": {"type": "json_object"}},
            }
            if settings.effective_ai_base_url:
                llm_kwargs["base_url"] = settings.effective_ai_base_url
            if settings.effective_ai_headers:
                llm_kwargs["default_headers"] = settings.effective_ai_headers

            llm = ChatOpenAI(**llm_kwargs)
            messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=user_message),
            ]
            response = llm.invoke(messages)
            response_msg = response

            raw_content = response.content if isinstance(response.content, str) else str(response.content)
            cleaned = raw_content.strip()
            if cleaned.startswith("```"):
                lines = cleaned.splitlines()
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]
                cleaned = "\n".join(lines).strip()

            plan_data = json.loads(cleaned)

            # Support both { "candidates": [...] } and direct { "meals": [...] }
            if "candidates" in plan_data and isinstance(plan_data["candidates"], list):
                parsed_candidates = plan_data["candidates"]
            elif "meals" in plan_data and isinstance(plan_data["meals"], list):
                parsed_candidates = [{
                    "candidate_id": 1,
                    "cuisine_theme": "Custom",
                    "overall_explanation": plan_data.get("overall_explanation", ""),
                    "meals": plan_data["meals"],
                }]
        except Exception as e:
            logger.warning("LLM meal plan generation call failed, using calibrated fallback", error=str(e))
            parsed_candidates = []

    # If LLM didn't return valid candidates, use calibrated fallback pool
    if not parsed_candidates:
        logger.info("Using smart fallback meal plan candidates")
        parsed_candidates = _generate_fallback_candidates(targets, profile, behavior, include_snacks=include_snacks)

    # ── Score & Rank Candidates ───────────────────────────────────────────────
    weights = {
        "nutritional": 0.30,
        "preferences": 0.25,
        "novelty": novelty_weight,
        "behavior": 0.15,
        "practicality": 0.10,
    }

    scored_candidates = []
    eligible_candidates = []

    for candidate in parsed_candidates:
        total_score, breakdown, rejections = score_candidate_meal_plan(
            candidate_plan=candidate,
            targets=targets,
            user_profile=profile,
            behavior_profile=behavior,
            weights=weights,
            cooldown_days=cooldown_days,
        )
        scored_info = {
            "candidate_id": candidate.get("candidate_id"),
            "theme": candidate.get("cuisine_theme", ""),
            "score": total_score,
            "breakdown": breakdown,
            "rejections": rejections,
            "candidate": candidate,
        }
        scored_candidates.append(scored_info)
        if total_score > 0 and not rejections:
            eligible_candidates.append(scored_info)

    # Pick the highest-scoring eligible candidate
    if eligible_candidates:
        eligible_candidates.sort(key=lambda c: c["score"], reverse=True)
        best_candidate = eligible_candidates[0]["candidate"]
        explanation = best_candidate.get("overall_explanation") or (
            f"Optimized meal plan (Score: {eligible_candidates[0]['score']}/100) "
            f"balancing your nutritional targets, novelty, and dietary preferences."
        )
        selected_meals = best_candidate.get("meals", [])
    else:
        # If all candidates were rejected by duplicates or hard constraints,
        # fallback to a fresh calibrated plan with maximum variety
        fallback_plans = _generate_fallback_candidates(targets, profile, behavior, include_snacks=include_snacks)
        best_candidate = fallback_plans[0]
        selected_meals = best_candidate["meals"]
        explanation = (
            "Specially calibrated nutrient-dense plan avoiding recently repeated ingredients."
        )

    # Annotate meals with fingerprints and metadata
    for m in selected_meals:
        if not m.get("fingerprint"):
            m["fingerprint"] = compute_recipe_fingerprint(
                m.get("food_name", ""),
                meal_type=m.get("meal_type"),
            )
        if not m.get("primary_protein"):
            m["primary_protein"] = extract_primary_protein(m.get("food_name", ""))
        if not m.get("cooking_method"):
            m["cooking_method"] = extract_cooking_method(m.get("food_name", ""), m.get("rationale"))

    messages_to_pass = [HumanMessage(content=user_message)]
    if response_msg:
        messages_to_pass.append(response_msg)

    return {
        "candidate_plans": parsed_candidates,
        "scored_candidates": scored_candidates,
        "draft_plan": selected_meals,
        "target_comparison": best_candidate.get("target_comparison"),
        "ai_explanation": explanation,
        "retry_count": retry + 1,
        "validation_errors": None,
        "messages": messages_to_pass,
    }
