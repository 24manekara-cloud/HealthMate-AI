/**
 * Domain-specific API service functions.
 * Each function returns typed data from the FastAPI backend.
 */
import apiClient from './client'
import type {
  Token,
  UserRead,
  UserProfile,
  ProfileCreate,
  FoodLog,
  FoodLogCreate,
  MealPlan,
  MealPlanGenerateRequest,
  MealPlanItemSwapRequest,
  NutritionSummary,
  NutritionInsights,
  WhatIfRequest,
  WhatIfResponse,
  SwiggyStatus,
  SwiggyAddressesResponse,
  SwiggyRestaurantSearchRequest,
  SwiggyRestaurantSearchResponse,
  SwiggyMenuSearchRequest,
  SwiggyMenuSearchResponse,
  NutritionSearchRequest,
  NutritionSearchResponse,
} from '@/types'

// ── Auth ─────────────────────────────────────────────────────────────────────

export const authApi = {
  register: (email: string, password: string) =>
    apiClient.post<UserRead>('/auth/register', { email, password }).then((r) => r.data),

  login: (email: string, password: string) => {
    const form = new FormData()
    form.append('username', email)
    form.append('password', password)
    return apiClient
      .post<Token>('/auth/login', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data)
  },

  me: () => apiClient.get<UserRead>('/users/me').then((r) => r.data),
}

// ── Profile ───────────────────────────────────────────────────────────────────

export const profileApi = {
  get: () => apiClient.get<UserProfile>('/profiles/me').then((r) => r.data),
  create: (data: ProfileCreate) =>
    apiClient.post<UserProfile>('/profiles/me', data).then((r) => r.data),
  update: (data: Partial<ProfileCreate>) =>
    apiClient.put<UserProfile>('/profiles/me', data).then((r) => r.data),
}

// ── Food Logs ─────────────────────────────────────────────────────────────────

export const foodLogApi = {
  list: (date?: string) =>
    apiClient
      .get<FoodLog[]>('/food-logs/', { params: date ? { log_date: date } : {} })
      .then((r) => r.data),
  create: (data: FoodLogCreate) =>
    apiClient.post<FoodLog>('/food-logs/', data).then((r) => r.data),
  update: (id: number, data: Partial<FoodLogCreate>) =>
    apiClient.put<FoodLog>(`/food-logs/${id}`, data).then((r) => r.data),
  delete: (id: number) => apiClient.delete(`/food-logs/${id}`),
}

// ── Meal Plans ────────────────────────────────────────────────────────────────

export const mealPlanApi = {
  list: () => apiClient.get<MealPlan[]>('/meal-plans/').then((r) => r.data),
  get: (id: number) => apiClient.get<MealPlan>(`/meal-plans/${id}`).then((r) => r.data),
  generate: (data: MealPlanGenerateRequest) =>
    apiClient.post<MealPlan>('/meal-plans/generate', data).then((r) => r.data),
  feedback: (planId: number, data: { feedback_type: string; rating?: number; comment?: string }) =>
    apiClient.post(`/meal-plans/${planId}/feedback`, data).then((r) => r.data),
  swapItem: (planId: number, itemId: number, data: MealPlanItemSwapRequest) =>
    apiClient.post<MealPlan>(`/meal-plans/${planId}/items/${itemId}/swap`, data).then((r) => r.data),
  whatIf: (data: WhatIfRequest) =>
    apiClient.post<WhatIfResponse>('/meal-plans/what-if', data).then((r) => r.data),
}

// ── Nutrition ─────────────────────────────────────────────────────────────────

export const nutritionApi = {
  daily: (date: string) =>
    apiClient
      .get<NutritionSummary>('/nutrition/daily', { params: { log_date: date } })
      .then((r) => r.data),
  range: (startDate: string, endDate: string) =>
    apiClient
      .get<NutritionSummary[]>('/nutrition/range', {
        params: { start_date: startDate, end_date: endDate },
      })
      .then((r) => r.data),
  insights: (days: number) =>
    apiClient
      .get<NutritionInsights>('/nutrition/insights', { params: { days } })
      .then((r) => r.data),
  seedSample: (days: number = 7) =>
    apiClient.post<{ message: string; created_entries: number }>('/nutrition/seed-sample', null, { params: { days } }).then((r) => r.data),
  clearAll: () =>
    apiClient.delete<{ message: string; deleted_count: number }>('/nutrition/clear-all').then((r) => r.data),
}


// ── Swiggy MCP ────────────────────────────────────────────────────────────────

export const swiggyApi = {
  /** Check if the current user has a connected Swiggy account. */
  status: () =>
    apiClient.get<SwiggyStatus>('/swiggy/status').then((r) => r.data),

  /** Start the OAuth 2.1 + PKCE flow. Returns the Swiggy authorization URL. */
  authStart: () =>
    apiClient.get<{ authorization_url: string }>('/swiggy/auth/start').then((r) => r.data),

  /** Revoke the user's Swiggy session. */
  disconnect: () =>
    apiClient.delete('/swiggy/disconnect').then((r) => r.data),

  /** Fetch the user's saved Swiggy delivery addresses. */
  addresses: () =>
    apiClient.get<SwiggyAddressesResponse>('/swiggy/addresses').then((r) => r.data),

  /** Search restaurants matching the selected meal. */
  searchRestaurants: (data: SwiggyRestaurantSearchRequest) =>
    apiClient.post<SwiggyRestaurantSearchResponse>('/swiggy/search-restaurants', data).then((r) => r.data),

  /** Search a specific restaurant's menu. */
  searchMenu: (data: SwiggyMenuSearchRequest) =>
    apiClient.post<SwiggyMenuSearchResponse>('/swiggy/search-menu', data).then((r) => r.data),

  /** Smart Nutrition Search Agent – find ranked Swiggy dishes matching nutrition targets. */
  recommend: (data: NutritionSearchRequest) =>
    apiClient.post<NutritionSearchResponse>('/swiggy/recommend', data).then((r) => r.data),
}
