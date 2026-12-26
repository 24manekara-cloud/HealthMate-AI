"""
Recipe retrieval: indexed knowledge base first, then recipe cache, then curated web sources.
Never invents nutrition figures. Newly used recipes are cached for reuse.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

import structlog
from sqlalchemy.orm import Session

from app.ai.rag.nutrition_knowledge_base import RECIPE_KNOWLEDGE_BASE
from app.ai.rag.recipe_enrichment import enrich_recipe_dict, meal_dict_from_recipe
from app.ai.rag.vector_store import nutrition_vector_store
from app.ai.rag.web_grounding import WEB_RECIPE_CATALOG, WebGroundingService
from app.models.meal_plan import RecipeCache
from app.services.meal_personalization_service import rank_recipe_candidates

logger = structlog.get_logger(__name__)


def _diet_type_from_profile(user_profile: Dict[str, Any]) -> Optional[str]:
    diet_prefs = [p.lower() for p in (user_profile.get("dietary_preferences") or [])]
    if "vegan" in diet_prefs:
        return "vegan"
    if "vegetarian" in diet_prefs:
        return "vegetarian"
    if "eggetarian" in diet_prefs:
        return "eggetarian"
    return None


def _cache_key(recipe: Dict[str, Any]) -> str:
    rid = recipe.get("id") or recipe.get("recipe_id") or recipe.get("name") or "unknown"
    return str(rid).strip().lower()[:160]


def get_cached_recipes(db: Optional[Session], meal_type: Optional[str] = None) -> List[Dict[str, Any]]:
    if db is None:
        return []
    q = db.query(RecipeCache)
    if meal_type:
        q = q.filter(RecipeCache.meal_type == meal_type)
    rows = q.all()
    out = []
    for row in rows:
        data = dict(row.recipe_json or {})
        data.setdefault("id", row.recipe_id)
        data.setdefault("source_url", row.source_url)
        out.append(data)
    return out


def upsert_recipe_cache(db: Optional[Session], recipe: Dict[str, Any], meal_type: str) -> None:
    if db is None or not recipe:
        return
    key = _cache_key(recipe)
    now = datetime.now(timezone.utc)
    row = db.query(RecipeCache).filter(RecipeCache.cache_key == key).first()
    payload = enrich_recipe_dict(recipe, meal_type)
    source_url = payload.get("source_url") or payload.get("url") or ""
    if row:
        row.recipe_json = payload
        row.last_used_at = now
        row.source_url = source_url
        row.meal_type = meal_type
    else:
        db.add(
            RecipeCache(
                cache_key=key,
                recipe_id=payload.get("id") or payload.get("recipe_id"),
                meal_type=meal_type,
                source_url=source_url,
                recipe_json=payload,
                created_at=now,
                last_used_at=now,
            )
        )
    try:
        nutrition_vector_store.index_recipe(payload)
    except Exception as exc:
        logger.warning("vector_index_recipe_failed", error=str(exc))


def retrieve_ranked_recipes_for_slot(
    meal_type: str,
    user_profile: Dict[str, Any],
    targets: Dict[str, Any],
    behavior_profile: Optional[Dict[str, Any]] = None,
    special_instructions: Optional[str] = None,
    db: Optional[Session] = None,
    top_k: int = 6,
    exclude_names: Optional[List[str]] = None,
    exclude_recipe_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Retrieve candidates in this order:
    1. Indexed recipe knowledge base (vector store)
    2. Previously cached recipes
    3. Curated trusted-web catalog (only if still short)
    Then rank with preferences, cuisine, diet, prep time, budget, and history.
    """
    diet_type = _diet_type_from_profile(user_profile)
    allergies = user_profile.get("allergies") or []
    cultural = user_profile.get("cultural_restrictions") or []
    country = user_profile.get("country")
    region = user_profile.get("region")
    preferred_cuisines = user_profile.get("preferred_cuisines") or []
    disliked = user_profile.get("disliked_foods") or []
    query = f"{meal_type} {special_instructions or ''} {country or ''} {region or ''}".strip()

    slot_cal = None
    daily = targets.get("calories") or 2000
    slot_cal = {
        "breakfast": round(daily * 0.25),
        "lunch": round(daily * 0.35),
        "dinner": round(daily * 0.30),
        "snack": round(daily * 0.10),
    }.get(meal_type, round(daily * 0.25))

    indexed = nutrition_vector_store.retrieve_recipes(
        query=query,
        meal_type=meal_type,
        diet_type=diet_type,
        allergies=allergies,
        cultural_restrictions=cultural,
        country=country,
        region=region,
        preferred_cuisines=preferred_cuisines,
        disliked_foods=disliked,
        target_calories=slot_cal,
        top_k=8,
        exclude_names=exclude_names,
        exclude_ids=exclude_recipe_ids,
    )

    seen: Set[str] = set()
    merged: List[Dict[str, Any]] = []

    def _add(rec: Dict[str, Any]) -> None:
        rid = str(rec.get("id") or rec.get("name") or "").lower()
        if not rid or rid in seen:
            return
        seen.add(rid)
        merged.append(enrich_recipe_dict(rec, meal_type))

    for rec in indexed:
        _add(rec)

    for rec in get_cached_recipes(db, meal_type=meal_type):
        _add(rec)

    if len(merged) < 3:
        web_hits = WebGroundingService.retrieve_web_recipes(
            meal_type=meal_type,
            diet_type=diet_type,
            allergies=allergies,
            country=country,
        )
        for rec in web_hits:
            _add(rec)
            upsert_recipe_cache(db, rec, meal_type)

    if len(merged) < 2:
        for rec in RECIPE_KNOWLEDGE_BASE:
            if rec.get("meal_type") == meal_type:
                _add(rec)

    ranked = rank_recipe_candidates(
        recipes=merged,
        user_profile=user_profile,
        behavior_profile=behavior_profile or {},
        meal_type=meal_type,
        slot_calorie_target=slot_cal,
        exclude_names=exclude_names or [],
        exclude_recipe_ids=exclude_recipe_ids or [],
    )
    return ranked[:top_k]


def retrieve_slots(
    user_profile: Dict[str, Any],
    targets: Dict[str, Any],
    behavior_profile: Optional[Dict[str, Any]] = None,
    special_instructions: Optional[str] = None,
    db: Optional[Session] = None,
    include_snacks: bool = True,
) -> Dict[str, List[Dict[str, Any]]]:
    recent = behavior_profile.get("recent_foods_cooldown") if behavior_profile else None
    exclude_names = [item.get("food_name") for item in (recent or []) if item.get("food_name")]
    slots = ["breakfast", "lunch", "dinner"]
    if include_snacks:
        slots.append("snack")
    results: Dict[str, List[Dict[str, Any]]] = {}
    used_ids: List[str] = []
    used_names: List[str] = list(exclude_names)
    for slot in slots:
        ranked = retrieve_ranked_recipes_for_slot(
            meal_type=slot,
            user_profile=user_profile,
            targets=targets,
            behavior_profile=behavior_profile,
            special_instructions=special_instructions,
            db=db,
            top_k=4,
            exclude_names=used_names,
            exclude_recipe_ids=used_ids,
        )
        results[slot] = ranked
        if ranked:
            used_ids.append(str(ranked[0].get("id") or ""))
            used_names.append(ranked[0].get("name") or "")
            upsert_recipe_cache(db, ranked[0], slot)
    return results


def recipes_as_meals(
    slot_recipes: Dict[str, List[Dict[str, Any]]],
    targets: Dict[str, Any],
) -> List[Dict[str, Any]]:
    meals = []
    daily = targets.get("calories") or 2000
    slot_cal = {
        "breakfast": round(daily * 0.25),
        "lunch": round(daily * 0.35),
        "dinner": round(daily * 0.30),
        "snack": round(daily * 0.10),
    }
    for slot, recipes in slot_recipes.items():
        if not recipes:
            continue
        rec = recipes[0]
        rationale = (
            f"Ranked from indexed recipes using your preferences and {slot} calorie target "
            f"of ~{slot_cal.get(slot)} kcal. Source: {rec.get('citation') or rec.get('source_citation') or 'recipe index'}."
        )
        meals.append(meal_dict_from_recipe(rec, slot, rationale=rationale))
    return meals
