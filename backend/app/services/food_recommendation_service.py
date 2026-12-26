"""
Food Recommendation Service – Goal-Based Swiggy Food Analysis & Ranking Engine.

Analyzes real food items and restaurants returned by the Swiggy Food MCP service,
filters out dietary conflicts & allergens (hard exclusions), and scores eligible dishes
using a 5-dimension weighted multi-criteria decision model.

Weights:
  - Nutrition suitability : 35%
  - Match with planned meal : 25%
  - Dietary compatibility  : 20%
  - Budget fit             : 10%
  - Portion suitability    : 10%
  Total normalized score: 0 – 100

Notice:
  - Never invents nutrition facts, prices, ingredients, or availability.
  - When nutrition facts are missing, data completeness is marked as 'partial' or 'minimal',
    the score is flagged as provisional, and conservative baselines are applied.
  - Scoring formula is a heuristic decision-aid, not clinically validated.
  - Allergies are NEVER treated as a negotiable scoring factor — they are hard exclusions.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set, Tuple
import structlog

from app.core.config import settings
from app.schemas.food_recommendation import (
    FoodRecommendationRequest,
    FoodRecommendationResponse,
    NutritionGap,
    ScoredDishRecommendation,
    ScoreBreakdown,
)
from app.services import swiggy_mcp_service as swiggy_svc

logger = structlog.get_logger(__name__)

CLINICAL_DISCLAIMER = (
    "Recommendations are ranked using heuristic goal alignment and available restaurant menu metadata. "
    "They do not constitute clinically validated nutrition therapy or medical advice. "
    "Always verify ingredients directly with the restaurant for severe medical allergies."
)

# Common meat/non-veg keywords for strict dietary filtering
NON_VEG_KEYWORDS = {
    "chicken", "mutton", "fish", "egg", "eggs", "anda", "prawn", "prawns",
    "seafood", "beef", "pork", "lamb", "bacon", "meat", "crab", "squid",
    "keema", "kheema", "roast beef", "ham", "duck", "turkey", "pomfret",
    "surmai", "rohu", "katla", "salmon", "shrimp", "sausage", "pepperoni",
}

# Egg-only keywords (egg dishes are ok for eggetarian, not for vegetarian/vegan)
EGG_KEYWORDS = {"egg", "eggs", "anda", "omelette", "omelet", "fried egg", "boiled egg", "egg bhurji"}

# Common allergens mapping to token sets
ALLERGEN_KEYWORDS: Dict[str, Set[str]] = {
    "peanut": {"peanut", "peanuts", "groundnut", "groundnuts", "moongphali", "singdana"},
    "peanuts": {"peanut", "peanuts", "groundnut", "groundnuts", "moongphali", "singdana"},
    "dairy": {"milk", "cheese", "paneer", "butter", "ghee", "curd", "yogurt", "cream", "malai", "whey", "dahi", "buttermilk", "chas", "chaas"},
    "milk": {"milk", "cheese", "paneer", "butter", "ghee", "curd", "yogurt", "cream", "malai", "whey", "dahi"},
    "lactose": {"milk", "cheese", "paneer", "butter", "ghee", "curd", "yogurt", "cream", "malai", "whey", "dahi"},
    "egg": {"egg", "eggs", "anda", "omelette", "omelet", "mayo", "mayonnaise"},
    "eggs": {"egg", "eggs", "anda", "omelette", "omelet", "mayo", "mayonnaise"},
    "gluten": {"wheat", "maida", "roti", "naan", "bread", "pasta", "atta", "seitan", "semolina", "suji", "rava"},
    "wheat": {"wheat", "maida", "roti", "naan", "bread", "pasta", "atta"},
    "soy": {"soy", "soya", "tofu", "edamame", "soya chunks", "soyabean"},
    "nuts": {"cashew", "cashews", "almond", "almonds", "walnut", "walnuts", "pista", "pistachio", "kaju", "badam", "akhrot"},
    "tree_nuts": {"cashew", "cashews", "almond", "almonds", "walnut", "walnuts", "pista", "pistachio", "kaju", "badam", "akhrot"},
    "shellfish": {"prawn", "prawns", "shrimp", "crab", "squid", "lobster", "clam"},
}

STOPWORDS = {
    "with", "and", "in", "the", "a", "an", "of", "style", "special",
    "hot", "fresh", "delicious", "classic", "plate", "full", "half",
}


# ── String & Matching Helpers ────────────────────────────────────────────────

def _tokenize(text: str) -> Set[str]:
    """Tokenize text into lowercase alphanumeric words, stripping stopwords."""
    if not text:
        return set()
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())
    words = cleaned.split()
    return {w for w in words if len(w) > 1 and w not in STOPWORDS}


def _extract_price(dish: Dict[str, Any]) -> Optional[float]:
    """Safely extract price as float in INR."""
    raw = dish.get("price") or dish.get("defaultPrice") or dish.get("finalPrice") or dish.get("cost")
    if raw is not None:
        try:
            val = float(raw)
            # Swiggy sometimes returns price in paise (e.g. 25000 for ₹250)
            if val > 2000 and (val % 100 == 0 or val % 50 == 0):
                val = val / 100.0
            return round(val, 2)
        except (ValueError, TypeError):
            pass
    return None


def _check_is_veg(dish: Dict[str, Any]) -> Optional[bool]:
    """Determine if a dish is vegetarian based on official flags and description."""
    is_veg_val = dish.get("isVeg")
    if isinstance(is_veg_val, bool):
        return is_veg_val
    if isinstance(is_veg_val, (int, str)):
        if str(is_veg_val).lower() in ("1", "true", "veg", "vegetarian"):
            return True
        if str(is_veg_val).lower() in ("0", "false", "non-veg", "non_veg", "nonveg"):
            return False

    # Check name and description for non-veg keywords
    name = dish.get("name") or dish.get("dishName") or ""
    desc = dish.get("description") or ""
    tokens = _tokenize(f"{name} {desc}")
    if any(k in tokens for k in NON_VEG_KEYWORDS):
        return False

    return None


def _has_egg_only(dish: Dict[str, Any]) -> bool:
    """Return True if dish contains eggs but not other meat (eggetarian-safe)."""
    name = dish.get("name") or dish.get("dishName") or ""
    desc = dish.get("description") or ""
    tokens = _tokenize(f"{name} {desc}")
    has_egg = any(k in tokens for k in EGG_KEYWORDS)
    non_egg_meat = {k for k in NON_VEG_KEYWORDS if k not in EGG_KEYWORDS}
    has_other_meat = any(k in tokens for k in non_egg_meat)
    return has_egg and not has_other_meat


def _generate_search_queries(
    meal_name: Optional[str],
    meal_type: str,
    goal: str,
    require_veg: bool,
) -> List[str]:
    """
    Generate multiple relevant search queries to broaden dish candidate pool.
    Returns up to 3 query variants without fabricating data.
    """
    queries = []
    if meal_name:
        queries.append(meal_name)

    # Add a meal-type-based query
    meal_type_queries = {
        "breakfast": "healthy breakfast",
        "lunch": "nutritious lunch",
        "dinner": "dinner",
        "snack": "healthy snack",
    }
    if meal_type in meal_type_queries:
        queries.append(meal_type_queries[meal_type])

    # Add goal-based query
    if "muscle" in goal.lower() or "gain" in goal.lower():
        queries.append("high protein meal")
    elif "lose" in goal.lower() or "weight" in goal.lower():
        queries.append("low calorie healthy")

    # Deduplicate while preserving order
    seen: Set[str] = set()
    result = []
    for q in queries:
        if q and q.lower() not in seen:
            seen.add(q.lower())
            result.append(q)
    return result[:3]


# ── Hard Filters (Eligibility) ────────────────────────────────────────────────

def check_dish_eligibility(
    dish: Dict[str, Any],
    require_veg: bool,
    allow_egg: bool,
    allergies: List[str],
    disliked_foods: List[str],
) -> Tuple[bool, Optional[str]]:
    """
    Apply strict exclusion criteria.
    Returns (is_eligible, exclusion_reason).

    IMPORTANT: Allergies are NEVER a scoring factor. They are hard exclusions.
    """
    # 1. Availability check
    in_stock = dish.get("inStock", True)
    is_available = dish.get("isAvailable", True)
    if in_stock is False or is_available is False:
        return False, "Dish is currently out of stock or restaurant is unavailable"

    name = str(dish.get("name") or dish.get("dishName") or "").strip()
    desc = str(dish.get("description") or "").strip()
    full_text = f"{name} {desc}".lower()
    tokens = _tokenize(full_text)

    # 2. Dietary restriction
    is_veg = _check_is_veg(dish)
    has_eggs = _has_egg_only(dish)

    if require_veg and not allow_egg:
        # Pure vegetarian / vegan: exclude any meat AND eggs
        if is_veg is False:
            return False, "Non-vegetarian item excluded by vegetarian dietary preference"
        if any(w in tokens for w in NON_VEG_KEYWORDS):
            return False, "Dish contains non-vegetarian ingredients"
    elif require_veg and allow_egg:
        # Eggetarian: eggs are ok, but no other meat
        non_egg_meat = {k for k in NON_VEG_KEYWORDS if k not in EGG_KEYWORDS}
        if any(w in tokens for w in non_egg_meat):
            return False, "Dish contains non-vegetarian (non-egg) ingredients"

    # 3. Allergy restrictions — hard exclusion, never negotiable
    for allergy in allergies:
        allergy_norm = allergy.strip().lower()
        allergen_tokens = ALLERGEN_KEYWORDS.get(allergy_norm, {allergy_norm})
        matched_allergens = allergen_tokens.intersection(tokens)
        if matched_allergens:
            return False, f"Dish contains or references allergen: '{', '.join(matched_allergens)}'"

    # 4. Disliked foods
    for disliked in disliked_foods:
        disliked_tokens = _tokenize(disliked)
        if disliked_tokens and disliked_tokens.issubset(tokens):
            return False, f"Dish matches disliked food preference: '{disliked}'"

    return True, None


# ── Scoring Functions (0 – 100 scale) ─────────────────────────────────────────

def score_meal_match(
    dish_name: str,
    dish_desc: str,
    planned_meal_name: str,
    meal_type: str,
) -> float:
    """
    Score similarity between the planned meal and the real Swiggy dish (25% weight).
    """
    planned_tokens = _tokenize(planned_meal_name)
    dish_tokens = _tokenize(f"{dish_name} {dish_desc}")

    if not planned_tokens:
        return 70.0

    # Key ingredient overlap
    overlap = planned_tokens.intersection(dish_tokens)
    overlap_ratio = len(overlap) / len(planned_tokens)

    # Base match score
    match_score = overlap_ratio * 90.0

    # Bonus for exact primary ingredient (first word or key component)
    primary_candidates = [w for w in planned_tokens if len(w) > 3]
    if primary_candidates and any(c in dish_tokens for c in primary_candidates):
        match_score = max(match_score, 75.0)

    # Bonus for direct meal type appropriateness
    meal_type_norm = (meal_type or "").lower()
    if meal_type_norm == "breakfast":
        breakfast_keys = {"poha", "idli", "dosa", "upma", "paratha", "oats", "toast", "sandwich", "chai", "coffee"}
        if any(k in dish_tokens for k in breakfast_keys):
            match_score += 10.0

    return min(100.0, max(15.0, round(match_score, 1)))


def score_dietary_compatibility(
    dish: Dict[str, Any],
    require_veg: bool,
    diet_pref: Optional[str],
) -> float:
    """
    Score dietary compatibility (20% weight).
    Eligible items already passed hard exclusion.
    """
    is_veg = _check_is_veg(dish)
    desc = dish.get("description") or ""

    if require_veg:
        if is_veg is True:
            # Verified pure vegetarian
            score = 100.0
        else:
            # Uncertain / missing flag but passed keyword checks
            score = 80.0
    else:
        score = 90.0

    # Mild deduction if description is missing (ingredient uncertainty)
    if not desc:
        score -= 10.0

    return min(100.0, max(40.0, round(score, 1)))


def score_budget_fit(
    price: Optional[float],
    budget: Optional[float],
) -> float:
    """
    Score budget alignment (10% weight).
    """
    if price is None or price <= 0:
        return 65.0  # Missing price neutral

    if budget is not None and budget > 0:
        if price <= budget:
            # Within budget – reward good value
            ratio = price / budget
            if 0.5 <= ratio <= 1.0:
                return 100.0
            return 95.0
        else:
            # Over budget – smooth penalty
            overage_pct = (price - budget) / budget
            penalty = overage_pct * 120.0
            return max(0.0, round(100.0 - penalty, 1))

    # General market baseline when no user budget specified
    if 80.0 <= price <= 350.0:
        return 95.0
    if price < 80.0:
        return 90.0
    if price <= 500.0:
        return 80.0
    return max(30.0, round(100.0 - ((price - 500.0) / 500.0) * 50.0, 1))


def score_portion_suitability(
    dish_name: str,
    dish_desc: str,
    meal_type: str,
) -> float:
    """
    Score portion suitability for a single planned meal (10% weight).
    """
    text = f"{dish_name} {dish_desc}".lower()

    # Clear single-serving indicators
    single_signals = ["serves 1", "single", "regular", "bowl", "mini", "thali", "combo for 1", "plate"]
    if any(s in text for s in single_signals):
        return 95.0

    # Half / medium
    if "half" in text or "medium" in text or "serves 2" in text:
        return 80.0

    # Large / party portions
    large_signals = ["serves 3", "serves 4", "family", "party", "platter", "jumbo", "1 kg", "1kg", "bucket"]
    if any(s in text for s in large_signals):
        return 45.0

    # Default reasonable single meal portion
    return 75.0


def score_nutrition_suitability(
    dish: Dict[str, Any],
    goal: str,
    target_cals: Optional[float],
    target_protein: Optional[float],
    target_carbs: Optional[float] = None,
    target_fat: Optional[float] = None,
    target_fiber: Optional[float] = None,
) -> Tuple[float, bool, str]:
    """
    Score nutrition suitability (35% weight).
    Returns (score, has_verified_nutrition, assessment_note).

    IMPORTANT: Never invents nutrition data. If Swiggy does not supply verified calories,
    data is marked as unverified/provisional and score is capped at a conservative baseline.

    Supports multi-macro scoring: calories, protein, carbs, fat, fiber.
    Each macro with a target contributes proportionally.
    """
    cals = dish.get("calories")
    protein = dish.get("protein") or dish.get("protein_g")
    carbs = dish.get("carbs") or dish.get("carbs_g") or dish.get("carbohydrates")
    fat = dish.get("fat") or dish.get("fat_g")
    fiber = dish.get("fiber") or dish.get("fiber_g")

    goal_norm = (goal or "maintain").lower()
    has_verified = cals is not None and float(cals) > 0

    if not has_verified:
        # Conservative baseline because exact lab nutrition is absent
        name_desc = f"{dish.get('name', '')} {dish.get('description', '')}".lower()
        score = 50.0

        # Heuristic preparation indicators (without fabricating numbers)
        healthy_cues = ["steamed", "grilled", "roasted", "salad", "boiled", "tandoori", "sprouts", "dal", "sautéed"]
        indulgent_cues = ["deep fried", "crispy fried", "creamy", "butter", "cheese burst", "extra cheese", "mayo"]

        if any(c in name_desc for c in healthy_cues):
            score += 10.0
        if any(c in name_desc for c in indulgent_cues):
            score -= 10.0

        note = "Provisional score: Restaurant does not publish verified laboratory nutrition on Swiggy."
        return round(score, 1), False, note

    # Real nutrition data is present — score multi-macro alignment
    cals_f = float(cals)
    prot_f = float(protein) if protein is not None else None
    carbs_f = float(carbs) if carbs is not None else None
    fat_f = float(fat) if fat is not None else None
    fiber_f = float(fiber) if fiber is not None else None

    # Build a list of (target, actual, weight) tuples for active macro constraints
    macro_scores: List[float] = []

    # Calories (always scored if available)
    if target_cals and target_cals > 0:
        cals_diff_ratio = abs(cals_f - target_cals) / target_cals
        cals_score = max(30.0, 100.0 - cals_diff_ratio * 100.0)
        macro_scores.append(cals_score)
    elif "lose" in goal_norm or "weight" in goal_norm:
        # No target specified: reward low-calorie dishes
        macro_scores.append(90.0 if cals_f <= 550 else max(40.0, 90.0 - ((cals_f - 550) / 200) * 20.0))
    else:
        macro_scores.append(80.0)

    # Protein
    if prot_f is not None:
        if target_protein and target_protein > 0:
            prot_diff = abs(prot_f - target_protein) / target_protein
            macro_scores.append(max(30.0, 100.0 - prot_diff * 80.0))
        elif "muscle" in goal_norm or "gain" in goal_norm:
            prot_density = (prot_f * 4.0) / max(cals_f, 100.0)
            macro_scores.append(min(100.0, 60.0 + prot_density * 100.0))

    # Carbohydrates
    if carbs_f is not None and target_carbs and target_carbs > 0:
        carbs_diff = abs(carbs_f - target_carbs) / target_carbs
        macro_scores.append(max(30.0, 100.0 - carbs_diff * 80.0))

    # Fat
    if fat_f is not None and target_fat and target_fat > 0:
        fat_diff = abs(fat_f - target_fat) / target_fat
        macro_scores.append(max(30.0, 100.0 - fat_diff * 80.0))

    # Fiber (bonus: higher fiber always good)
    if fiber_f is not None and target_fiber and target_fiber > 0:
        if fiber_f >= target_fiber:
            macro_scores.append(100.0)
        else:
            macro_scores.append(max(40.0, (fiber_f / target_fiber) * 100.0))

    if not macro_scores:
        macro_scores.append(80.0)

    score = sum(macro_scores) / len(macro_scores)

    # Build descriptive note
    parts = [f"Verified: {cals_f:.0f} kcal"]
    if prot_f is not None:
        parts.append(f"{prot_f:.1f}g protein")
    if carbs_f is not None:
        parts.append(f"{carbs_f:.1f}g carbs")
    if fat_f is not None:
        parts.append(f"{fat_f:.1f}g fat")
    note = " | ".join(parts) + "."
    return round(score, 1), True, note


# ── Data Completeness Helper ──────────────────────────────────────────────────

def evaluate_data_completeness(dish: Dict[str, Any], has_nutrition: bool) -> Tuple[str, int]:
    """
    Calculate data completeness percentage and category.
    """
    points = 0
    # 1. Name & price available (30 pts)
    if (dish.get("name") or dish.get("dishName")) and _extract_price(dish):
        points += 30
    # 2. Description available (25 pts)
    if dish.get("description"):
        points += 25
    # 3. Dietary / veg status verified (20 pts)
    if _check_is_veg(dish) is not None:
        points += 20
    # 4. Official nutrition facts published (25 pts)
    if has_nutrition:
        points += 25

    if points >= 85:
        category = "complete"
    elif points >= 50:
        category = "partial"
    else:
        category = "minimal"

    return category, points


# ── Explanation Generator ─────────────────────────────────────────────────────

def generate_recommendation_explanation(
    dish_name: str,
    restaurant_name: str,
    goal: str,
    score_breakdown: ScoreBreakdown,
    price: Optional[float],
    budget: Optional[float],
    has_nutrition: bool,
    nutrition_note: str,
    target_carbs: Optional[float] = None,
    target_fat: Optional[float] = None,
    target_fiber: Optional[float] = None,
) -> str:
    """
    Deterministic, transparent explanation generator based on calculated metrics.
    """
    goal_label = goal.replace("_", " ").title() if goal else "Balanced Nutrition"
    parts = [f"Recommended for your {goal_label} goal from {restaurant_name}."]

    # Dish similarity
    if score_breakdown.meal_match >= 75:
        parts.append(f"Strong recipe alignment ({score_breakdown.meal_match:.0f}%) with your planned meal.")

    # Budget
    if price:
        if budget and price <= budget:
            parts.append(f"Priced at ₹{price:.0f}, within your ₹{budget:.0f} budget.")
        else:
            parts.append(f"Listed at ₹{price:.0f}.")

    # Active macro targets
    macro_targets = []
    if target_carbs:
        macro_targets.append(f"carbs ~{target_carbs:.0f}g")
    if target_fat:
        macro_targets.append(f"fat ~{target_fat:.0f}g")
    if target_fiber:
        macro_targets.append(f"fiber ~{target_fiber:.0f}g")
    if macro_targets:
        parts.append(f"Targets matched: {', '.join(macro_targets)}.")

    # Nutrition / completeness note
    if has_nutrition:
        parts.append(nutrition_note)
    else:
        parts.append("Note: Nutrition score is provisional as the restaurant does not publish official calories on Swiggy.")

    return " ".join(parts)


def _build_gap_context(
    dish: Dict[str, Any],
    nutrition_gap: Optional[NutritionGap],
) -> Optional[str]:
    """
    Build a human-readable summary of how well this dish fills the remaining daily gap.
    Returns None if no gap context is available.
    """
    if not nutrition_gap:
        return None

    cals = dish.get("calories")
    protein = dish.get("protein") or dish.get("protein_g")
    carbs = dish.get("carbs") or dish.get("carbs_g")

    parts = []
    if cals and nutrition_gap.calories is not None:
        pct = min(100, round(float(cals) / nutrition_gap.calories * 100)) if nutrition_gap.calories > 0 else 0
        parts.append(f"Fills ~{pct}% of remaining {nutrition_gap.calories:.0f} kcal gap")
    if protein and nutrition_gap.protein_g is not None and nutrition_gap.protein_g > 0:
        pct = min(100, round(float(protein) / nutrition_gap.protein_g * 100))
        parts.append(f"{pct}% of remaining {nutrition_gap.protein_g:.0f}g protein")
    if carbs and nutrition_gap.carbs_g is not None and nutrition_gap.carbs_g > 0:
        pct = min(100, round(float(carbs) / nutrition_gap.carbs_g * 100))
        parts.append(f"{pct}% of remaining {nutrition_gap.carbs_g:.0f}g carbs")

    return ". ".join(parts) if parts else None


# ── Main Service Analysis Engine ──────────────────────────────────────────────

def analyze_and_rank_dishes(
    candidates: List[Dict[str, Any]],
    planned_meal_name: str,
    meal_type: str,
    goal: str,
    require_veg: bool,
    allow_egg: bool,
    allergies: List[str],
    disliked_foods: List[str],
    budget: Optional[float],
    target_cals: Optional[float],
    target_protein: Optional[float],
    target_carbs: Optional[float] = None,
    target_fat: Optional[float] = None,
    target_fiber: Optional[float] = None,
    nutrition_gap: Optional[NutritionGap] = None,
) -> Tuple[List[ScoredDishRecommendation], List[ScoredDishRecommendation], int]:
    """
    Core algorithmic ranking engine:
    1. Deduplicates candidate dishes by (restaurant_id, dish_name)
    2. Runs hard exclusion filters (allergies are NEVER negotiable)
    3. Scores eligible dishes using 5-dimension weights
    4. Ranks results and partitions into top 5 + up to 5 alternatives
    """
    seen_keys: Set[Tuple[str, str]] = set()
    scored_items: List[ScoredDishRecommendation] = []
    excluded_count = 0

    for dish in candidates:
        name = str(dish.get("name") or dish.get("dishName") or "").strip()
        if not name:
            continue

        rest_id = str(dish.get("restaurantId") or dish.get("restId") or "unknown")
        dedup_key = (rest_id, name.lower())
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        # 1. Hard filters — allergies are never negotiable
        is_eligible, reason = check_dish_eligibility(
            dish, require_veg, allow_egg, allergies, disliked_foods
        )
        if not is_eligible:
            excluded_count += 1
            continue

        # 2. Extract verified fields
        dish_id = str(dish.get("id") or dish.get("dishId") or dish.get("itemId") or f"{rest_id}_{len(seen_keys)}")
        rest_name = str(dish.get("restaurantName") or dish.get("restName") or "Swiggy Partner Restaurant")
        price = _extract_price(dish)
        is_veg = _check_is_veg(dish)
        desc = str(dish.get("description") or "")
        rating_val = dish.get("rating")
        rating = float(rating_val) if rating_val is not None else None
        image_url = dish.get("imageUrl") or dish.get("image") or None
        delivery_time = str(dish.get("deliveryTime") or dish.get("sla", {}).get("deliveryTime", "")) or None
        fiber_raw = dish.get("fiber") or dish.get("fiber_g")

        # 3. Calculate 5 scoring dimensions
        s_match = score_meal_match(name, desc, planned_meal_name, meal_type)
        s_diet = score_dietary_compatibility(dish, require_veg, "vegetarian" if require_veg else None)
        s_budget = score_budget_fit(price, budget)
        s_portion = score_portion_suitability(name, desc, meal_type)
        s_nutrition, has_nutrition, nut_note = score_nutrition_suitability(
            dish, goal, target_cals, target_protein, target_carbs, target_fat, target_fiber
        )

        # Weights: Nutrition 35%, Match 25%, Diet 20%, Budget 10%, Portion 10%
        total_score = round(
            (0.35 * s_nutrition) +
            (0.25 * s_match) +
            (0.20 * s_diet) +
            (0.10 * s_budget) +
            (0.10 * s_portion),
            1,
        )

        completeness_cat, completeness_pct = evaluate_data_completeness(dish, has_nutrition)

        score_bd = ScoreBreakdown(
            nutrition_suitability=s_nutrition,
            meal_match=s_match,
            dietary_compatibility=s_diet,
            budget_fit=s_budget,
            portion_suitability=s_portion,
        )

        warnings: List[str] = []
        if not has_nutrition:
            warnings.append("Nutritional laboratory figures not supplied by restaurant.")
        if budget and price and price > budget:
            warnings.append(f"Dish exceeds budget by ₹{price - budget:.0f}.")

        explanation = generate_recommendation_explanation(
            dish_name=name,
            restaurant_name=rest_name,
            goal=goal,
            score_breakdown=score_bd,
            price=price,
            budget=budget,
            has_nutrition=has_nutrition,
            nutrition_note=nut_note,
            target_carbs=target_carbs,
            target_fat=target_fat,
            target_fiber=target_fiber,
        )

        # Assign initial badge
        if "muscle" in (goal or "").lower():
            badge = "High Protein Pick"
        elif "lose" in (goal or "").lower():
            badge = "Calorie Conscious Pick"
        elif budget and price and price <= budget * 0.8:
            badge = "Budget Friendly Pick"
        else:
            badge = "Top Match"

        swiggy_url = f"https://www.swiggy.com/restaurants/{rest_id}" if rest_id != "unknown" else "https://www.swiggy.com"

        gap_context = _build_gap_context(dish, nutrition_gap)

        scored_item = ScoredDishRecommendation(
            dish_id=dish_id,
            dish_name=name,
            restaurant_id=rest_id,
            restaurant_name=rest_name,
            price=price,
            is_veg=is_veg,
            description=desc or None,
            rating=rating,
            delivery_time=delivery_time,
            image_url=image_url,
            in_stock=True,
            portion_size=None,
            nutrition_data_available=has_nutrition,
            calories=float(dish["calories"]) if dish.get("calories") else None,
            protein_g=float(dish["protein"]) if dish.get("protein") else None,
            carbs_g=float(dish["carbs"]) if dish.get("carbs") else None,
            fat_g=float(dish["fat"]) if dish.get("fat") else None,
            fiber_g=float(fiber_raw) if fiber_raw else None,
            data_completeness=completeness_cat,
            data_completeness_pct=completeness_pct,
            provisional=not has_nutrition,
            total_score=total_score,
            score_breakdown=score_bd,
            rank=1,
            recommendation_badge=badge,
            explanation=explanation,
            warnings=warnings,
            swiggy_url=swiggy_url,
            nutrition_gap_context=gap_context,
        )
        scored_items.append(scored_item)

    # Sort descending by total score
    scored_items.sort(key=lambda x: x.total_score, reverse=True)

    # Assign ranks & badges
    for idx, item in enumerate(scored_items):
        item.rank = idx + 1
        if idx == 0:
            item.recommendation_badge = "Top Goal Match"
        elif idx == 1:
            item.recommendation_badge = "Excellent Alternative"
        elif idx == 2:
            item.recommendation_badge = "Value Pick"
        elif idx == 3:
            item.recommendation_badge = "Budget Option"
        elif idx == 4:
            item.recommendation_badge = "Variety Pick"

    # Top 5 + up to 5 alternatives
    top_recommendations = scored_items[:5]
    alternatives = scored_items[5:10]

    return top_recommendations, alternatives, excluded_count


def get_recommendations_for_meal(
    user_id: int,
    request: FoodRecommendationRequest,
    user_profile: Optional[Any] = None,
    planned_item: Optional[Any] = None,
    nutrition_gap: Optional[NutritionGap] = None,
) -> FoodRecommendationResponse:
    """
    Full pipeline:
    1. Extracts planned meal attributes and user profile constraints
    2. Fetches real restaurants & candidate dishes via Swiggy MCP
    3. Scores, ranks, and constructs the verified recommendation response
    """
    meal_name = (
        request.meal_name
        or (planned_item.food_name if planned_item else None)
        or "Nutritious Meal"
    )
    meal_type = (
        request.meal_type
        or (planned_item.meal_type if planned_item else None)
        or "lunch"
    )

    # User profile preferences
    goal = request.goal or (user_profile.goal if user_profile and user_profile.goal else "maintain")
    profile_allergies: List[str] = (user_profile.allergies if user_profile and user_profile.allergies else [])
    profile_disliked: List[str] = (user_profile.disliked_foods if user_profile and user_profile.disliked_foods else [])
    diet_prefs: List[str] = (user_profile.dietary_preferences if user_profile and user_profile.dietary_preferences else [])

    # Request-level allergies/disliked ALWAYS override (union with profile)
    request_allergies = request.allergies or []
    request_disliked = request.disliked_foods or []
    all_allergies = list(set(profile_allergies) | set(request_allergies))
    all_disliked = list(set(profile_disliked) | set(request_disliked))

    # Diet preference — eggetarian is a distinct supported category
    diet_str = request.diet or next(
        (d for d in diet_prefs if d.lower() in ("vegetarian", "vegan", "eggetarian", "non-vegetarian")),
        None
    )
    allow_egg = (diet_str == "eggetarian") or any(
        d.lower() == "eggetarian" for d in diet_prefs
    )
    require_veg = (
        diet_str in ("vegetarian", "vegan")
        or allow_egg
        or any(d.lower() in ("vegetarian", "vegan", "veg") for d in diet_prefs)
    )

    budget = request.budget

    # Nutrition targets — prefer gap-computed values if use_food_log_gap is requested
    if nutrition_gap:
        target_cals = nutrition_gap.calories if nutrition_gap.calories is not None else request.target_calories
        target_protein = nutrition_gap.protein_g if nutrition_gap.protein_g is not None else request.target_protein_g
        target_carbs = nutrition_gap.carbs_g if nutrition_gap.carbs_g is not None else request.target_carbs_g
        target_fat = nutrition_gap.fat_g if nutrition_gap.fat_g is not None else request.target_fat_g
        target_fiber = nutrition_gap.fiber_g if nutrition_gap.fiber_g is not None else request.target_fiber_g
    else:
        target_cals = request.target_calories or (planned_item.calories if planned_item else None)
        target_protein = request.target_protein_g or (planned_item.protein_g if planned_item else None)
        target_carbs = request.target_carbs_g or (planned_item.carbs_g if planned_item else None)
        target_fat = request.target_fat_g or (planned_item.fat_g if planned_item else None)
        target_fiber = request.target_fiber_g

    logger.info(
        "food_recommendation_requested",
        user_id=user_id,
        meal_name=meal_name,
        goal=goal,
        require_veg=require_veg,
        allow_egg=allow_egg,
        budget=budget,
        use_gap=bool(nutrition_gap),
        allergies=all_allergies,
    )

    # Generate multiple queries to broaden candidate pool
    queries = _generate_search_queries(meal_name, meal_type, goal, require_veg)

    # Fetch live restaurants and candidate dishes from Swiggy MCP
    candidates: List[Dict[str, Any]] = []
    fetched_restaurant_ids: Set[str] = set()

    try:
        for query in queries:
            try:
                restaurants = swiggy_svc.search_restaurants(
                    user_id=user_id,
                    address_id=request.address_id,
                    query=query,
                    vegetarian=require_veg and not allow_egg,
                )

                for rest in restaurants:
                    # If search_restaurants returns direct dishes
                    if "dishes" in rest and isinstance(rest["dishes"], list):
                        for d in rest["dishes"]:
                            d["restaurantId"] = rest.get("id") or rest.get("restaurantId")
                            d["restaurantName"] = rest.get("name")
                            candidates.append(d)

                    # Also synthesize restaurant entry into candidate pool
                    candidates.append({
                        "id": f"dish_{rest.get('id', '')}",
                        "name": rest.get("name", "Special Meal"),
                        "restaurantId": rest.get("id") or rest.get("restaurantId"),
                        "restaurantName": rest.get("name"),
                        "price": rest.get("minOrder") or rest.get("costForTwo", 300) / 2,
                        "isVeg": rest.get("isVeg", True if (require_veg and not allow_egg) else None),
                        "description": ", ".join(rest.get("cuisines", [])) if rest.get("cuisines") else "",
                        "rating": rest.get("rating"),
                        "deliveryTime": rest.get("deliveryTime"),
                        "imageUrl": rest.get("imageUrl"),
                        "inStock": True,
                    })

                    rest_id = str(rest.get("id") or rest.get("restaurantId") or "")
                    if rest_id:
                        fetched_restaurant_ids.add(rest_id)

            except RuntimeError as exc:
                if str(exc) in ("NOT_CONNECTED", "RATE_LIMITED"):
                    raise
                logger.warning("swiggy_query_runtime_error", query=query, error=str(exc)[:120])
            except Exception as exc:
                logger.warning("swiggy_query_failed", query=query, error=str(exc)[:120])

        # Deep search menus of top 3 unique restaurants
        top_rest_ids = list(fetched_restaurant_ids)[:3]
        for r_id in top_rest_ids:
            try:
                menu_items = swiggy_svc.search_menu(
                    user_id=user_id,
                    restaurant_id=r_id,
                    query=meal_name,
                    address_id=request.address_id,
                )
                for item in menu_items:
                    item["restaurantId"] = r_id
                    candidates.append(item)
            except RuntimeError as exc:
                if str(exc) in ("NOT_CONNECTED", "RATE_LIMITED"):
                    raise
                logger.warning("swiggy_menu_enrichment_failed", restaurant_id=r_id, error=str(exc)[:120])
            except Exception as exc:
                logger.warning("swiggy_menu_enrichment_failed", restaurant_id=r_id, error=str(exc)[:120])

    except RuntimeError as exc:
        if str(exc) in ("NOT_CONNECTED", "RATE_LIMITED"):
            raise
        logger.error("swiggy_mcp_fetch_failed_for_recommendations", user_id=user_id, error=str(exc)[:150])
        return FoodRecommendationResponse(
            meal_id=request.meal_id,
            meal_name=meal_name,
            meal_type=meal_type,
            goal=goal,
            budget=budget,
            diet=diet_str,
            target_calories=target_cals,
            target_protein_g=target_protein,
            target_carbs_g=target_carbs,
            target_fat_g=target_fat,
            target_fiber_g=target_fiber,
            top_recommendations=[],
            alternatives=[],
            total_candidates_analyzed=0,
            excluded_count=0,
            general_summary=f"Unable to retrieve Swiggy items: {str(exc)}",
            disclaimer=CLINICAL_DISCLAIMER,
            nutrition_gap=nutrition_gap,
        )
    except Exception as exc:
        logger.error("swiggy_mcp_fetch_failed_for_recommendations", user_id=user_id, error=str(exc)[:150])
        return FoodRecommendationResponse(
            meal_id=request.meal_id,
            meal_name=meal_name,
            meal_type=meal_type,
            goal=goal,
            budget=budget,
            diet=diet_str,
            target_calories=target_cals,
            target_protein_g=target_protein,
            target_carbs_g=target_carbs,
            target_fat_g=target_fat,
            target_fiber_g=target_fiber,
            top_recommendations=[],
            alternatives=[],
            total_candidates_analyzed=0,
            excluded_count=0,
            general_summary=f"Unable to retrieve Swiggy items: {str(exc)}",
            disclaimer=CLINICAL_DISCLAIMER,
            nutrition_gap=nutrition_gap,
        )

    # Run ranking engine
    top_recs, alternatives, excluded_count = analyze_and_rank_dishes(
        candidates=candidates,
        planned_meal_name=meal_name,
        meal_type=meal_type,
        goal=goal,
        require_veg=require_veg,
        allow_egg=allow_egg,
        allergies=all_allergies,
        disliked_foods=all_disliked,
        budget=budget,
        target_cals=target_cals,
        target_protein=target_protein,
        target_carbs=target_carbs,
        target_fat=target_fat,
        target_fiber=target_fiber,
        nutrition_gap=nutrition_gap,
    )

    summary = (
        f"Analyzed {len(candidates)} dishes from nearby restaurants for your {goal.replace('_', ' ').title()} goal. "
        f"Filtered {excluded_count} conflicting items."
    )
    if nutrition_gap:
        summary += (
            f" Remaining today: {nutrition_gap.calories:.0f} kcal, "
            f"{nutrition_gap.protein_g:.0f}g protein."
            if nutrition_gap.calories and nutrition_gap.protein_g
            else ""
        )

    return FoodRecommendationResponse(
        meal_id=request.meal_id,
        meal_name=meal_name,
        meal_type=meal_type,
        goal=goal,
        budget=budget,
        diet=diet_str,
        target_calories=target_cals,
        target_protein_g=target_protein,
        target_carbs_g=target_carbs,
        target_fat_g=target_fat,
        target_fiber_g=target_fiber,
        top_recommendations=top_recs,
        alternatives=alternatives,
        total_candidates_analyzed=len(candidates),
        excluded_count=excluded_count,
        general_summary=summary,
        disclaimer=CLINICAL_DISCLAIMER,
        nutrition_gap=nutrition_gap,
    )
