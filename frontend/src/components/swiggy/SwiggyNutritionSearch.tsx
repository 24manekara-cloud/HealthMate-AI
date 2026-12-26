/**
 * SwiggyNutritionSearch – Smart Nutrition Search Agent UI.
 *
 * Allows users to enter specific nutritional targets and find real Swiggy
 * restaurant dishes that match those requirements. Supports:
 * - All macro targets (calories, protein, carbs, fat, fiber)
 * - Dietary preference (vegetarian, vegan, eggetarian, non-vegetarian)
 * - Allergies (hard exclusion – never negotiable)
 * - Budget constraint
 * - Meal type
 * - Delivery location (via saved Swiggy addresses)
 * - "Use remaining nutrition from today's food log" toggle
 *
 * All results come from the live Swiggy Food MCP server via the backend.
 * Nutritional scores are flagged as provisional when the restaurant has
 * not published verified lab nutrition on Swiggy.
 */
import { useState, useEffect } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  Search,
  ShoppingBag,
  MapPin,
  Star,
  Clock,
  ExternalLink,
  AlertCircle,
  RefreshCw,
  ChevronDown,
  Leaf,
  Info,
  CheckCircle2,
  AlertTriangle,
  Flame,
  Dumbbell,
  BarChart3,
  TrendingUp,
  BadgeCheck,
  BadgeAlert,
  Filter,
} from 'lucide-react'
import { swiggyApi } from '@/api/services'
import type {
  SwiggyAddress,
  ScoredDishRecommendation,
  NutritionGap,
} from '@/types'

// ── Helpers ───────────────────────────────────────────────────────────────────

function extractAddressId(addr: SwiggyAddress): string {
  return String(addr.id || addr.addressId || '')
}

function extractAddressLabel(addr: SwiggyAddress): string {
  const tag = (addr.addressTag || addr.addressCategory || addr.label || addr.type || '') as string
  const line = (addr.addressLine || addr.address || addr.line1 || '') as string
  if (tag && line) return `[${tag}] ${line}`
  return line || tag || 'Saved Address'
}

function formatScore(score: number): string {
  return score.toFixed(0)
}

function scoreColor(score: number): string {
  if (score >= 80) return 'text-emerald-700 bg-emerald-50 border-emerald-200'
  if (score >= 65) return 'text-amber-700 bg-amber-50 border-amber-200'
  return 'text-rose-700 bg-rose-50 border-rose-200'
}

function scoreBarColor(score: number): string {
  if (score >= 80) return 'bg-emerald-500'
  if (score >= 65) return 'bg-amber-500'
  return 'bg-rose-500'
}

// ── Score Bar Component ───────────────────────────────────────────────────────
function ScoreBar({ label, score }: { label: string; score: number }) {
  return (
    <div className="space-y-0.5">
      <div className="flex items-center justify-between text-[10px]">
        <span className="text-gray-500 font-medium">{label}</span>
        <span className="font-bold text-gray-700">{formatScore(score)}</span>
      </div>
      <div className="w-full h-1.5 bg-gray-100 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${scoreBarColor(score)}`}
          style={{ width: `${Math.min(100, score)}%` }}
        />
      </div>
    </div>
  )
}

// ── Dish Card Component ───────────────────────────────────────────────────────
function DishCard({
  recommendation,
  showGapContext,
}: {
  recommendation: ScoredDishRecommendation
  showGapContext: boolean
}) {
  const [expanded, setExpanded] = useState(false)
  const {
    dish_name,
    restaurant_name,
    price,
    is_veg,
    description,
    rating,
    delivery_time,
    image_url,
    calories,
    protein_g,
    carbs_g,
    fat_g,
    fiber_g,
    total_score,
    score_breakdown,
    rank,
    recommendation_badge,
    explanation,
    warnings,
    swiggy_url,
    provisional,
    nutrition_data_available,
    data_completeness,
    nutrition_gap_context,
  } = recommendation

  const badgeColors: Record<string, string> = {
    'Top Goal Match': 'bg-emerald-600 text-white',
    'Excellent Alternative': 'bg-blue-600 text-white',
    'Value Pick': 'bg-purple-600 text-white',
    'Budget Option': 'bg-amber-600 text-white',
    'Variety Pick': 'bg-indigo-600 text-white',
  }

  return (
    <div className={`bg-white rounded-2xl border overflow-hidden transition-all duration-200 hover:shadow-md ${
      rank === 1 ? 'border-emerald-200 shadow-sm shadow-emerald-100' : 'border-gray-100 shadow-xs'
    }`}>
      {/* Rank ribbon */}
      {rank <= 3 && (
        <div className={`px-4 py-1.5 flex items-center justify-between text-xs font-bold ${
          rank === 1 ? 'bg-emerald-600 text-white' :
          rank === 2 ? 'bg-blue-600 text-white' : 'bg-purple-600 text-white'
        }`}>
          <span>#{rank} {recommendation_badge}</span>
          <span className="font-black text-sm">{formatScore(total_score)}/100</span>
        </div>
      )}

      {image_url && (
        <div className="h-28 overflow-hidden bg-gray-100">
          <img
            src={image_url}
            alt={dish_name}
            className="w-full h-full object-cover"
            onError={(e) => {
              ;(e.target as HTMLImageElement).style.display = 'none'
            }}
          />
        </div>
      )}

      <div className="p-4 space-y-3">
        {/* Header */}
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-1.5 flex-wrap">
              {is_veg !== null && (
                <span className={`w-3 h-3 rounded-sm border-2 flex items-center justify-center shrink-0 ${
                  is_veg ? 'border-green-600' : 'border-red-500'
                }`}>
                  <span className={`w-1.5 h-1.5 rounded-full ${is_veg ? 'bg-green-600' : 'bg-red-500'}`} />
                </span>
              )}
              <h3 className="font-bold text-gray-900 text-sm leading-tight">{dish_name}</h3>
              {rank > 3 && (
                <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full ${badgeColors[recommendation_badge] || 'bg-gray-100 text-gray-700'}`}>
                  #{rank} {recommendation_badge}
                </span>
              )}
            </div>
            <p className="text-xs text-gray-500 mt-0.5">{restaurant_name}</p>
            {description && (
              <p className="text-[11px] text-gray-400 mt-1 line-clamp-2">{description}</p>
            )}
          </div>

          <div className="shrink-0 text-right">
            <div className={`text-sm font-black px-2 py-1 rounded-xl border ${scoreColor(total_score)}`}>
              {formatScore(total_score)}
            </div>
            {price && <p className="text-sm font-bold text-gray-800 mt-1">₹{price.toFixed(0)}</p>}
          </div>
        </div>

        {/* Quick meta */}
        <div className="flex items-center gap-3 text-xs text-gray-500">
          {rating && (
            <span className="flex items-center gap-1 text-amber-600 font-semibold">
              <Star size={11} fill="currentColor" /> {rating}
            </span>
          )}
          {delivery_time && (
            <span className="flex items-center gap-1">
              <Clock size={11} /> {delivery_time}
            </span>
          )}
          {is_veg && (
            <span className="flex items-center gap-1 text-green-700 font-semibold">
              <Leaf size={11} /> Veg
            </span>
          )}
        </div>

        {/* Nutrition strip */}
        <div className="grid grid-cols-4 gap-1.5">
          {[
            { label: 'Kcal', value: calories, icon: <Flame size={10} className="text-orange-500" />, color: 'text-orange-600' },
            { label: 'Protein', value: protein_g, suffix: 'g', icon: <Dumbbell size={10} className="text-blue-500" />, color: 'text-blue-600' },
            { label: 'Carbs', value: carbs_g, suffix: 'g', icon: null, color: 'text-amber-600' },
            { label: 'Fat', value: fat_g, suffix: 'g', icon: null, color: 'text-rose-500' },
          ].map(({ label, value, suffix = '', icon, color }) => (
            <div key={label} className="bg-gray-50 rounded-xl p-2 text-center border border-gray-100">
              <div className="flex items-center justify-center gap-0.5 mb-0.5">
                {icon}
                <span className="text-[9px] text-gray-400 font-medium">{label}</span>
              </div>
              {value != null ? (
                <span className={`text-xs font-bold ${color}`}>{value.toFixed(0)}{suffix}</span>
              ) : (
                <span className="text-[10px] text-gray-300 font-medium">–</span>
              )}
            </div>
          ))}
        </div>

        {fiber_g != null && (
          <p className="text-[10px] text-gray-500">Fiber: <span className="font-semibold text-gray-700">{fiber_g.toFixed(1)}g</span></p>
        )}

        {/* Nutrition status badge */}
        <div className="flex items-center gap-2">
          {nutrition_data_available && !provisional ? (
            <span className="flex items-center gap-1 text-[10px] text-emerald-700 font-semibold">
              <BadgeCheck size={12} /> Verified Nutrition
            </span>
          ) : (
            <span className="flex items-center gap-1 text-[10px] text-amber-700 font-semibold">
              <BadgeAlert size={12} /> Estimated Nutrition
            </span>
          )}
          <span className="text-[9px] text-gray-400">
            Data: {data_completeness}
          </span>
        </div>

        {/* Gap context */}
        {showGapContext && nutrition_gap_context && (
          <div className="bg-blue-50 border border-blue-100 rounded-xl p-2 text-[10px] text-blue-800">
            <span className="font-bold">Daily Gap: </span>{nutrition_gap_context}
          </div>
        )}

        {/* Warnings */}
        {warnings.length > 0 && (
          <div className="space-y-1">
            {warnings.map((w, i) => (
              <div key={i} className="flex items-start gap-1.5 text-[10px] text-amber-700 bg-amber-50 border border-amber-100 rounded-lg p-1.5">
                <AlertTriangle size={11} className="shrink-0 mt-0.5" />
                {w}
              </div>
            ))}
          </div>
        )}

        {/* Expandable details */}
        <button
          onClick={() => setExpanded((v) => !v)}
          className="w-full text-left text-[10px] text-gray-400 hover:text-gray-600 flex items-center gap-1 transition-colors"
        >
          <BarChart3 size={11} />
          {expanded ? 'Hide' : 'Show'} score breakdown & explanation
          <ChevronDown size={10} className={`transition-transform ${expanded ? 'rotate-180' : ''}`} />
        </button>

        {expanded && (
          <div className="space-y-2 border-t border-gray-100 pt-2">
            {/* Score breakdown bars */}
            <div className="grid grid-cols-1 gap-1.5">
              <ScoreBar label="Nutrition Suitability (35%)" score={score_breakdown.nutrition_suitability} />
              <ScoreBar label="Meal Match (25%)" score={score_breakdown.meal_match} />
              <ScoreBar label="Dietary Compatibility (20%)" score={score_breakdown.dietary_compatibility} />
              <ScoreBar label="Budget Fit (10%)" score={score_breakdown.budget_fit} />
              <ScoreBar label="Portion Suitability (10%)" score={score_breakdown.portion_suitability} />
            </div>
            {/* Explanation */}
            <p className="text-[10px] text-gray-500 leading-relaxed">{explanation}</p>
          </div>
        )}

        {/* Action */}
        <a
          href={swiggy_url}
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center justify-center gap-2 w-full py-2 px-3 bg-orange-500 hover:bg-orange-600 text-white text-xs font-bold rounded-xl transition-colors"
        >
          <ExternalLink size={12} />
          View on Swiggy
        </a>
      </div>
    </div>
  )
}

// ── Nutrition Gap Summary ─────────────────────────────────────────────────────
function NutritionGapSummary({ gap }: { gap: NutritionGap }) {
  return (
    <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 space-y-3">
      <div className="flex items-center gap-2">
        <TrendingUp size={15} className="text-blue-600" />
        <h3 className="text-sm font-bold text-blue-900">Remaining Daily Nutrition Gap</h3>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {[
          { label: 'Calories', consumed: gap.consumed_calories, remaining: gap.calories, unit: 'kcal', color: 'orange' },
          { label: 'Protein', consumed: gap.consumed_protein_g, remaining: gap.protein_g, unit: 'g', color: 'blue' },
          { label: 'Carbs', consumed: gap.consumed_carbs_g, remaining: gap.carbs_g, unit: 'g', color: 'amber' },
          { label: 'Fat', consumed: gap.consumed_fat_g, remaining: gap.fat_g, unit: 'g', color: 'rose' },
        ].map(({ label, consumed, remaining, unit }) => (
          <div key={label} className="bg-white rounded-xl p-2.5 text-center border border-blue-100">
            <p className="text-[9px] text-gray-400 font-bold uppercase">{label}</p>
            <p className="text-sm font-black text-blue-800 mt-0.5">
              {remaining != null ? `${remaining.toFixed(0)}${unit}` : '–'}
            </p>
            <p className="text-[9px] text-gray-400">{consumed.toFixed(0)}{unit} eaten</p>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Main Component ────────────────────────────────────────────────────────────
export default function SwiggyNutritionSearch() {
  const [selectedAddressId, setSelectedAddressId] = useState('')
  const [mealName, setMealName] = useState('')
  const [mealType, setMealType] = useState('lunch')
  const [diet, setDiet] = useState('vegetarian')
  const [budget, setBudget] = useState('')
  const [targetCalories, setTargetCalories] = useState('')
  const [targetProtein, setTargetProtein] = useState('')
  const [targetCarbs, setTargetCarbs] = useState('')
  const [targetFat, setTargetFat] = useState('')
  const [targetFiber, setTargetFiber] = useState('')
  const [allergies, setAllergies] = useState('')
  const [dislikedFoods, setDislikedFoods] = useState('')
  const [useFoodLogGap, setUseFoodLogGap] = useState(false)
  const [oauthPolling, setOauthPolling] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [showAlternatives, setShowAlternatives] = useState(false)

  // ── Status & Addresses ───────────────────────────────────────────────────
  const {
    data: status,
    isLoading: statusLoading,
    refetch: refetchStatus,
  } = useQuery({
    queryKey: ['swiggy-status'],
    queryFn: swiggyApi.status,
    retry: false,
  })

  const {
    data: addressData,
    isLoading: addressesLoading,
    isFetching: addressesFetching,
    isError: addressesError,
    refetch: refetchAddresses,
  } = useQuery({
    queryKey: ['swiggy-addresses'],
    queryFn: swiggyApi.addresses,
    enabled: status?.connected === true,
    retry: false,
  })

  useEffect(() => {
    if (addressData?.addresses?.length) {
      const exists = addressData.addresses.some((a) => extractAddressId(a) === selectedAddressId)
      if (!exists || !selectedAddressId) {
        setSelectedAddressId(extractAddressId(addressData.addresses[0]))
      }
    }
  }, [addressData])

  // Poll for OAuth completion
  useEffect(() => {
    if (!oauthPolling) return
    const interval = setInterval(async () => {
      const result = await swiggyApi.status()
      if (result.connected) {
        setOauthPolling(false)
        refetchStatus()
        refetchAddresses()
      }
    }, 3000)
    return () => clearInterval(interval)
  }, [oauthPolling])

  const handleConnect = async () => {
    try {
      const { authorization_url } = await swiggyApi.authStart()
      window.open(authorization_url, '_blank', 'width=600,height=700')
      setOauthPolling(true)
    } catch {
      setSearchError('Failed to start Swiggy authentication. Ensure the backend is running.')
    }
  }

  // ── Recommendation Mutation ──────────────────────────────────────────────
  const recommendMutation = useMutation({
    mutationFn: swiggyApi.recommend,
    onError: (err: any) => {
      const detail = err?.response?.data?.detail
      const code = detail?.error
      if (code === 'NOT_CONNECTED') refetchStatus()
      setSearchError(detail?.message || String(err?.message || 'Search failed. Please try again.'))
    },
  })

  const handleSearch = () => {
    if (!selectedAddressId) {
      setSearchError('Please select a delivery address first.')
      return
    }
    setSearchError('')
    setShowAlternatives(false)

    const allergyList = allergies
      .split(',')
      .map((a) => a.trim())
      .filter(Boolean)

    const dislikedList = dislikedFoods
      .split(',')
      .map((d) => d.trim())
      .filter(Boolean)

    recommendMutation.mutate({
      address_id: selectedAddressId,
      meal_name: mealName || undefined,
      meal_type: mealType,
      diet,
      budget: budget ? parseFloat(budget) : undefined,
      target_calories: targetCalories ? parseFloat(targetCalories) : undefined,
      target_protein_g: targetProtein ? parseFloat(targetProtein) : undefined,
      target_carbs_g: targetCarbs ? parseFloat(targetCarbs) : undefined,
      target_fat_g: targetFat ? parseFloat(targetFat) : undefined,
      target_fiber_g: targetFiber ? parseFloat(targetFiber) : undefined,
      allergies: allergyList,
      disliked_foods: dislikedList,
      use_food_log_gap: useFoodLogGap,
      log_date: new Date().toISOString().slice(0, 10),
    })
  }

  const results = recommendMutation.data
  const hasResults = results && results.top_recommendations.length > 0
  const hasAlternatives = results && results.alternatives.length > 0

  // ── Render ───────────────────────────────────────────────────────────────

  return (
    <div className="p-4 md:p-8 max-w-5xl mx-auto space-y-6">

      {/* Header */}
      <div className="bg-white rounded-3xl p-6 border border-gray-100 shadow-xs">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-10 h-10 rounded-2xl bg-orange-500 flex items-center justify-center">
            <ShoppingBag size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-2xl font-extrabold text-gray-900 tracking-tight">
              Smart Swiggy Nutrition Search
            </h1>
            <p className="text-sm text-gray-500">
              Find real restaurant meals on Swiggy that match your exact nutritional requirements
            </p>
          </div>
        </div>
      </div>

      {/* OAuth – Not Connected */}
      {statusLoading && (
        <div className="flex items-center gap-2 text-gray-400 text-sm p-4">
          <RefreshCw size={16} className="animate-spin" /> Checking Swiggy connection…
        </div>
      )}

      {!statusLoading && !status?.connected && (
        <div className="bg-white rounded-3xl p-8 border border-dashed border-orange-200 text-center space-y-4">
          <div className="w-16 h-16 bg-orange-100 rounded-2xl flex items-center justify-center mx-auto">
            <ShoppingBag size={30} className="text-orange-500" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-gray-900">Connect Your Swiggy Account</h2>
            <p className="text-sm text-gray-500 mt-1 max-w-md mx-auto">
              HealthMate AI uses Swiggy's official OAuth 2.1 login. You'll be redirected to
              Swiggy's login page — no passwords are shared with HealthMate.
            </p>
          </div>
          <button
            onClick={handleConnect}
            className="inline-flex items-center gap-2 px-6 py-3 bg-orange-500 hover:bg-orange-600 text-white font-bold rounded-xl text-sm transition-colors shadow-xs"
          >
            <ExternalLink size={15} />
            Connect Swiggy Account
          </button>
          {oauthPolling && (
            <p className="text-xs text-gray-400 flex items-center justify-center gap-1">
              <RefreshCw size={11} className="animate-spin" />
              Waiting for login in the other tab…
            </p>
          )}
          {searchError && (
            <p className="text-xs text-red-600 bg-red-50 p-2.5 rounded-lg">{searchError}</p>
          )}
        </div>
      )}

      {/* Main Content – Connected */}
      {!statusLoading && status?.connected && (
        <>
          {/* Search Form */}
          <div className="bg-white rounded-3xl p-6 border border-gray-100 shadow-xs space-y-5">
            <div className="flex items-center gap-2 border-b border-gray-100 pb-3">
              <Filter size={15} className="text-orange-500" />
              <h2 className="text-sm font-bold text-gray-900">Nutrition Targets & Preferences</h2>
            </div>

            {/* Address selector */}
            <div className="space-y-2">
              <label className="text-xs font-bold text-gray-600 uppercase tracking-wide flex items-center gap-1.5">
                <MapPin size={12} className="text-orange-500" /> Delivery Address
                <button
                  onClick={() => refetchAddresses()}
                  disabled={addressesFetching}
                  className="ml-auto text-[11px] text-gray-400 hover:text-orange-600 flex items-center gap-0.5 font-normal transition-colors"
                >
                  <RefreshCw size={10} className={addressesFetching ? 'animate-spin' : ''} />
                  Refresh
                </button>
              </label>

              {addressesLoading ? (
                <div className="text-xs text-gray-400 flex items-center gap-1.5 p-2">
                  <RefreshCw size={12} className="animate-spin text-orange-400" />
                  Loading addresses…
                </div>
              ) : addressesError ? (
                <div className="text-xs text-red-600 bg-red-50 border border-red-200 rounded-xl p-2.5">
                  Failed to load addresses. Please try refreshing.
                </div>
              ) : addressData?.addresses.length === 0 ? (
                <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-xs text-amber-800 space-y-2">
                  <p>No saved addresses found in your Swiggy account.</p>
                  <a
                    href="https://www.swiggy.com/my-account/address"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-orange-600 font-semibold underline"
                  >
                    <ExternalLink size={11} /> Add Address on Swiggy
                  </a>
                </div>
              ) : (
                <div className="relative">
                  <select
                    value={selectedAddressId}
                    onChange={(e) => setSelectedAddressId(e.target.value)}
                    className="w-full text-xs font-medium border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:outline-none focus:border-orange-400 appearance-none pr-8 text-gray-800"
                  >
                    {addressData?.addresses.map((addr, idx) => {
                      const id = extractAddressId(addr)
                      return (
                        <option key={id || idx} value={id}>
                          {extractAddressLabel(addr)}
                        </option>
                      )
                    })}
                  </select>
                  <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none" />
                </div>
              )}
            </div>

            {/* Meal info row */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-bold text-gray-600 uppercase tracking-wide block mb-1.5">
                  Meal / Dish Name (optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. Paneer Bhurji, High Protein Bowl"
                  value={mealName}
                  onChange={(e) => setMealName(e.target.value)}
                  className="w-full text-xs border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:bg-white focus:outline-none focus:border-orange-400"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-gray-600 uppercase tracking-wide block mb-1.5">
                  Meal Type
                </label>
                <div className="relative">
                  <select
                    value={mealType}
                    onChange={(e) => setMealType(e.target.value)}
                    className="w-full text-xs font-medium border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:outline-none focus:border-orange-400 appearance-none pr-8"
                  >
                    <option value="breakfast">Breakfast</option>
                    <option value="lunch">Lunch</option>
                    <option value="dinner">Dinner</option>
                    <option value="snack">Snack</option>
                  </select>
                  <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none" />
                </div>
              </div>
            </div>

            {/* Nutrition targets */}
            <div>
              <label className="text-xs font-bold text-gray-600 uppercase tracking-wide block mb-2">
                Nutrition Targets
              </label>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
                {[
                  { label: 'Calories (kcal)', value: targetCalories, set: setTargetCalories, placeholder: 'e.g. 500' },
                  { label: 'Protein (g)', value: targetProtein, set: setTargetProtein, placeholder: 'e.g. 30' },
                  { label: 'Carbs (g)', value: targetCarbs, set: setTargetCarbs, placeholder: 'e.g. 60' },
                  { label: 'Fat (g)', value: targetFat, set: setTargetFat, placeholder: 'e.g. 15' },
                  { label: 'Fiber (g)', value: targetFiber, set: setTargetFiber, placeholder: 'e.g. 8' },
                ].map(({ label, value, set, placeholder }) => (
                  <div key={label}>
                    <label className="text-[10px] font-semibold text-gray-500 block mb-1">{label}</label>
                    <input
                      type="number"
                      min={0}
                      placeholder={placeholder}
                      value={value}
                      onChange={(e) => set(e.target.value)}
                      className="w-full text-xs border border-gray-200 rounded-xl px-2.5 py-2 bg-gray-50 focus:bg-white focus:outline-none focus:border-orange-400"
                    />
                  </div>
                ))}
              </div>
            </div>

            {/* Diet & Budget row */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-bold text-gray-600 uppercase tracking-wide block mb-1.5">
                  Dietary Preference
                </label>
                <div className="relative">
                  <select
                    value={diet}
                    onChange={(e) => setDiet(e.target.value)}
                    className="w-full text-xs font-medium border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:outline-none focus:border-orange-400 appearance-none pr-8"
                  >
                    <option value="vegetarian">Vegetarian</option>
                    <option value="vegan">Vegan</option>
                    <option value="eggetarian">Eggetarian</option>
                    <option value="non-vegetarian">Non-Vegetarian</option>
                  </select>
                  <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none" />
                </div>
              </div>
              <div>
                <label className="text-xs font-bold text-gray-600 uppercase tracking-wide block mb-1.5">
                  Budget (₹ max per dish)
                </label>
                <input
                  type="number"
                  min={0}
                  placeholder="e.g. 300"
                  value={budget}
                  onChange={(e) => setBudget(e.target.value)}
                  className="w-full text-xs border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:bg-white focus:outline-none focus:border-orange-400"
                />
              </div>
            </div>

            {/* Allergies & disliked */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-bold text-gray-600 uppercase tracking-wide block mb-1.5">
                  Allergies (hard exclusions)
                </label>
                <input
                  type="text"
                  placeholder="peanut, dairy, gluten, egg, shellfish…"
                  value={allergies}
                  onChange={(e) => setAllergies(e.target.value)}
                  className="w-full text-xs border border-red-200 rounded-xl px-3 py-2.5 bg-red-50/30 focus:bg-white focus:outline-none focus:border-red-400 placeholder:text-red-300"
                />
                <p className="text-[10px] text-red-600 mt-1 font-medium">
                  Allergens are always excluded — never a scoring factor.
                </p>
              </div>
              <div>
                <label className="text-xs font-bold text-gray-600 uppercase tracking-wide block mb-1.5">
                  Disliked Foods (soft preference)
                </label>
                <input
                  type="text"
                  placeholder="mushrooms, capsicum, olives…"
                  value={dislikedFoods}
                  onChange={(e) => setDislikedFoods(e.target.value)}
                  className="w-full text-xs border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:bg-white focus:outline-none focus:border-orange-400"
                />
              </div>
            </div>

            {/* Food log gap toggle */}
            <div className="flex items-start gap-3 bg-blue-50 border border-blue-200 rounded-xl p-3.5">
              <div className="flex items-center h-4 mt-0.5">
                <input
                  id="use-gap"
                  type="checkbox"
                  checked={useFoodLogGap}
                  onChange={(e) => setUseFoodLogGap(e.target.checked)}
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500 cursor-pointer"
                />
              </div>
              <label htmlFor="use-gap" className="text-xs text-blue-900 cursor-pointer">
                <span className="font-bold">Use remaining nutrition from today's food log</span>
                <p className="text-blue-700 mt-0.5">
                  Automatically subtract what you've already eaten today from your targets.
                  The agent will search for dishes that fill your remaining nutritional gap.
                </p>
              </label>
            </div>

            {/* Search Button */}
            <button
              onClick={handleSearch}
              disabled={recommendMutation.isPending || !selectedAddressId}
              className="w-full py-3 bg-orange-500 hover:bg-orange-600 text-white font-bold rounded-xl text-sm transition-colors disabled:opacity-60 flex items-center justify-center gap-2 shadow-xs"
            >
              {recommendMutation.isPending ? (
                <>
                  <RefreshCw size={16} className="animate-spin" />
                  Searching Swiggy for best matches…
                </>
              ) : (
                <>
                  <Search size={16} />
                  Find Matching Meals on Swiggy
                </>
              )}
            </button>

            {/* Error */}
            {searchError && (
              <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-xl p-3 text-xs text-red-700">
                <AlertCircle size={14} className="shrink-0 mt-0.5" />
                <span>{searchError}</span>
              </div>
            )}
          </div>

          {/* Results */}
          {results && (
            <div className="space-y-5">
              {/* Summary bar */}
              <div className="bg-white rounded-2xl border border-gray-100 shadow-xs p-4 flex flex-wrap gap-3 items-center justify-between">
                <div>
                  <h2 className="text-sm font-bold text-gray-900">{results.general_summary}</h2>
                  {results.diet && (
                    <p className="text-xs text-gray-500 mt-0.5 capitalize">
                      Diet: {results.diet} {results.budget ? `· Budget: ₹${results.budget}` : ''}
                    </p>
                  )}
                </div>
                {results.excluded_count > 0 && (
                  <span className="text-xs font-semibold text-amber-700 bg-amber-50 border border-amber-200 px-2.5 py-1 rounded-full">
                    {results.excluded_count} items filtered (diet/allergy)
                  </span>
                )}
              </div>

              {/* Nutrition Gap Summary */}
              {results.nutrition_gap && useFoodLogGap && (
                <NutritionGapSummary gap={results.nutrition_gap} />
              )}

              {/* No results state */}
              {!hasResults && (
                <div className="bg-gray-50 rounded-2xl p-8 text-center border border-dashed border-gray-200 space-y-3">
                  <ShoppingBag size={32} className="text-gray-300 mx-auto" />
                  <div>
                    <h3 className="font-bold text-gray-700">No matching restaurants found</h3>
                    <p className="text-xs text-gray-400 mt-1">
                      Try adjusting your nutrition targets, delivery address, or dietary preferences.
                    </p>
                  </div>
                </div>
              )}

              {/* Top Recommendations */}
              {hasResults && (
                <div>
                  <h2 className="text-sm font-bold text-gray-800 mb-3 flex items-center gap-2">
                    <CheckCircle2 size={16} className="text-emerald-600" />
                    Top {results.top_recommendations.length} Matches
                  </h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                    {results.top_recommendations.map((rec) => (
                      <DishCard
                        key={rec.dish_id}
                        recommendation={rec}
                        showGapContext={useFoodLogGap && !!results.nutrition_gap}
                      />
                    ))}
                  </div>
                </div>
              )}

              {/* Alternatives */}
              {hasAlternatives && (
                <div>
                  <button
                    onClick={() => setShowAlternatives((v) => !v)}
                    className="flex items-center gap-2 text-sm font-semibold text-gray-600 hover:text-orange-600 transition-colors mb-3"
                  >
                    <ChevronDown size={15} className={`transition-transform ${showAlternatives ? 'rotate-180' : ''}`} />
                    {showAlternatives ? 'Hide' : 'Show'} {results.alternatives.length} Additional Options
                  </button>
                  {showAlternatives && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                      {results.alternatives.map((rec) => (
                        <DishCard
                          key={rec.dish_id}
                          recommendation={rec}
                          showGapContext={useFoodLogGap && !!results.nutrition_gap}
                        />
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Disclaimer */}
              <div className="flex items-start gap-2 bg-gray-50 border border-gray-100 rounded-xl p-3 text-[10px] text-gray-500">
                <Info size={12} className="shrink-0 mt-0.5" />
                <span>{results.disclaimer}</span>
              </div>

              {/* Disconnect */}
              <div className="flex justify-end">
                <button
                  onClick={async () => {
                    await swiggyApi.disconnect()
                    refetchStatus()
                  }}
                  className="text-xs text-gray-400 hover:text-red-500 transition-colors underline"
                >
                  Disconnect Swiggy Account
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
