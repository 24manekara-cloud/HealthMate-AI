"""
Recipe presentation helpers: food images with attribution, cooking steps, serving size.
Uses only curated Unsplash photograph URLs (valid HTTPS) mapped by dish keywords.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


# (keywords, image_url, attribution)
_FOOD_IMAGES: List[Tuple[List[str], str, str]] = [
    (["poha"], "https://images.unsplash.com/photo-1630409346824-4f8da24a7c53?w=800&q=80", "Photo via Unsplash"),
    (["upma", "semolina"], "https://images.unsplash.com/photo-1574894709920-11b28be1f8b4?w=800&q=80", "Photo via Unsplash"),
    (["idli", "dosa"], "https://images.unsplash.com/photo-1630383249896-424e482df921?w=800&q=80", "Photo via Unsplash"),
    (["paratha", "roti", "chapati"], "https://images.unsplash.com/photo-1571091718767-18b5b1457add?w=800&q=80", "Photo via Unsplash"),
    (["oat", "overnight oats", "granola"], "https://images.unsplash.com/photo-1517673132405-a56a62b18caf?w=800&q=80", "Photo via Unsplash"),
    (["yogurt", "parfait", "curd"], "https://images.unsplash.com/photo-1488477181946-6428a2920089?w=800&q=80", "Photo via Unsplash"),
    (["paneer"], "https://images.unsplash.com/photo-1631452180539-96aca7d48617?w=800&q=80", "Photo via Unsplash"),
    (["dal", "dahl", "lentil"], "https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=800&q=80", "Photo via Unsplash"),
    (["rajma", "chole", "chickpea", "chana"], "https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=800&q=80", "Photo via Unsplash"),
    (["khichdi", "rice"], "https://images.unsplash.com/photo-1536304993881-ff86e0c9e8d1?w=800&q=80", "Photo via Unsplash"),
    (["salad"], "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&q=80", "Photo via Unsplash"),
    (["salmon", "fish", "cod", "tilapia", "rohu"], "https://images.unsplash.com/photo-1467003909585-2f8a72700288?w=800&q=80", "Photo via Unsplash"),
    (["chicken"], "https://images.unsplash.com/photo-1532550907401-a532c00947da?w=800&q=80", "Photo via Unsplash"),
    (["tofu", "stir-fry", "stir fry"], "https://images.unsplash.com/photo-1546069901-d5bfd2cbfb1f?w=800&q=80", "Photo via Unsplash"),
    (["egg", "huevos", "omelette"], "https://images.unsplash.com/photo-1525351484163-7529414344d8?w=800&q=80", "Photo via Unsplash"),
    (["burrito", "taco", "mexican"], "https://images.unsplash.com/photo-1565299585323-38d6b0865b47?w=800&q=80", "Photo via Unsplash"),
    (["quinoa"], "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=800&q=80", "Photo via Unsplash"),
    (["makhana", "foxnut", "chaat", "sprout"], "https://images.unsplash.com/photo-1606491048802-8342506d6471?w=800&q=80", "Photo via Unsplash"),
    (["apple", "almond", "fruit", "berry"], "https://images.unsplash.com/photo-1610832958506-aa56368176cf?w=800&q=80", "Photo via Unsplash"),
    (["edamame"], "https://images.unsplash.com/photo-1564894809611-1742fc40ed80?w=800&q=80", "Photo via Unsplash"),
]

_MEAL_FALLBACKS = {
    "breakfast": (
        "https://images.unsplash.com/photo-1533089860892-a7c6f0a88666?w=800&q=80",
        "Breakfast photo via Unsplash",
    ),
    "lunch": (
        "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&q=80",
        "Lunch photo via Unsplash",
    ),
    "dinner": (
        "https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=800&q=80",
        "Dinner photo via Unsplash",
    ),
    "snack": (
        "https://images.unsplash.com/photo-1606491048802-8342506d6471?w=800&q=80",
        "Snack photo via Unsplash",
    ),
}


def resolve_food_image(food_name: str, meal_type: str = "lunch") -> Tuple[str, str]:
    lower = (food_name or "").lower()
    for keys, url, attr in _FOOD_IMAGES:
        if any(k in lower for k in keys):
            return url, attr
    return _MEAL_FALLBACKS.get(meal_type, _MEAL_FALLBACKS["lunch"])


def default_instructions(food_name: str, cooking_method: Optional[str] = None) -> List[str]:
    method = (cooking_method or "simmered").replace("/", " and ")
    name = food_name or "this dish"
    return [
        f"Wash and portion the ingredients listed for {name}.",
        f"Prepare using a {method} method over medium heat until cooked through.",
        "Taste, adjust seasoning, and plate the stated serving size.",
        "Serve immediately. Nutrition values on this card are estimates unless marked verified.",
    ]


def serving_label(quantity: Any, unit: str, portion_weight_g: Optional[Any] = None) -> str:
    if portion_weight_g:
        return f"1 serving ({portion_weight_g}g)"
    if quantity and unit:
        return f"{quantity} {unit}"
    return "1 serving"


def enrich_recipe_dict(recipe: Dict[str, Any], meal_type: Optional[str] = None) -> Dict[str, Any]:
    """Attach image, instructions, and serving_size without inventing nutrition."""
    out = dict(recipe)
    slot = meal_type or recipe.get("meal_type") or "lunch"
    name = recipe.get("name") or recipe.get("food_name") or "Recipe"
    img, attr = resolve_food_image(name, slot)
    out.setdefault("image_url", recipe.get("image_url") or img)
    out.setdefault("image_attribution", recipe.get("image_attribution") or attr)
    instructions = recipe.get("instructions")
    if not instructions:
        instructions = default_instructions(name, recipe.get("cooking_method"))
    out["instructions"] = instructions
    qty = recipe.get("quantity") or recipe.get("portion_weight_g") or 1
    unit = recipe.get("unit") or "grams"
    out["serving_size"] = recipe.get("serving_size") or serving_label(
        qty, unit, recipe.get("portion_weight_g")
    )
    if not out.get("source_url"):
        out["source_url"] = recipe.get("url") or recipe.get("source_url") or ""
    if not out.get("source_citation"):
        out["source_citation"] = recipe.get("citation") or recipe.get("source_citation")
    return out


def meal_dict_from_recipe(
    recipe: Dict[str, Any],
    meal_type: str,
    rationale: str = "",
) -> Dict[str, Any]:
    """Normalize a knowledge-base / cached recipe into a meal-plan item dict."""
    enriched = enrich_recipe_dict(recipe, meal_type)
    nutr = enriched.get("nutrition") or {}
    ingredients = enriched.get("ingredients") or enriched.get("ingredients_list") or []
    quantity = enriched.get("portion_weight_g") or enriched.get("quantity") or 250
    calories = nutr.get("calories") if nutr else enriched.get("calories")
    protein = nutr.get("protein_g") if nutr else enriched.get("protein_g")
    carbs = nutr.get("carbs_g") if nutr else enriched.get("carbs_g")
    fat = nutr.get("fat_g") if nutr else enriched.get("fat_g")
    fiber = nutr.get("fiber_g") if nutr else enriched.get("fiber_g")
    confidence = enriched.get("confidence_level") or enriched.get("confidence") or "standard_reference"
    verified = bool(enriched.get("nutrition_verified", confidence in ("verified_lab", "verified", "high")))
    return {
        "recipe_id": enriched.get("id") or enriched.get("recipe_id"),
        "meal_type": meal_type,
        "food_name": enriched.get("name") or enriched.get("food_name"),
        "quantity": quantity,
        "unit": enriched.get("unit") or "grams",
        "calories": calories,
        "protein_g": protein,
        "carbs_g": carbs,
        "fat_g": fat,
        "fiber_g": fiber,
        "ingredients": ingredients,
        "ingredients_list": ingredients,
        "instructions": enriched.get("instructions") or [],
        "serving_size": enriched.get("serving_size"),
        "image_url": enriched.get("image_url"),
        "image_attribution": enriched.get("image_attribution"),
        "source_citation": enriched.get("source_citation") or enriched.get("citation"),
        "source_url": enriched.get("source_url") or enriched.get("url") or "",
        "confidence_level": confidence,
        "nutrition_verified": verified,
        "cuisine": enriched.get("cuisine"),
        "primary_protein": enriched.get("primary_protein"),
        "cooking_method": enriched.get("cooking_method"),
        "prep_time_minutes": enriched.get("prep_time_minutes", 20),
        "substitutions": enriched.get("substitutions") or [],
        "rationale": rationale or enriched.get("rationale") or "",
        "diet_type": enriched.get("diet_type"),
        "allergies": enriched.get("allergies") or [],
    }
