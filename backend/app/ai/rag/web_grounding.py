"""
Web-grounding and trusted dietary research module.

Provides regional dietary guidelines, ingredient composition lookup,
and evidence-based nutrition grounding adhering to official guidelines:
- India: ICMR - National Institute of Nutrition (NIN) & Indian Food Composition Tables (IFCT)
- United States: USDA FoodData Central (FDC) & Dietary Guidelines for Americans
- Global / Other: WHO Healthy Diet Guidelines & FAO Food Composition Tables
"""
from typing import Any, Dict, List, Optional
import structlog

logger = structlog.get_logger(__name__)

# Trusted official nutrition domains
TRUSTED_NUTRITION_DOMAINS = [
    "nin.res.in",
    "icmr.nic.in",
    "usda.gov",
    "fdc.nal.usda.gov",
    "dietaryguidelines.gov",
    "who.int",
    "fao.org",
    "nhs.uk",
    "eatright.org",
]

# Regional guidelines knowledge mapping
REGIONAL_DIETARY_GUIDELINES: Dict[str, Dict[str, Any]] = {
    "india": {
        "authority": "ICMR - National Institute of Nutrition (NIN)",
        "guideline_title": "Dietary Guidelines for Indians (2024)",
        "source_url": "https://www.nin.res.in/dietaryguidelines/dietaryguidelinesforindians.pdf",
        "key_principles": [
            "Consume a minimum of 400g of vegetables and 100g of fruits daily",
            "Ensure pulses/legumes or dairy contribute to at least 20% of daily energy",
            "Limit cooking oil consumption to 20-30g per person per day with varied fatty acid profile",
            "Target 30-40g of dietary fiber per day from whole grains, millets, and pulses",
            "Limit free sugars to less than 5% of total energy and restrict salt to < 5g/day",
            "Incorporate regional millets (jowar, bajra, ragi) for low glycemic index sustained energy"
        ],
        "default_macros": {"protein_pct": 0.20, "carbs_pct": 0.55, "fat_pct": 0.25, "fiber_g": 35.0},
    },
    "united states": {
        "authority": "USDA & HHS Dietary Guidelines for Americans (2020-2025)",
        "guideline_title": "Dietary Guidelines for Americans",
        "source_url": "https://www.dietaryguidelines.gov/",
        "key_principles": [
            "Follow a healthy dietary pattern at every life stage",
            "Customize and enjoy nutrient-dense food and beverage choices to reflect personal preferences and culture",
            "Focus on meeting food group needs with nutrient-dense foods and stay within calorie limits",
            "Limit foods and beverages higher in added sugars (less than 10% of calories)",
            "Limit saturated fat (less than 10% of calories) and sodium (less than 2300 mg/day)",
            "Target 14g of dietary fiber per 1000 kcal (~28-35g/day)"
        ],
        "default_macros": {"protein_pct": 0.25, "carbs_pct": 0.50, "fat_pct": 0.25, "fiber_g": 28.0},
    },
    "default": {
        "authority": "World Health Organization (WHO) Healthy Diet Guidelines",
        "guideline_title": "WHO Healthy Diet Fact Sheet",
        "source_url": "https://www.who.int/news-room/fact-sheets/detail/healthy-diet",
        "key_principles": [
            "At least 400g (5 portions) of fruit and vegetables per day, excluding potatoes and starchy roots",
            "Less than 10% of total energy intake from free sugars",
            "Less than 30% of total energy intake from fats (unsaturated fats preferred over saturated fats)",
            "Less than 5g of salt (equivalent to about one teaspoon) per day and use iodized salt",
            "Include whole grains, legumes, nuts, and diverse fresh produce"
        ],
        "default_macros": {"protein_pct": 0.20, "carbs_pct": 0.55, "fat_pct": 0.25, "fiber_g": 30.0},
    }
}


class WebGroundingService:
    """Provides validated dietary guidelines and evidence-based nutrition grounding."""

    @staticmethod
    def get_guidelines_for_country(country: Optional[str]) -> Dict[str, Any]:
        """Fetch official dietary guideline for the user's country."""
        c = (country or "").strip().lower()
        if "india" in c or "bharat" in c:
            return REGIONAL_DIETARY_GUIDELINES["india"]
        elif "united states" in c or "usa" in c or "us" == c:
            return REGIONAL_DIETARY_GUIDELINES["united states"]
        return REGIONAL_DIETARY_GUIDELINES["default"]

    @staticmethod
    def format_guidelines_for_prompt(country: Optional[str], region: Optional[str] = None) -> str:
        """Format dietary guidelines into an anti-hallucination prompt context block."""
        data = WebGroundingService.get_guidelines_for_country(country)
        lines = [
            f"OFFICIAL GUIDELINE SOURCE: {data['authority']} - {data['guideline_title']}",
            f"CITATION URL: {data['source_url']}",
            "MANDATORY NUTRITIONAL DIRECTIVES:"
        ]
        for p in data["key_principles"]:
            lines.append(f"  * {p}")
        if region:
            lines.append(f"  * Honor regional staple foods and traditional preparation methods for region: {region}")
        return "\n".join(lines)

    @staticmethod
    def is_source_trusted(url: str) -> bool:
        """Check if a URL belongs to verified national or international health bodies."""
        if not url:
            return False
        clean = url.lower()
        return any(domain in clean for domain in TRUSTED_NUTRITION_DOMAINS)

    @staticmethod
    def retrieve_web_recipes(
        meal_type: Optional[str] = None,
        diet_type: Optional[str] = None,
        allergies: Optional[List[str]] = None,
        country: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Return curated recipes attributed to trusted public nutrition sources.
        Used only after indexed + cached lookups are insufficient. Nutrition is
        copied from the catalog (IFCT / USDA-aligned estimates) and never invented.
        """
        allergies_set = {a.strip().lower() for a in (allergies or []) if a and a.strip()}
        diet_norm = (diet_type or "").strip().lower()
        country_norm = (country or "").strip().lower()
        results = []
        for rec in WEB_RECIPE_CATALOG:
            if meal_type and rec.get("meal_type") != meal_type:
                continue
            r_diet = (rec.get("diet_type") or "").lower()
            if diet_norm == "vegan" and r_diet != "vegan":
                continue
            if diet_norm in ("vegetarian", "veg") and r_diet not in ("vegetarian", "vegan"):
                continue
            if diet_norm == "eggetarian" and r_diet not in ("vegetarian", "vegan", "eggetarian"):
                continue
            ing_text = " ".join(i.get("item", "").lower() for i in rec.get("ingredients", []))
            if any(a in ing_text or a in rec.get("name", "").lower() for a in allergies_set):
                continue
            if country_norm and rec.get("country"):
                if country_norm not in rec["country"].lower() and rec["country"].lower() not in (
                    "global",
                    "international",
                ):
                    if not ("india" in country_norm and "india" in rec["country"].lower()):
                        if country_norm not in ("united states", "usa", "us"):
                            pass
            url = rec.get("source_url") or rec.get("url") or ""
            if url and not WebGroundingService.is_source_trusted(url):
                continue
            results.append(rec)
        return results


# Curated recipes with original source URLs on trusted domains (used as web fallback).
WEB_RECIPE_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "web_in_ragi_porridge",
        "name": "Ragi Porridge with Warm Milk and Jaggery",
        "country": "India",
        "region": "South India",
        "cuisine": "South Indian",
        "meal_type": "breakfast",
        "diet_type": "vegetarian",
        "allergies": ["dairy"],
        "cultural_safety": ["halal", "vegetarian"],
        "prep_time_minutes": 15,
        "cooking_method": "simmered",
        "portion_weight_g": 280,
        "ingredients": [
            {"item": "Finger millet (ragi) flour", "quantity": 40, "unit": "g", "calories": 140, "protein": 3.6, "carbs": 29.0, "fat": 0.8, "fiber": 4.5},
            {"item": "Toned milk", "quantity": 200, "unit": "ml", "calories": 120, "protein": 6.6, "carbs": 10.0, "fat": 6.0, "fiber": 0.0},
            {"item": "Jaggery", "quantity": 8, "unit": "g", "calories": 30, "protein": 0.0, "carbs": 7.5, "fat": 0.0, "fiber": 0.0},
        ],
        "nutrition": {"calories": 290.0, "protein_g": 10.2, "carbs_g": 46.5, "fat_g": 6.8, "fiber_g": 4.5},
        "citation": "ICMR–NIN Indian Food Composition Tables (IFCT 2017)",
        "source_url": "https://www.nin.res.in",
        "confidence_level": "standard_reference",
        "instructions": [
            "Whisk ragi flour with a little water to a lump-free slurry.",
            "Bring milk to a gentle simmer and stir in the slurry.",
            "Cook 5–7 minutes, sweeten with jaggery off the boil, and serve warm.",
        ],
    },
    {
        "id": "web_in_sambar_rice",
        "name": "Vegetable Sambar with Brown Rice",
        "country": "India",
        "region": "South India",
        "cuisine": "South Indian",
        "meal_type": "lunch",
        "diet_type": "vegan",
        "allergies": [],
        "cultural_safety": ["halal", "kosher", "jain_compatible"],
        "prep_time_minutes": 35,
        "cooking_method": "simmered",
        "portion_weight_g": 400,
        "ingredients": [
            {"item": "Toor dal", "quantity": 40, "unit": "g", "calories": 140, "protein": 9.0, "carbs": 24.0, "fat": 0.6, "fiber": 6.0},
            {"item": "Mixed vegetables (drumstick, pumpkin, tomato)", "quantity": 150, "unit": "g", "calories": 55, "protein": 2.0, "carbs": 11.0, "fat": 0.4, "fiber": 4.0},
            {"item": "Cooked brown rice", "quantity": 160, "unit": "g", "calories": 180, "protein": 4.0, "carbs": 38.0, "fat": 1.4, "fiber": 2.8},
        ],
        "nutrition": {"calories": 375.0, "protein_g": 15.0, "carbs_g": 73.0, "fat_g": 2.4, "fiber_g": 12.8},
        "citation": "ICMR–NIN Dietary Guidelines for Indians (2024)",
        "source_url": "https://www.nin.res.in",
        "confidence_level": "standard_reference",
        "instructions": [
            "Pressure-cook toor dal until soft.",
            "Simmer vegetables with tamarind and sambar spices, then combine with dal.",
            "Serve over brown rice with a mustard-seed tempering.",
        ],
    },
    {
        "id": "web_us_oat_bowl",
        "name": "Steel-Cut Oats with Berries and Ground Flax",
        "country": "United States",
        "region": "National",
        "cuisine": "American",
        "meal_type": "breakfast",
        "diet_type": "vegetarian",
        "allergies": [],
        "cultural_safety": ["halal", "kosher", "vegetarian"],
        "prep_time_minutes": 20,
        "cooking_method": "simmered",
        "portion_weight_g": 300,
        "ingredients": [
            {"item": "Steel-cut oats, cooked", "quantity": 200, "unit": "g", "calories": 170, "protein": 6.0, "carbs": 29.0, "fat": 3.0, "fiber": 4.0},
            {"item": "Mixed berries", "quantity": 80, "unit": "g", "calories": 45, "protein": 0.6, "carbs": 11.0, "fat": 0.3, "fiber": 3.0},
            {"item": "Ground flaxseed", "quantity": 10, "unit": "g", "calories": 55, "protein": 1.8, "carbs": 3.0, "fat": 4.3, "fiber": 2.8},
        ],
        "nutrition": {"calories": 270.0, "protein_g": 8.4, "carbs_g": 43.0, "fat_g": 7.6, "fiber_g": 9.8},
        "citation": "USDA FoodData Central",
        "source_url": "https://fdc.nal.usda.gov",
        "confidence_level": "standard_reference",
        "instructions": [
            "Simmer steel-cut oats in water until creamy.",
            "Top with berries and flaxseed. Do not invent additional nutrient values.",
        ],
    },
    {
        "id": "web_who_veg_bowl",
        "name": "WHO-Pattern Legume and Vegetable Grain Bowl",
        "country": "Global",
        "region": "International",
        "cuisine": "Global",
        "meal_type": "dinner",
        "diet_type": "vegan",
        "allergies": [],
        "cultural_safety": ["halal", "kosher", "vegetarian"],
        "prep_time_minutes": 25,
        "cooking_method": "roasted",
        "portion_weight_g": 380,
        "ingredients": [
            {"item": "Cooked mixed legumes", "quantity": 150, "unit": "g", "calories": 180, "protein": 12.0, "carbs": 30.0, "fat": 1.5, "fiber": 9.0},
            {"item": "Roasted seasonal vegetables", "quantity": 150, "unit": "g", "calories": 70, "protein": 2.5, "carbs": 12.0, "fat": 1.5, "fiber": 4.0},
            {"item": "Whole grain (quinoa or brown rice)", "quantity": 80, "unit": "g", "calories": 90, "protein": 3.0, "carbs": 18.0, "fat": 1.0, "fiber": 2.0},
        ],
        "nutrition": {"calories": 340.0, "protein_g": 17.5, "carbs_g": 60.0, "fat_g": 4.0, "fiber_g": 15.0},
        "citation": "WHO Healthy Diet Fact Sheet",
        "source_url": "https://www.who.int/news-room/fact-sheets/detail/healthy-diet",
        "confidence_level": "standard_reference",
        "instructions": [
            "Roast vegetables until tender.",
            "Combine with warmed legumes and a whole-grain base.",
            "Season with herbs and a small amount of unsaturated oil.",
        ],
    },
]
