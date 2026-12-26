"""
Grounded meal plan candidate generator with Web & Knowledge Base RAG.

Injects authoritative dietary guidelines and retrieved authentic recipes into the LLM context,
and deterministically validates or scales nutrient figures.
"""
from typing import Any, Dict, List, Optional
import json
import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.ai.rag.vector_store import nutrition_vector_store
from app.ai.rag.nutrition_calculator import (
    calculate_recipe_nutrition_from_ingredients,
    scale_recipe_to_target_calories,
    compare_plan_against_targets,
)
from app.ai.rag.web_grounding import WebGroundingService
from app.ai.rag.recipe_enrichment import enrich_recipe_dict, meal_dict_from_recipe

logger = structlog.get_logger(__name__)

GROUNDED_SYSTEM_PROMPT = """You are an advanced, evidence-based Clinical Nutrition AI and culinary dietitian.
Your task is to generate a comprehensive, highly personalized daily meal plan grounded in authoritative nutritional science.

CRITICAL GROUNDED GENERATION RULES:
1. GROUNDED EVIDENCE ONLY: You MUST base your meal recommendations directly on the RETRIEVED RECIPES and OFFICIAL DIETARY GUIDELINES provided in the prompt.
2. DO NOT HALLUCINATE OR FABRICATE: Never invent fake citations, nonexistent ingredients, or ungrounded nutrition figures.
3. STRICT ALLERGY & CULTURAL EXCLUSIONS: Zero-tolerance. Absolutely NEVER include any allergen or culturally forbidden food item.
4. HONEST ATTRIBUTION: For each dish, preserve the exact source citation (e.g., 'ICMR-NIN Indian Food Composition Tables (IFCT 2017)' or 'USDA FoodData Central') and confidence level ('verified' or 'estimated').
5. DETAILED INGREDIENT LISTS: Every dish must list specific ingredients with realistic gram or ml portion sizes.
6. PRACTICALITY & CULTURAL RESPECT: Honor the user's country, regional cuisine, spice level, and cooking time constraints.

OUTPUT FORMAT:
Respond ONLY with a valid JSON object matching the requested schema. No conversational preamble or trailing commentary outside the JSON.
"""

GROUNDED_MEAL_SCHEMA = """
{
  "cuisine_theme": "e.g. Authentic South Indian High-Protein",
  "overall_explanation": "Scientific rationale explaining alignment with user goals and guidelines",
  "meals": [
    {
      "meal_type": "breakfast|lunch|dinner|snack",
      "food_name": "Full name of the dish",
      "portion_description": "e.g. 2 moong dal chilas with mint chutney (250g)",
      "prep_time_minutes": 20,
      "cuisine": "Regional Cuisine style",
      "primary_protein": "paneer|tofu|lentils|chicken|eggs|fish|beans|yogurt",
      "cooking_method": "steamed|pan-seared|roasted|baked|simmered|stir-fried",
      "source_citation": "Exact citation from retrieved evidence (e.g. ICMR-NIN IFCT 2017)",
      "source_url": "URL from retrieved evidence",
      "confidence_level": "verified|high|estimated",
      "nutrition_verified": true,
      "ingredients": [
        {"item": "Moong dal (soaked & ground)", "quantity": 80, "unit": "g"},
        {"item": "Paneer (grated filling)", "quantity": 50, "unit": "g"},
        {"item": "Spinach & green chillies", "quantity": 40, "unit": "g"},
        {"item": "Mustard oil", "quantity": 5, "unit": "g"}
      ],
      "calories": 380,
      "protein_g": 24.5,
      "carbs_g": 40.0,
      "fat_g": 11.5,
      "fiber_g": 7.5,
      "rationale": "High fiber and lean legume protein supporting steady glucose response."
    }
  ]
}
"""


def retrieve_grounded_candidates_for_slots(
    user_profile: Dict[str, Any],
    targets: Dict[str, Any],
    query: str = "",
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Retrieve top matching verified recipes from the vector store for each meal slot
    enforcing allergies, dietary restrictions, and regional affinity.
    """
    diet_prefs = [p.lower() for p in (user_profile.get("dietary_preferences") or [])]
    diet_type = None
    if "vegan" in diet_prefs:
        diet_type = "vegan"
    elif "vegetarian" in diet_prefs:
        diet_type = "vegetarian"
    elif "eggetarian" in diet_prefs:
        diet_type = "eggetarian"

    allergies = user_profile.get("allergies") or []
    cultural_restrictions = user_profile.get("cultural_restrictions") or []
    country = user_profile.get("country")
    region = user_profile.get("region")

    slots = ["breakfast", "lunch", "dinner", "snack"]
    slot_results: Dict[str, List[Dict[str, Any]]] = {}

    for slot in slots:
        docs = nutrition_vector_store.retrieve_recipes(
            query=f"{slot} {query} {country or ''} {region or ''}".strip(),
            meal_type=slot,
            diet_type=diet_type,
            allergies=allergies,
            cultural_restrictions=cultural_restrictions,
            country=country,
            region=region,
            top_k=2,
        )
        if not docs:
            docs = nutrition_vector_store.retrieve_recipes(
                query=f"{slot} {query}".strip(),
                meal_type=slot,
                diet_type=diet_type,
                allergies=allergies,
                cultural_restrictions=cultural_restrictions,
                top_k=2,
            )
        slot_results[slot] = docs

    return slot_results


def build_grounded_fallback_plan(
    retrieved_slots: Dict[str, List[Dict[str, Any]]],
    targets: Dict[str, Any],
    user_profile: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Build a completely grounded, deterministically calculated meal plan directly
    from retrieved authoritative recipes when LLM is unavailable or times out.
    """
    target_cal = targets.get("calories", 2000)
    slot_cal_targets = {
        "breakfast": round(target_cal * 0.25),
        "lunch": round(target_cal * 0.35),
        "dinner": round(target_cal * 0.30),
        "snack": round(target_cal * 0.10),
    }

    selected_meals = []
    citations_used = set()

    for slot, target_slot_cal in slot_cal_targets.items():
        candidates = retrieved_slots.get(slot, [])
        if candidates:
            recipe = candidates[0]
            scaled = scale_recipe_to_target_calories(recipe, target_slot_calories=target_slot_cal)
            scaled = enrich_recipe_dict(scaled, slot)
            meal = meal_dict_from_recipe(
                scaled,
                slot,
                rationale=f"Retrieved from {scaled.get('citation') or scaled.get('source_citation')} calibrated for {target_slot_cal} kcal.",
            )
            meal["quantity"] = scaled.get("portion_weight_g", meal.get("quantity", 250))
            selected_meals.append(meal)
            citations_used.add(scaled.get("citation", "Standard Composition"))
        else:
            selected_meals.append({
                "meal_type": slot,
                "food_name": f"Nutritious {slot.capitalize()} Bowl",
                "portion_description": "250g serving",
                "prep_time_minutes": 15,
                "cuisine": "Whole Foods",
                "primary_protein": "plant/dairy",
                "cooking_method": "steamed",
                "source_citation": "Dietary Reference Intakes (DRI)",
                "source_url": "",
                "confidence_level": "estimated",
                "nutrition_verified": False,
                "ingredients": [{"item": "Mixed wholesome ingredients", "quantity": 250, "unit": "g"}],
                "calories": target_slot_cal,
                "protein_g": round(target_slot_cal * 0.05),
                "carbs_g": round(target_slot_cal * 0.12),
                "fat_g": round(target_slot_cal * 0.03),
                "fiber_g": 6.0,
                "rationale": "Calibrated balanced meal meeting energy and macro split targets.",
            })

    plan_dict = {
        "calories": sum(m["calories"] for m in selected_meals),
        "protein_g": sum(m["protein_g"] for m in selected_meals),
        "carbs_g": sum(m["carbs_g"] for m in selected_meals),
        "fat_g": sum(m["fat_g"] for m in selected_meals),
        "fiber_g": sum(m["fiber_g"] for m in selected_meals),
    }
    comparison = compare_plan_against_targets(plan_dict, targets)

    return {
        "cuisine_theme": f"Evidence-Grounded ({user_profile.get('country', 'Global')})",
        "overall_explanation": (
            "Nutritionally optimized meal plan grounded in official national dietary guidelines. "
            f"Sources: {', '.join(citations_used) if citations_used else 'National Nutrition Standards'}."
        ),
        "meals": selected_meals,
        "target_comparison": comparison,
    }


def generate_grounded_meal_plan(
    user_profile: Dict[str, Any],
    targets: Dict[str, Any],
    special_instructions: Optional[str] = None,
    behavior_profile: Optional[Dict[str, Any]] = None,
    include_snacks: bool = True,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Main grounded meal generator.
    1. Fetches official dietary guidelines for user's country.
    2. Queries vector store for verified recipes matching user macros, country, and restrictions.
    3. Calls LLM with structured grounded prompt.
    4. Deterministically validates and verifies nutrient figures.
    """
    country = user_profile.get("country") or "India"
    region = user_profile.get("region")
    guidelines_prompt = WebGroundingService.format_guidelines_for_prompt(country, region)

    from app.services.recipe_retrieval_service import retrieve_slots

    retrieved_slots = retrieve_slots(
        user_profile=user_profile,
        targets=targets,
        behavior_profile=behavior_profile,
        special_instructions=special_instructions,
        db=db,
        include_snacks=include_snacks,
    )
    if not any(retrieved_slots.values()):
        retrieved_slots = retrieve_grounded_candidates_for_slots(
            user_profile=user_profile,
            targets=targets,
            query=special_instructions or "",
        )
        if not include_snacks:
            retrieved_slots.pop("snack", None)

    # Format retrieved evidence block for LLM prompt
    evidence_blocks = []
    for slot, recipes in retrieved_slots.items():
        evidence_blocks.append(f"--- RETRIEVED VERIFIED RECIPES FOR {slot.upper()} ---")
        for r in recipes:
            nutr = r.get("nutrition", {})
            evidence_blocks.append(
                f"Title: {r.get('name')} | Cuisine: {r.get('cuisine')} | Region: {r.get('region')}\n"
                f"Source: {r.get('citation')} ({r.get('url')}) [Confidence: {r.get('confidence')}]\n"
                f"Nutrition: {nutr.get('calories')} kcal, {nutr.get('protein_g')}g P, "
                f"{nutr.get('carbs_g')}g C, {nutr.get('fat_g')}g F, {nutr.get('fiber_g', 0)}g Fiber\n"
                f"Ingredients: {json.dumps(r.get('ingredients', []))}\n"
            )

    evidence_text = "\n".join(evidence_blocks)

    user_prompt = f"""
USER PROFILE & NUTRITIONAL REQUIREMENTS:
- Country: {country}
- Region: {region or 'Not specified (use country staples)'}
- Dietary Preferences: {user_profile.get('dietary_preferences', ['balanced'])}
- STRICT Allergies (ZERO TOLERANCE): {user_profile.get('allergies', ['none'])}
- Cultural / Religious Restrictions: {user_profile.get('cultural_restrictions', ['none'])}
- Disliked Foods: {user_profile.get('disliked_foods', ['none'])}
- Preferred Cuisines: {user_profile.get('preferred_cuisines', ['Regional'])}
- Spice Level: {user_profile.get('spice_level', 'medium')}
- Daily Targets:
    * Calories: {targets.get('calories', 2000)} kcal
    * Protein: {targets.get('protein_g', 150)}g
    * Carbohydrates: {targets.get('carbs_g', 200)}g
    * Fat: {targets.get('fat_g', 67)}g
    * Fiber Target: {targets.get('fiber_g', 30)}g
- Special Instructions: {special_instructions or 'None'}

OFFICIAL DIETARY GUIDELINES:
{guidelines_prompt}

AUTHORITATIVE RETRIEVED EVIDENCE FROM NUTRITION KNOWLEDGE BASE:
{evidence_text}

INSTRUCTIONS:
Generate 1 daily plan (breakfast, lunch, dinner, snack) strictly utilizing or adapting the retrieved recipes.
Ensure the total calories, protein, carbs, fat, and fiber closely align with the user's stated daily targets.
Preserve exact source citations, URLs, and confidence ratings from the evidence.

Respond ONLY with valid JSON matching this schema:
{GROUNDED_MEAL_SCHEMA}
"""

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
            messages = [
                SystemMessage(content=GROUNDED_SYSTEM_PROMPT),
                HumanMessage(content=user_prompt),
            ]
            response = llm.invoke(messages)
            raw_content = response.content if isinstance(response.content, str) else str(response.content)
            cleaned = raw_content.strip()
            if cleaned.startswith("```"):
                lines = cleaned.splitlines()
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]
                cleaned = "\n".join(lines).strip()

            parsed = json.loads(cleaned)
            if "meals" in parsed and isinstance(parsed["meals"], list) and len(parsed["meals"]) >= 3:
                if not include_snacks:
                    parsed["meals"] = [m for m in parsed["meals"] if m.get("meal_type") != "snack"]
                # Deterministically check/recalculate each meal's nutrients from ingredients if provided
                for meal in parsed["meals"]:
                    ings = meal.get("ingredients")
                    if ings and isinstance(ings, list):
                        computed = calculate_recipe_nutrition_from_ingredients(ings)
                        if computed["calories"] > 0:
                            meal["calories"] = computed["calories"]
                            meal["protein_g"] = computed["protein_g"]
                            meal["carbs_g"] = computed["carbs_g"]
                            meal["fat_g"] = computed["fat_g"]
                            meal["fiber_g"] = computed["fiber_g"]
                            meal["nutrition_verified"] = True
                    enriched = enrich_recipe_dict(
                        {
                            **meal,
                            "name": meal.get("food_name"),
                            "meal_type": meal.get("meal_type"),
                        },
                        meal.get("meal_type"),
                    )
                    meal["image_url"] = meal.get("image_url") or enriched.get("image_url")
                    meal["image_attribution"] = meal.get("image_attribution") or enriched.get("image_attribution")
                    meal["instructions"] = meal.get("instructions") or enriched.get("instructions")
                    meal["serving_size"] = meal.get("serving_size") or enriched.get("serving_size")
                    meal["quantity"] = meal.get("quantity") or meal.get("portion_weight_g") or 250

                plan_totals = {
                    "calories": sum(m.get("calories", 0) for m in parsed["meals"]),
                    "protein_g": sum(m.get("protein_g", 0) for m in parsed["meals"]),
                    "carbs_g": sum(m.get("carbs_g", 0) for m in parsed["meals"]),
                    "fat_g": sum(m.get("fat_g", 0) for m in parsed["meals"]),
                    "fiber_g": sum(m.get("fiber_g", 0) for m in parsed["meals"]),
                }
                parsed["target_comparison"] = compare_plan_against_targets(plan_totals, targets)
                return parsed

        except Exception as e:
            logger.warning("LLM grounded meal generation failed, falling back to deterministic RAG assembly", error=str(e))

    return build_grounded_fallback_plan(retrieved_slots, targets, user_profile)
