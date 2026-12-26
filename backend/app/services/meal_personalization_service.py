"""
Meal Personalization Service – Dynamic Behavioral Profiling, Duplicate Detection,
and Multi-Criteria Recommendation Scoring for HealthMate AI.
"""
from __future__ import annotations

import hashlib
import math
import re
from datetime import date, datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple

import structlog

logger = structlog.get_logger(__name__)

# Standard culinary stopwords
STOPWORDS = {
    "with", "and", "in", "the", "a", "an", "of", "style", "special",
    "hot", "fresh", "delicious", "classic", "plate", "full", "half",
    "homemade", "crispy", "healthy", "simple", "easy", "quick",
}

# Protein classification mapping
PROTEIN_KEYWORDS: Dict[str, str] = {
    "chicken": "chicken",
    "turkey": "turkey",
    "fish": "fish",
    "salmon": "fish",
    "tuna": "fish",
    "shrimp": "seafood",
    "prawn": "seafood",
    "egg": "egg",
    "eggs": "egg",
    "tofu": "tofu",
    "paneer": "paneer",
    "lentil": "lentils",
    "lentils": "lentils",
    "dal": "lentils",
    "chickpea": "chickpeas",
    "chickpeas": "chickpeas",
    "black bean": "beans",
    "beans": "beans",
    "beef": "beef",
    "pork": "pork",
    "lamb": "lamb",
    "edamame": "edamame",
    "seitan": "seitan",
    "tempeh": "tempeh",
    "greek yogurt": "yogurt",
    "cottage cheese": "cottage_cheese",
}

# Cooking methods
COOKING_METHOD_KEYWORDS: Dict[str, str] = {
    "grilled": "grilled",
    "grill": "grilled",
    "baked": "baked",
    "bake": "baked",
    "roast": "roasted",
    "roasted": "roasted",
    "steamed": "steamed",
    "steam": "steamed",
    "stir-fried": "stir-fried",
    "stir fry": "stir-fried",
    "sauteed": "sauteed",
    "pan-seared": "pan-seared",
    "poached": "poached",
    "boiled": "boiled",
    "slow-cooked": "slow-cooked",
    "raw": "raw",
    "air-fried": "air-fried",
    "braised": "braised",
}

# Standard cuisines for diversity sampling
KNOWN_CUISINES = [
    "Mediterranean", "Indian", "Mexican", "Japanese", "Italian",
    "Thai", "Greek", "Middle Eastern", "Vietnamese", "Korean",
    "American", "French", "Spanish",
]

# Strict Non-Veg indicators for vegetarian safety
STRICT_NON_VEG = {
    "chicken", "mutton", "fish", "egg", "eggs", "prawn", "prawns", "seafood",
    "beef", "pork", "lamb", "bacon", "meat", "crab", "squid", "salmon", "tuna",
    "turkey", "duck", "ham", "sausage", "pepperoni", "anchovy", "gelatin",
}


# ── 1. Canonical Tokenization & Fingerprinting ──────────────────────────────────

def tokenize_meal_text(text: str) -> Set[str]:
    """Tokenize text into lowercase alphanumeric stems, removing stopwords."""
    if not text:
        return set()
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())
    words = cleaned.split()
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def compute_recipe_fingerprint(food_name: str, ingredients: Optional[str] = None, meal_type: Optional[str] = None) -> str:
    """
    Generate a normalized deterministic SHA256 fingerprint for recipe duplicate detection.
    Combines sorted canonical tokens of food name, meal type, and ingredients.
    """
    name_tokens = sorted(list(tokenize_meal_text(food_name)))
    ing_tokens = sorted(list(tokenize_meal_text(ingredients or "")))
    m_type = (meal_type or "").lower().strip()

    canonical_repr = f"type:{m_type}|name:{'_'.join(name_tokens)}|ing:{'_'.join(ing_tokens)}"
    return hashlib.sha256(canonical_repr.encode("utf-8")).hexdigest()[:16]


def extract_primary_protein(food_name: str, ingredients: Optional[str] = None) -> Optional[str]:
    """Identify the dominant protein source from name and ingredients."""
    combined = f"{food_name} {ingredients or ''}".lower()
    for kw, protein in PROTEIN_KEYWORDS.items():
        if re.search(r"\b" + re.escape(kw) + r"\b", combined):
            return protein
    return None


def extract_cooking_method(food_name: str, rationale: Optional[str] = None) -> Optional[str]:
    """Identify the primary cooking method from text."""
    combined = f"{food_name} {rationale or ''}".lower()
    for kw, method in COOKING_METHOD_KEYWORDS.items():
        if re.search(r"\b" + re.escape(kw) + r"\b", combined):
            return method
    return None


# ── 2. Similarity & Duplicate Detection ─────────────────────────────────────────

def calculate_jaccard_similarity(tokens_a: Set[str], tokens_b: Set[str]) -> float:
    """Compute Jaccard token overlap between two sets."""
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = tokens_a.intersection(tokens_b)
    union = tokens_a.union(tokens_b)
    return len(intersection) / len(union)


def is_exact_duplicate(
    candidate_name: str,
    candidate_type: str,
    recent_items: List[Dict[str, Any]],
    cooldown_days: int = 7,
    reference_date: Optional[date] = None,
) -> Tuple[bool, Optional[str]]:
    """
    Check if a candidate meal is an exact duplicate within the cooldown window.
    Compares normalized name and fingerprint.
    """
    ref_date = reference_date or date.today()
    candidate_fingerprint = compute_recipe_fingerprint(candidate_name, meal_type=candidate_type)
    cand_tokens = tokenize_meal_text(candidate_name)

    for item in recent_items:
        item_date = item.get("plan_date")
        if item_date:
            if isinstance(item_date, str):
                try:
                    item_date = date.fromisoformat(item_date)
                except ValueError:
                    item_date = None
            if item_date and (ref_date - item_date).days > cooldown_days:
                continue  # Outside cooldown window, eligible again!

        item_name = item.get("food_name", "")
        item_fingerprint = item.get("fingerprint") or compute_recipe_fingerprint(
            item_name, meal_type=item.get("meal_type")
        )

        if candidate_fingerprint == item_fingerprint:
            return True, f"Exact duplicate of '{item_name}' generated on {item_date or 'recently'}"

        # Also check exact token equality
        if cand_tokens and cand_tokens == tokenize_meal_text(item_name):
            return True, f"Exact match with '{item_name}' within {cooldown_days}-day cooldown"

    return False, None


def is_near_duplicate(
    candidate_name: str,
    candidate_type: str,
    recent_items: List[Dict[str, Any]],
    threshold: float = 0.65,
    cooldown_days: int = 5,
    reference_date: Optional[date] = None,
) -> Tuple[bool, Optional[str]]:
    """
    Check if candidate meal is substantially similar (>threshold overlap) to a recent meal.
    """
    ref_date = reference_date or date.today()
    cand_tokens = tokenize_meal_text(candidate_name)
    if not cand_tokens:
        return False, None

    for item in recent_items:
        item_date = item.get("plan_date")
        if item_date:
            if isinstance(item_date, str):
                try:
                    item_date = date.fromisoformat(item_date)
                except ValueError:
                    item_date = None
            if item_date and (ref_date - item_date).days > cooldown_days:
                continue

        # Only compare meals of same or similar category
        item_type = item.get("meal_type", "")
        if candidate_type and item_type and candidate_type != item_type:
            continue

        item_tokens = tokenize_meal_text(item.get("food_name", ""))
        sim = calculate_jaccard_similarity(cand_tokens, item_tokens)
        if sim >= threshold:
            return True, (
                f"Near duplicate ({int(sim*100)}% similarity) of recent meal '{item.get('food_name')}'"
            )

    return False, None


# ── 3. Dynamic Behavioral Profile Builder ──────────────────────────────────────

def build_user_behavior_profile(
    user_id: int,
    user_profile: Dict[str, Any],
    recent_meal_plans: List[Dict[str, Any]],
    recent_food_logs: List[Dict[str, Any]],
    feedback_records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Construct a dynamic personalization profile from historical actions:
      - Consumed meals (from FoodLog + MealPlan status='consumed')
      - Saved / Favorited meals (weight: +4.0)
      - Liked meals (weight: +2.0)
      - Disliked / Rejected meals (weight: -5.0)
      - Skipped meals (weight: -1.5)
      - Recency decay: e^(-0.1 * delta_days)
    """
    now = datetime.now(timezone.utc)
    today = date.today()

    cuisine_scores: Dict[str, float] = {}
    protein_counts: Dict[str, float] = {}
    cooking_method_counts: Dict[str, float] = {}
    disliked_ingredients: Set[str] = set(user_profile.get("disliked_foods") or [])
    loved_ingredients: Set[str] = set()
    recent_foods_cooldown: List[Dict[str, Any]] = []

    # 1. Process explicit feedback records
    feedback_by_plan: Dict[int, Dict[str, Any]] = {}
    for fb in feedback_records:
        plan_id = fb.get("meal_plan_id")
        if plan_id:
            feedback_by_plan[plan_id] = fb

    # Feedback weight scale
    FEEDBACK_WEIGHTS = {
        "favorite": 4.0,
        "like": 2.0,
        "consumed": 3.0,
        "saved": 1.5,
        "skipped": -1.5,
        "dislike": -5.0,
        "rejected": -5.0,
    }

    # 2. Process historical meal plans
    for plan in recent_meal_plans:
        plan_date = plan.get("plan_date")
        if isinstance(plan_date, str):
            try:
                p_date = date.fromisoformat(plan_date)
            except ValueError:
                p_date = today
        elif isinstance(plan_date, date):
            p_date = plan_date
        else:
            p_date = today

        days_ago = max(0, (today - p_date).days)
        decay = math.exp(-0.08 * days_ago)  # recency decay factor (8% per day)

        plan_id = plan.get("id")
        fb = feedback_by_plan.get(plan_id)
        status = plan.get("status", "generated")

        # Determine aggregate weight for this plan
        weight = 0.5  # baseline for generated
        if plan.get("is_favorite") or (fb and fb.get("feedback_type") == "favorite"):
            weight = FEEDBACK_WEIGHTS["favorite"]
        elif fb and fb.get("feedback_type") in FEEDBACK_WEIGHTS:
            weight = FEEDBACK_WEIGHTS[fb["feedback_type"]]
        elif status == "consumed":
            weight = FEEDBACK_WEIGHTS["consumed"]
        elif status == "rejected":
            weight = FEEDBACK_WEIGHTS["rejected"]

        effective_weight = weight * decay

        for item in plan.get("items", []):
            food_name = item.get("food_name", "")
            recent_foods_cooldown.append({
                "food_name": food_name,
                "meal_type": item.get("meal_type", ""),
                "plan_date": p_date,
                "fingerprint": item.get("fingerprint"),
                "status": status,
                "weight": effective_weight,
            })

            # Track protein
            protein = item.get("primary_protein") or extract_primary_protein(food_name)
            if protein:
                protein_counts[protein] = protein_counts.get(protein, 0.0) + max(0.1, effective_weight)

            # Track cuisine
            cuisine = item.get("cuisine")
            if cuisine:
                cuisine_scores[cuisine] = cuisine_scores.get(cuisine, 0.0) + effective_weight

            # Track cooking method
            method = item.get("cooking_method") or extract_cooking_method(food_name)
            if method:
                cooking_method_counts[method] = cooking_method_counts.get(method, 0.0) + max(0.1, effective_weight)

            # If user disliked this meal, add key tokens to disliked_ingredients
            if weight < 0:
                tokens = tokenize_meal_text(food_name)
                for t in tokens:
                    if len(t) > 3:
                        disliked_ingredients.add(t)
            elif weight >= 2.0:
                tokens = tokenize_meal_text(food_name)
                for t in tokens:
                    if len(t) > 3:
                        loved_ingredients.add(t)

    # 3. Process FoodLog entries (actual consumption)
    for log in recent_food_logs:
        food_name = log.get("food_name", "")
        log_date = log.get("logged_date")
        if isinstance(log_date, str):
            try:
                l_date = date.fromisoformat(log_date)
            except ValueError:
                l_date = today
        elif isinstance(log_date, date):
            l_date = log_date
        else:
            l_date = today

        days_ago = max(0, (today - l_date).days)
        decay = math.exp(-0.08 * days_ago)
        log_weight = FEEDBACK_WEIGHTS["consumed"] * decay

        recent_foods_cooldown.append({
            "food_name": food_name,
            "meal_type": log.get("meal_type", ""),
            "plan_date": l_date,
            "fingerprint": compute_recipe_fingerprint(food_name, meal_type=log.get("meal_type")),
            "status": "consumed",
            "weight": log_weight,
        })

        protein = extract_primary_protein(food_name)
        if protein:
            protein_counts[protein] = protein_counts.get(protein, 0.0) + log_weight

    # Determine underexplored cuisines
    explored_cuisines = {c.lower() for c in cuisine_scores if cuisine_scores[c] > 0}
    underexplored_cuisines = [
        c for c in KNOWN_CUISINES if c.lower() not in explored_cuisines
    ]

    # Calculate diversity score (0.0 = very repetitive history, 1.0 = highly varied)
    unique_foods = len({item["food_name"].lower() for item in recent_foods_cooldown})
    total_foods = len(recent_foods_cooldown)
    diversity_score = (unique_foods / total_foods) if total_foods > 0 else 1.0

    return {
        "user_id": user_id,
        "cuisine_scores": cuisine_scores,
        "underexplored_cuisines": underexplored_cuisines[:4],
        "protein_counts": protein_counts,
        "cooking_method_counts": cooking_method_counts,
        "disliked_ingredients": list(disliked_ingredients),
        "loved_ingredients": list(loved_ingredients)[:10],
        "recent_foods_cooldown": recent_foods_cooldown,
        "diversity_score": round(diversity_score, 2),
        "total_history_count": total_foods,
    }


# ── 4. Candidate Scoring & Multi-Criteria Ranking ───────────────────────────────

def score_candidate_meal_plan(
    candidate_plan: Dict[str, Any],
    targets: Dict[str, Any],
    user_profile: Dict[str, Any],
    behavior_profile: Dict[str, Any],
    weights: Optional[Dict[str, float]] = None,
    cooldown_days: int = 7,
) -> Tuple[float, Dict[str, float], List[str]]:
    """
    Score a complete candidate meal plan using the 5-dimension rubric:
      - Nutritional Suitability: 30%
      - User Preference Match: 25%
      - Novelty & Diversity: 20%
      - Historical Behavior Match: 15%
      - Practicality: 10%

    Returns: (total_score_0_to_100, dimension_scores, rejection_reasons)
    If any hard eligibility filter fails, total_score is 0 and reasons are populated.
    """
    rejections: List[str] = []

    # Configure weights (default initial weights per requirements)
    w = weights or {
        "nutritional": 0.30,
        "preferences": 0.25,
        "novelty": 0.20,
        "behavior": 0.15,
        "practicality": 0.10,
    }

    meals: List[Dict[str, Any]] = candidate_plan.get("meals") or []
    if not meals:
        return 0.0, {}, ["Empty meal plan candidate"]

    # ── Hard Gate 1: Dietary Restrictions & Allergies ───────────────────────────
    dietary_prefs = [p.lower() for p in (user_profile.get("dietary_preferences") or [])]
    allergies = [a.lower() for a in (user_profile.get("allergies") or [])]
    is_vegetarian = any(dp in ["vegetarian", "vegan"] for dp in dietary_prefs)

    for m in meals:
        fname = m.get("food_name", "").lower()
        rationale = (m.get("rationale") or "").lower()
        full_text = f"{fname} {rationale}"

        # Allergens check
        for allergen in allergies:
            if allergen and allergen in full_text:
                rejections.append(f"Allergen violation: '{allergen}' in '{m.get('food_name')}'")

        # Vegetarian safety check
        if is_vegetarian:
            for nv in STRICT_NON_VEG:
                if re.search(r"\b" + re.escape(nv) + r"\b", full_text):
                    rejections.append(f"Dietary preference violation: non-veg item '{nv}' in '{m.get('food_name')}'")

    if rejections:
        return 0.0, {}, rejections

    # ── Hard Gate 2: Exact Duplicate in Cooldown Window ────────────────────────
    recent_cooldown = behavior_profile.get("recent_foods_cooldown", [])
    for m in meals:
        is_dup, dup_reason = is_exact_duplicate(
            m.get("food_name", ""),
            m.get("meal_type", ""),
            recent_cooldown,
            cooldown_days=cooldown_days,
        )
        if is_dup and dup_reason:
            rejections.append(dup_reason)

    if rejections:
        return 0.0, {}, rejections

    # ── Dimension 1: Nutritional Suitability (30%) ─────────────────────────────
    # Evaluate calorie and macro alignment with calculated targets
    target_cal = targets.get("calories", 2000)
    target_pro = targets.get("protein_g", 150)
    target_carbs = targets.get("carbs_g", 200)
    target_fat = targets.get("fat_g", 67)

    cand_cal = sum(m.get("calories") or 0 for m in meals)
    cand_pro = sum(m.get("protein_g") or 0 for m in meals)
    cand_carbs = sum(m.get("carbs_g") or 0 for m in meals)
    cand_fat = sum(m.get("fat_g") or 0 for m in meals)

    cal_dev = abs(cand_cal - target_cal) / max(target_cal, 1)
    pro_dev = abs(cand_pro - target_pro) / max(target_pro, 1) if target_pro else 0.1
    carbs_dev = abs(cand_carbs - target_carbs) / max(target_carbs, 1) if target_carbs else 0.1
    fat_dev = abs(cand_fat - target_fat) / max(target_fat, 1) if target_fat else 0.1

    # Calorie deviation > 20% severely penalizes
    cal_score = max(0.0, 100.0 * (1.0 - (cal_dev / 0.20)))
    macro_score = max(0.0, 100.0 * (1.0 - ((pro_dev + carbs_dev + fat_dev) / 3.0)))
    nutritional_score = 0.6 * cal_score + 0.4 * macro_score

    # ── Dimension 2: User Preference Match (25%) ────────────────────────────────
    # Check alignment with preferred cuisines, liked proteins, and positive profile tags
    pref_score = 70.0  # neutral baseline
    cuisine_scores = behavior_profile.get("cuisine_scores", {})
    loved_ingredients = set(behavior_profile.get("loved_ingredients", []))

    matched_loves = 0
    matched_preferred_cuisine = 0
    for m in meals:
        f_tokens = tokenize_meal_text(m.get("food_name", ""))
        if loved_ingredients.intersection(f_tokens):
            matched_loves += 1
        m_cuisine = m.get("cuisine")
        if m_cuisine and cuisine_scores.get(m_cuisine, 0) > 0:
            matched_preferred_cuisine += 1

    pref_score += min(20.0, matched_loves * 10.0)
    pref_score += min(10.0, matched_preferred_cuisine * 5.0)
    pref_score = min(100.0, max(0.0, pref_score))

    # ── Dimension 3: Novelty & Diversity (20%) ──────────────────────────────────
    # Rewards variety of proteins, cuisines, and lack of near-duplicates with recent days
    novelty_score = 100.0
    near_dup_penalties = 0

    for m in meals:
        is_near, near_reason = is_near_duplicate(
            m.get("food_name", ""),
            m.get("meal_type", ""),
            recent_cooldown,
            threshold=0.65,
            cooldown_days=5,
        )
        if is_near:
            near_dup_penalties += 25.0

    # Intra-day protein diversity (avoid recommending chicken for all 3 meals)
    proteins_used = [
        m.get("primary_protein") or extract_primary_protein(m.get("food_name", ""))
        for m in meals
    ]
    valid_proteins = [p for p in proteins_used if p]
    if len(valid_proteins) > 1 and len(set(valid_proteins)) < len(valid_proteins):
        near_dup_penalties += 15.0  # repeated protein across meals on the same day

    novelty_score = max(0.0, novelty_score - near_dup_penalties)

    # ── Dimension 4: Historical Behavior Match (15%) ───────────────────────────
    # Penalize ingredients that appeared in disliked or rejected meals
    disliked_ingredients = set(behavior_profile.get("disliked_ingredients", []))
    behavior_score = 80.0
    for m in meals:
        f_tokens = tokenize_meal_text(m.get("food_name", ""))
        conflict = disliked_ingredients.intersection(f_tokens)
        if conflict:
            behavior_score -= (len(conflict) * 20.0)

    behavior_score = max(0.0, min(100.0, behavior_score))

    # ── Dimension 5: Practicality (10%) ────────────────────────────────────────
    # Reward reasonable prep times, budget fit, and clear meal structure
    practicality_score = 70.0
    meal_types = {m.get("meal_type") for m in meals}
    if len(meal_types) >= 3:
        practicality_score += 15.0
    else:
        practicality_score -= 20.0

    cook_pref = (user_profile.get("cooking_time_preference") or "").lower()
    preps = [m.get("prep_time_minutes") or 20 for m in meals]
    avg_prep = sum(preps) / max(len(preps), 1)
    if cook_pref in ("quick", "under_20", "fast") and avg_prep <= 20:
        practicality_score += 10.0
    elif cook_pref in ("quick", "under_20", "fast") and avg_prep > 35:
        practicality_score -= 15.0
    elif avg_prep <= 30:
        practicality_score += 5.0

    budget = user_profile.get("budget_per_day")
    if budget is not None:
        try:
            budget_val = float(budget)
        except (TypeError, ValueError):
            budget_val = None
        if budget_val is not None and budget_val <= 250:
            expensive = {"salmon", "prawn", "shrimp", "beef", "lamb"}
            if any(any(x in (m.get("food_name") or "").lower() for x in expensive) for m in meals):
                practicality_score -= 12.0
            else:
                practicality_score += 8.0

    practicality_score = max(0.0, min(100.0, practicality_score))

    # ── Weighted Aggregate Score ──────────────────────────────────────────────
    total_score = (
        w["nutritional"] * nutritional_score
        + w["preferences"] * pref_score
        + w["novelty"] * novelty_score
        + w["behavior"] * behavior_score
        + w["practicality"] * practicality_score
    )

    breakdown = {
        "nutritional": round(nutritional_score, 1),
        "preferences": round(pref_score, 1),
        "novelty": round(novelty_score, 1),
        "behavior": round(behavior_score, 1),
        "practicality": round(practicality_score, 1),
    }

    return round(total_score, 2), breakdown, []


def recipe_violates_restrictions(recipe: Dict[str, Any], user_profile: Dict[str, Any]) -> Optional[str]:
    """Return a rejection reason if the recipe fails diet, allergy, or cultural gates."""
    dietary_prefs = [p.lower() for p in (user_profile.get("dietary_preferences") or [])]
    allergies = [a.lower() for a in (user_profile.get("allergies") or []) if a]
    cultural = [c.lower() for c in (user_profile.get("cultural_restrictions") or []) if c]
    name = (recipe.get("name") or recipe.get("food_name") or "").lower()
    ingredients = recipe.get("ingredients") or recipe.get("ingredients_list") or []
    ing_text = " ".join(
        str(i.get("item") or i.get("name") or i).lower() if isinstance(i, dict) else str(i).lower()
        for i in ingredients
    )
    full_text = f"{name} {ing_text}"

    for allergen in allergies:
        if allergen and allergen in full_text:
            return f"Allergen '{allergen}' present"

    is_vegan = "vegan" in dietary_prefs
    is_veg = any(dp in ("vegetarian", "vegan") for dp in dietary_prefs)
    diet_type = (recipe.get("diet_type") or "").lower()
    if is_vegan and diet_type and diet_type != "vegan":
        return "Not vegan"
    if is_veg:
        for nv in STRICT_NON_VEG:
            if re.search(r"\b" + re.escape(nv) + r"\b", full_text):
                return f"Non-vegetarian ingredient '{nv}'"
    if "jain" in " ".join(cultural) and any(x in full_text for x in ("onion", "garlic", "root")):
        return "Conflicts with Jain restriction"
    return None


def rank_recipe_candidates(
    recipes: List[Dict[str, Any]],
    user_profile: Dict[str, Any],
    behavior_profile: Dict[str, Any],
    meal_type: str,
    slot_calorie_target: Optional[float] = None,
    exclude_names: Optional[List[str]] = None,
    exclude_recipe_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Rank individual recipes for a meal slot by preference, nutrition, variety, time, and budget.
    Unsuitable and recently repeated recipes are dropped when alternatives exist.
    """
    exclude_name_set = {n.strip().lower() for n in (exclude_names or []) if n}
    exclude_id_set = {str(i).strip().lower() for i in (exclude_recipe_ids or []) if i}
    recent = behavior_profile.get("recent_foods_cooldown") or []
    preferred_cuisines = [c.lower() for c in (user_profile.get("preferred_cuisines") or [])]
    cuisine_scores = behavior_profile.get("cuisine_scores") or {}
    cook_pref = (user_profile.get("cooking_time_preference") or "").lower()
    budget = user_profile.get("budget_per_day")
    try:
        budget_val = float(budget) if budget is not None else None
    except (TypeError, ValueError):
        budget_val = None

    eligible: List[Tuple[float, Dict[str, Any]]] = []
    rejected_only: List[Tuple[float, Dict[str, Any]]] = []

    for recipe in recipes:
        rid = str(recipe.get("id") or recipe.get("recipe_id") or "").lower()
        name = recipe.get("name") or recipe.get("food_name") or ""
        if rid and rid in exclude_id_set:
            continue
        if name.lower() in exclude_name_set:
            continue
        violation = recipe_violates_restrictions(recipe, user_profile)
        is_dup, _ = is_exact_duplicate(name, meal_type, recent, cooldown_days=7)
        is_near, _ = is_near_duplicate(name, meal_type, recent, threshold=0.70, cooldown_days=5)

        score = 50.0
        nutr = recipe.get("nutrition") or {}
        calories = nutr.get("calories") if nutr else recipe.get("calories")
        if slot_calorie_target and calories:
            cal_diff = abs(float(calories) - slot_calorie_target) / max(slot_calorie_target, 1)
            score += max(0.0, 20.0 - cal_diff * 20.0)
        cuisine = (recipe.get("cuisine") or "").lower()
        if cuisine and any(p in cuisine or cuisine in p for p in preferred_cuisines):
            score += 15.0
        for k, v in cuisine_scores.items():
            if k and k.lower() in cuisine:
                score += min(10.0, max(0.0, float(v)))
        prep = recipe.get("prep_time_minutes") or 25
        if cook_pref in ("quick", "under_20", "fast"):
            score += 10.0 if prep <= 20 else -8.0
        elif prep <= 30:
            score += 4.0
        if budget_val is not None and budget_val <= 250:
            expensive = {"salmon", "prawn", "shrimp", "beef", "lamb"}
            score += -10.0 if any(x in name.lower() for x in expensive) else 6.0
        if is_near:
            score -= 18.0
        if is_dup:
            score -= 40.0

        if violation or is_dup:
            rejected_only.append((score, recipe))
        else:
            eligible.append((score, recipe))

    pool = eligible if eligible else rejected_only
    pool.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in pool]
