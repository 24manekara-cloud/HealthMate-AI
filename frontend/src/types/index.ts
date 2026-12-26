/**
 * Global TypeScript type definitions for the HealthMate AI application.
 * These mirror the Pydantic schemas from the backend API.
 */

// ── Auth ────────────────────────────────────────────────────────────────────

export interface Token {
  access_token: string
  token_type: string
}

export interface UserRead {
  id: number
  email: string
  is_active: boolean
  created_at: string
}

// ── Profile ──────────────────────────────────────────────────────────────────

export type GoalType = 'lose_weight' | 'gain_muscle' | 'maintain' | 'eat_healthy'
export type ActivityLevel = 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active'
export type GenderType = 'male' | 'female' | 'other'

export interface UserProfile {
  id: number
  user_id: number
  full_name: string | null
  age: number | null
  gender: GenderType | null
  height_cm: number | null
  weight_kg: number | null
  goal: GoalType | null
  activity_level: ActivityLevel | null
  target_calories: number | null
  dietary_preferences: string[]
  allergies: string[]
  disliked_foods: string[]
  target_protein_g: number | null
  target_carbs_g: number | null
  target_fat_g: number | null
  target_fiber_g?: number | null
  country?: string | null
  region?: string | null
  preferred_cuisines?: string[]
  favorite_ingredients?: string[]
  cultural_restrictions?: string[]
  spice_level?: string | null
  budget_per_day?: number | null
  cooking_time_preference?: string | null
  food_source_preference?: string | null
  notes: string | null
  created_at: string
  updated_at: string
}

export type ProfileCreate = Omit<UserProfile, 'id' | 'user_id' | 'created_at' | 'updated_at'>

// ── Food Log ─────────────────────────────────────────────────────────────────

export type MealType = 'breakfast' | 'lunch' | 'dinner' | 'snack'

export interface FoodLog {
  id: number
  user_id: number
  food_name: string
  brand: string | null
  meal_type: MealType
  quantity: number
  unit: string
  calories: number | null
  protein_g: number | null
  carbs_g: number | null
  fat_g: number | null
  fiber_g: number | null
  sugar_g: number | null
  sodium_mg: number | null
  logged_date: string
  logged_at: string
}

export interface FoodLogCreate {
  food_name: string
  brand?: string | null
  meal_type: MealType
  quantity: number
  unit?: string
  calories?: number | null
  protein_g?: number | null
  carbs_g?: number | null
  fat_g?: number | null
  fiber_g?: number | null
  sugar_g?: number | null
  sodium_mg?: number | null
  logged_date: string
}

// ── Meal Plan ─────────────────────────────────────────────────────────────────

export interface MealPlanItem {
  id: number
  meal_type: MealType
  food_name: string
  quantity: number
  unit: string
  calories: number | null
  protein_g: number | null
  carbs_g: number | null
  fat_g: number | null
  fiber_g?: number | null
  ingredients_list?: Array<{
    item?: string
    name?: string
    quantity?: number
    amount_g?: number
    unit?: string
    calories?: number
  }>
  source_citation?: string | null
  source_url?: string | null
  confidence_level?: string | null
  nutrition_verified?: boolean
  cuisine?: string | null
  primary_protein?: string | null
  cooking_method?: string | null
  prep_time_minutes?: number | null
  fingerprint?: string | null
  substitutions: Array<{
    food_name: string
    quantity: number
    unit: string
    calories: number
  }>
  rationale: string | null
  sort_order: number
}

export interface MealPlan {
  id: number
  user_id: number
  title: string
  description: string | null
  plan_date: string
  total_calories: number | null
  total_protein_g: number | null
  total_carbs_g: number | null
  total_fat_g: number | null
  total_fiber_g?: number | null
  target_comparison?: any
  rag_sources_used?: string[]
  ai_explanation: string | null
  langgraph_run_id: string | null
  status?: string
  rating?: number | null
  is_favorite?: boolean
  is_active: boolean
  created_at: string
  items: MealPlanItem[]
}

export interface MealPlanGenerateRequest {
  plan_date: string
  override_calories?: number
  special_instructions?: string
  cooldown_days?: number
  candidate_count?: number
  novelty_weight?: number
  country?: string
  region?: string
  preferred_cuisines?: string[]
  spice_level?: string
  cultural_restrictions?: string[]
  budget?: number
  food_source_preference?: string
}

export interface MealPlanFeedbackRequest {
  feedback_type: 'like' | 'dislike' | 'favorite' | 'consumed' | 'rejected' | 'skipped'
  rating?: number
  comment?: string
}

export interface MealPlanItemSwapRequest {
  new_food_name: string
  new_quantity: number
  new_unit: string
  new_calories: number
  new_protein_g?: number
  new_carbs_g?: number
  new_fat_g?: number
  new_rationale?: string
}

// ── Nutrition ─────────────────────────────────────────────────────────────────

export interface NutritionSummary {
  log_date: string
  total_calories: number
  total_protein_g: number
  total_carbs_g: number
  total_fat_g: number
  total_fiber_g: number
  total_sugar_g: number
  total_sodium_mg: number
}

export interface NutritionInsights {
  summary: string
  highlights: string[]
  recommendations: string[]
  goal_alignment: string
  is_ai_generated: boolean
  period_days: number
  logged_days: number
}

// ── What-If Simulator ─────────────────────────────────────────────────────────

export interface WhatIfRequest {
  original_food: string
  substitute_food: string
  quantity: number
  unit: string
}

export interface WhatIfResponse {
  original_nutrition: Record<string, number>
  substitute_nutrition: Record<string, number>
  delta: Record<string, number>
  ai_commentary: string
}

// ── API Errors ────────────────────────────────────────────────────────────────

export interface ApiError {
  detail: string
}

// ── Swiggy MCP ────────────────────────────────────────────────────────────────

export interface SwiggyStatus {
  connected: boolean
  expires_at?: number
  expired?: boolean
}

/** A delivery address as returned by Swiggy's get_addresses tool. */
export interface SwiggyAddress {
  /** The ID used in restaurant-search calls. Field name may vary. */
  addressId?: string
  id?: string
  address?: string
  addressLine?: string
  addressCategory?: string
  addressTag?: string
  phoneNumber?: string
  line1?: string
  landmark?: string
  type?: string
  label?: string
  [key: string]: unknown
}

export interface SwiggyAddressesResponse {
  addresses: SwiggyAddress[]
  count: number
  note: string
}

export interface SwiggyRestaurantSearchRequest {
  address_id: string
  meal_name: string
  meal_type: string
  vegetarian?: boolean
  diet_preference?: string
}

/** A restaurant as returned by Swiggy's search_restaurants tool. */
export interface SwiggyRestaurant {
  restaurantId?: string
  id?: string
  name?: string
  cuisines?: string[]
  rating?: string | number
  deliveryTime?: string
  minOrder?: string | number
  isVeg?: boolean
  offerText?: string
  imageUrl?: string
  [key: string]: unknown
}

export interface SwiggyRestaurantSearchResponse {
  query: string
  address_id: string
  vegetarian_filter: boolean
  restaurants: SwiggyRestaurant[]
  count: number
  disclaimer: string
}

export interface SwiggyMenuSearchRequest {
  address_id: string
  restaurant_id: string
  meal_name: string
}

export interface SwiggyMenuItem {
  itemId?: string
  id?: string
  name?: string
  price?: number | string
  isVeg?: boolean
  category?: string
  description?: string
  [key: string]: unknown
}

export interface SwiggyMenuSearchResponse {
  restaurant_id: string
  query: string
  items: SwiggyMenuItem[]
  count: number
  disclaimer: string
}

// ── Swiggy Nutrition Search (Smart Recommendation Agent) ──────────────────────

export interface NutritionSearchRequest {
  address_id: string
  meal_name?: string
  meal_type?: string
  goal?: string
  diet?: string
  budget?: number
  target_calories?: number
  target_protein_g?: number
  target_carbs_g?: number
  target_fat_g?: number
  target_fiber_g?: number
  allergies?: string[]
  disliked_foods?: string[]
  use_food_log_gap?: boolean
  log_date?: string
}

export interface NutritionGap {
  calories: number | null
  protein_g: number | null
  carbs_g: number | null
  fat_g: number | null
  fiber_g: number | null
  consumed_calories: number
  consumed_protein_g: number
  consumed_carbs_g: number
  consumed_fat_g: number
  consumed_fiber_g: number
  daily_target_calories: number | null
  daily_target_protein_g: number | null
  daily_target_carbs_g: number | null
  daily_target_fat_g: number | null
}

export interface ScoreBreakdown {
  nutrition_suitability: number
  meal_match: number
  dietary_compatibility: number
  budget_fit: number
  portion_suitability: number
}

export interface ScoredDishRecommendation {
  dish_id: string
  dish_name: string
  restaurant_id: string
  restaurant_name: string
  price: number | null
  is_veg: boolean | null
  description: string | null
  rating: number | null
  delivery_time: string | null
  image_url: string | null
  in_stock: boolean
  portion_size: string | null
  nutrition_data_available: boolean
  calories: number | null
  protein_g: number | null
  carbs_g: number | null
  fat_g: number | null
  fiber_g: number | null
  data_completeness: 'complete' | 'partial' | 'minimal'
  data_completeness_pct: number
  provisional: boolean
  total_score: number
  score_breakdown: ScoreBreakdown
  rank: number
  recommendation_badge: string
  explanation: string
  warnings: string[]
  swiggy_url: string
  nutrition_gap_context: string | null
}

export interface NutritionSearchResponse {
  meal_name: string
  meal_type: string
  goal: string
  budget: number | null
  diet: string | null
  target_calories: number | null
  target_protein_g: number | null
  target_carbs_g: number | null
  target_fat_g: number | null
  target_fiber_g: number | null
  top_recommendations: ScoredDishRecommendation[]
  alternatives: ScoredDishRecommendation[]
  total_candidates_analyzed: number
  excluded_count: number
  general_summary: string
  disclaimer: string
  nutrition_gap: NutritionGap | null
}
