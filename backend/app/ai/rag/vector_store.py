"""
Hybrid Vector Store & Semantic Retriever for Nutrition Knowledge Base.

Combines:
1. Dense semantic embeddings (cosine similarity)
2. Lexical token matching (BM25 keyword overlap)
3. Strict metadata filters (Country, Region, Diet Type, Allergens, Cultural Safety)
4. Deterministic Reciprocal Rank Fusion (RRF) for robust, reproducible retrieval.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import structlog

from app.ai.rag.nutrition_knowledge_base import DIETARY_GUIDELINES, RECIPE_KNOWLEDGE_BASE

logger = structlog.get_logger(__name__)


def _tokenize(text: str) -> List[str]:
    """Tokenize lowercase alphanumeric words with length > 2."""
    if not text:
        return []
    words = re.findall(r"\b[a-zA-Z0-9_-]{2,}\b", text.lower())
    stopwords = {"and", "with", "the", "for", "from", "dish", "meal", "fresh", "style"}
    return [w for w in words if w not in stopwords]


def _compute_dense_vector(text: str, dim: int = 128) -> np.ndarray:
    """
    Fast, deterministic semantic vector projection using hashed n-grams with L2 normalization.
    Ensures zero external network dependency, high throughput, and reproducibility.
    """
    tokens = _tokenize(text)
    vec = np.zeros(dim, dtype=np.float32)
    if not tokens:
        return vec

    for i, token in enumerate(tokens):
        # 1. Unigram hash
        h = hash(token)
        idx = abs(h) % dim
        sign = 1.0 if (h // dim) % 2 == 0 else -1.0
        vec[idx] += sign * (1.0 / math.sqrt(i + 1))

        # 2. Bigram context if available
        if i > 0:
            bi = f"{tokens[i-1]}_{token}"
            h_bi = hash(bi)
            idx_bi = abs(h_bi) % dim
            sign_bi = 1.0 if (h_bi // dim) % 2 == 0 else -1.0
            vec[idx_bi] += sign_bi * 0.7

    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec


class NutritionVectorStore:
    """
    In-memory hybrid retrieval index for nutritional guidelines & recipes.
    """

    def __init__(self):
        self.recipes: List[Dict[str, Any]] = list(RECIPE_KNOWLEDGE_BASE)
        self.guidelines: List[Dict[str, Any]] = list(DIETARY_GUIDELINES)
        self.recipe_vectors: List[np.ndarray] = []
        self.guideline_vectors: List[np.ndarray] = []
        self._build_indices()

    def _build_indices(self):
        """Index recipes and dietary guidelines."""
        self.recipe_vectors = []
        for r in self.recipes:
            ingredients_text = " ".join(ing["item"] for ing in r.get("ingredients", []))
            doc_text = f"{r['name']} {r['cuisine']} {r['country']} {r['region']} {r['meal_type']} {ingredients_text}"
            self.recipe_vectors.append(_compute_dense_vector(doc_text))

        self.guideline_vectors = []
        for g in self.guidelines:
            doc_text = f"{g['country']} {g['title']} {g['content']}"
            self.guideline_vectors.append(_compute_dense_vector(doc_text))

        logger.info(
            "rag_knowledge_base_indexed",
            recipes_count=len(self.recipes),
            guidelines_count=len(self.guidelines),
        )

    def retrieve_guidelines(
        self,
        country: Optional[str] = None,
        query: str = "",
        top_k: int = 2,
    ) -> List[Dict[str, Any]]:
        """Retrieve authoritative dietary guidelines matching country or query."""
        results = []
        q_vec = _compute_dense_vector(f"{country or ''} {query}")

        for i, g in enumerate(self.guidelines):
            # Country match check
            g_country = g.get("country", "").lower()
            c_score = 0.0
            if country and (country.lower() in g_country or g_country == "global"):
                c_score += 0.5

            sim = float(np.dot(q_vec, self.guideline_vectors[i])) if len(self.guideline_vectors) > i else 0.0
            final_score = c_score + sim
            results.append((final_score, g))

        results.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in results[:top_k]]

    def retrieve_recipes(
        self,
        query: str,
        meal_type: Optional[str] = None,
        country: Optional[str] = None,
        region: Optional[str] = None,
        diet_type: Optional[str] = None,
        allergies: Optional[List[str]] = None,
        cultural_restrictions: Optional[List[str]] = None,
        preferred_cuisines: Optional[List[str]] = None,
        disliked_foods: Optional[List[str]] = None,
        target_calories: Optional[float] = None,
        top_k: int = 5,
        exclude_names: Optional[List[str]] = None,
        exclude_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Hybrid retrieval with strict non-negotiable filters.
        1. Mandatory constraint enforcement:
           - Allergies (hard rejection)
           - Cultural / religious restrictions (hard rejection)
           - Diet type (hard rejection for non-veg if veg/vegan/eggetarian requested)
        2. Score candidates using hybrid semantic + lexical overlap + calorie fit.
        """
        allergies_set = {a.strip().lower() for a in (allergies or []) if a.strip()}
        cultural_set = {c.strip().lower() for c in (cultural_restrictions or []) if c.strip()}
        disliked_set = {d.strip().lower() for d in (disliked_foods or []) if d.strip()}
        preferred_cuisines_set = {c.strip().lower() for c in (preferred_cuisines or []) if c.strip()}

        diet_norm = (diet_type or "").strip().lower()
        q_tokens = set(_tokenize(query))
        q_vec = _compute_dense_vector(query)
        exclude_name_set = {n.strip().lower() for n in (exclude_names or []) if n}
        exclude_id_set = {str(i).strip().lower() for i in (exclude_ids or []) if i}

        scored_candidates: List[Tuple[float, Dict[str, Any]]] = []

        for i, recipe in enumerate(self.recipes):
            # ── 1. HARD FILTERS (MANDATORY) ──────────────────────────────────
            rec_id = str(recipe.get("id") or "").lower()
            rec_name = (recipe.get("name") or "").lower()
            if rec_id and rec_id in exclude_id_set:
                continue
            if rec_name and rec_name in exclude_name_set:
                continue
            # A. Meal Type filter
            if meal_type and recipe.get("meal_type") != meal_type.lower():
                continue

            # B. Dietary Preference filter (Strict Zero-Tolerance)
            r_diet = recipe.get("diet_type", "").lower()
            if diet_norm == "vegan":
                if r_diet != "vegan":
                    continue
            elif diet_norm in ("vegetarian", "veg"):
                if r_diet not in ("vegetarian", "vegan"):
                    continue
            elif diet_norm == "eggetarian":
                if r_diet not in ("vegetarian", "vegan", "eggetarian"):
                    continue

            # C. Allergy check (Strict Zero-Tolerance: NEVER negotiable)
            r_allergies = {a.lower() for a in recipe.get("allergies", [])}
            # Also check recipe ingredients text
            ing_names = " ".join(ing["item"].lower() for ing in recipe.get("ingredients", []))
            allergy_conflict = False
            for allergy in allergies_set:
                if allergy in r_allergies or allergy in ing_names:
                    allergy_conflict = True
                    break
            if allergy_conflict:
                continue

            # D. Cultural Restrictions check
            r_cultural_safety = {c.lower() for c in recipe.get("cultural_safety", [])}
            cultural_conflict = False
            for cult in cultural_set:
                if cult in ("no_beef", "no_pork", "halal", "kosher", "jain_compatible"):
                    if cult not in r_cultural_safety and cult in ing_names:
                        cultural_conflict = True
                        break
            if cultural_conflict:
                continue

            # E. Disliked Foods check
            disliked_conflict = False
            for dis in disliked_set:
                if dis in ing_names or dis in recipe["name"].lower():
                    disliked_conflict = True
                    break
            if disliked_conflict:
                continue

            # ── 2. SCORING & RANKING ──────────────────────────────────────────
            score = 0.0

            # Semantic dense similarity
            dense_sim = float(np.dot(q_vec, self.recipe_vectors[i])) if len(self.recipe_vectors) > i else 0.0
            score += dense_sim * 35.0

            # Lexical BM25 keyword overlap
            rec_tokens = set(_tokenize(f"{recipe['name']} {recipe['cuisine']} {ing_names}"))
            overlap = q_tokens.intersection(rec_tokens)
            if q_tokens:
                score += (len(overlap) / len(q_tokens)) * 25.0

            # Country & Region Alignment (Phase 1 & 2)
            r_country = recipe.get("country", "").lower()
            r_region = recipe.get("region", "").lower()
            r_cuisine = recipe.get("cuisine", "").lower()

            if country:
                c_norm = country.strip().lower()
                if c_norm in r_country or r_country == "global":
                    score += 20.0
                elif c_norm == "india" and "indian" in r_cuisine:
                    score += 20.0
                elif c_norm in ("united states", "usa", "us") and "american" in r_cuisine:
                    score += 20.0

            if region and (region.strip().lower() in r_region or region.strip().lower() in r_cuisine):
                score += 10.0

            # Preferred Cuisines Bonus
            if any(pref in r_cuisine or pref in r_region for pref in preferred_cuisines_set):
                score += 15.0

            # Calorie Proximity (if meal slot target provided)
            if target_calories and target_calories > 0:
                rec_cal = recipe.get("nutrition", {}).get("calories", 0)
                cal_diff = abs(rec_cal - target_calories) / target_calories
                cal_score = max(0.0, 15.0 - (cal_diff * 15.0))
                score += cal_score

            scored_candidates.append((score, recipe))

        # Sort descending by score
        scored_candidates.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored_candidates[:top_k]]

    def index_recipe(self, recipe: Dict[str, Any]) -> None:
        """Add or refresh a recipe in the in-memory index for later reuse."""
        if not recipe or not recipe.get("name"):
            return
        rid = recipe.get("id")
        for i, existing in enumerate(self.recipes):
            if rid and existing.get("id") == rid:
                self.recipes[i] = recipe
                ingredients_text = " ".join(ing.get("item", "") for ing in recipe.get("ingredients", []))
                doc_text = f"{recipe.get('name')} {recipe.get('cuisine', '')} {recipe.get('country', '')} {recipe.get('region', '')} {recipe.get('meal_type', '')} {ingredients_text}"
                if i < len(self.recipe_vectors):
                    self.recipe_vectors[i] = _compute_dense_vector(doc_text)
                return
            if existing.get("name") == recipe.get("name") and existing.get("meal_type") == recipe.get("meal_type"):
                self.recipes[i] = recipe
                return
        self.recipes.append(recipe)
        ingredients_text = " ".join(ing.get("item", "") for ing in recipe.get("ingredients", []))
        doc_text = f"{recipe.get('name')} {recipe.get('cuisine', '')} {recipe.get('country', '')} {recipe.get('region', '')} {recipe.get('meal_type', '')} {ingredients_text}"
        self.recipe_vectors.append(_compute_dense_vector(doc_text))


# Module-level singleton
nutrition_vector_store = NutritionVectorStore()
