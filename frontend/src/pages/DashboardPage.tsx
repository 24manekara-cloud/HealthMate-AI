/**
 * DashboardPage – Modern, attractive, and highly interactive nutrition dashboard.
 * Features:
 * - Dynamic greeting, health streak, and goal badges
 * - Calorie & macro progress cards with remaining budget calculations
 * - Interactive 1-click hydration tracker
 * - 7-day adherence AreaChart with target reference line (Recharts)
 * - Today's 4-slot meal planner & logged meal checklist with 1-click "Log as Eaten"
 * - AI Nutritionist smart insights & daily Indian nutrition coach tip
 * - Quick action shortcuts to Food Log, Meal Plan, What-If, and Progress
 */
import { useState, useMemo, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { format, subDays } from 'date-fns'
import {
  Flame,
  Dumbbell,
  UtensilsCrossed,
  Droplets,
  Sparkles,
  Plus,
  Minus,
  CheckCircle2,
  ArrowRight,
  Lightbulb,
  Apple,
} from 'lucide-react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ReferenceLine,
} from 'recharts'
import { nutritionApi, mealPlanApi, foodLogApi, profileApi } from '@/api/services'
import { useAuthStore } from '@/store/authStore'
import type { MealPlanItem, MealType } from '@/types'

// ── Indian Dish Imagery ───────────────────────────────────────────────────────
const DISH_IMAGES: Record<string, string> = {
  poha: 'https://images.unsplash.com/photo-1630409346824-4f8da24a7c53?w=400&q=80',
  upma: 'https://images.unsplash.com/photo-1574894709920-11b28be1f8b4?w=400&q=80',
  idli: 'https://images.unsplash.com/photo-1630383249896-424e482df921?w=400&q=80',
  'besan chilla': 'https://images.unsplash.com/photo-1627662168802-c4e2f9f8bba0?w=400&q=80',
  'roti-dal': 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=400&q=80',
  'rajma-chawal': 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=400&q=80',
  khichdi: 'https://images.unsplash.com/photo-1596797038530-2c107229654b?w=400&q=80',
  paneer: 'https://images.unsplash.com/photo-1631452180539-96aca7d48617?w=400&q=80',
  dal: 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=400&q=80',
  sprouts: 'https://images.unsplash.com/photo-1606491048802-8342506d6471?w=400&q=80',
  fruit: 'https://images.unsplash.com/photo-1610832958506-aa56368176cf?w=400&q=80',
  breakfast: 'https://images.unsplash.com/photo-1533089860892-a7c6f0a88666?w=400&q=80',
  lunch: 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=400&q=80',
  dinner: 'https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=400&q=80',
  snack: 'https://images.unsplash.com/photo-1606491048802-8342506d6471?w=400&q=80',
}

function getDishImage(foodName: string, mealType: string): string {
  const lower = foodName.toLowerCase()
  for (const [key, url] of Object.entries(DISH_IMAGES)) {
    if (lower.includes(key)) return url
  }
  return DISH_IMAGES[mealType] ?? DISH_IMAGES['lunch']
}

// ── Chart Custom Tooltip ──────────────────────────────────────────────────────
function CustomChartTooltip({ active, payload, targetCalories }: any) {
  if (!active || !payload || !payload.length) return null
  const d = payload[0].payload
  return (
    <div className="bg-white/95 backdrop-blur-xs border border-gray-100 rounded-xl shadow-lg p-3 text-xs min-w-[160px]">
      <p className="font-bold text-gray-800 border-b border-gray-100 pb-1 mb-1.5">{d.displayDate}</p>
      <div className="space-y-1">
        <div className="flex justify-between items-center">
          <span className="text-gray-500 flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-emerald-500 inline-block" />
            Calories:
          </span>
          <span className="font-bold text-gray-900">{d.calories} kcal</span>
        </div>
        {targetCalories && (
          <div className="flex justify-between items-center text-gray-400">
            <span>Target:</span>
            <span>{targetCalories} kcal</span>
          </div>
        )}
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const queryClient = useQueryClient()
  const user = useAuthStore((s) => s.user)
  const today = format(new Date(), 'yyyy-MM-dd')
  const sevenDaysAgo = format(subDays(new Date(), 6), 'yyyy-MM-dd')

  // Toast feedback
  const [toastMessage, setToastMessage] = useState('')

  // Hydration state
  const [waterGlasses, setWaterGlasses] = useState<number>(() => {
    const saved = localStorage.getItem(`healthmate_water_${today}`)
    return saved ? parseInt(saved, 10) : 0
  })

  useEffect(() => {
    const saved = localStorage.getItem(`healthmate_water_${today}`)
    setWaterGlasses(saved ? parseInt(saved, 10) : 0)
  }, [today])

  const handleWaterDelta = (delta: number) => {
    const newVal = Math.max(0, Math.min(16, waterGlasses + delta))
    setWaterGlasses(newVal)
    localStorage.setItem(`healthmate_water_${today}`, newVal.toString())
  }

  // ── Queries ──
  const { data: profile } = useQuery({
    queryKey: ['profile'],
    queryFn: profileApi.get,
  })

  const { data: summary } = useQuery({
    queryKey: ['nutrition-daily', today],
    queryFn: () => nutritionApi.daily(today),
  })

  const { data: weeklyRange = [] } = useQuery({
    queryKey: ['nutrition-range', sevenDaysAgo, today],
    queryFn: () => nutritionApi.range(sevenDaysAgo, today),
  })

  const { data: todayLogs = [] } = useQuery({
    queryKey: ['food-logs', today],
    queryFn: () => foodLogApi.list(today),
  })

  const { data: plans = [] } = useQuery({
    queryKey: ['meal-plans'],
    queryFn: mealPlanApi.list,
  })

  const { data: insights } = useQuery({
    queryKey: ['nutrition-insights', 7],
    queryFn: () => nutritionApi.insights(7),
  })

  // ── Derived Data ──
  const targetCalories = profile?.target_calories || 2000
  const targetProtein = profile?.target_protein_g || 75
  const targetCarbs = profile?.target_carbs_g || 225
  const targetFat = profile?.target_fat_g || 55

  const consumedCalories = Math.round(summary?.total_calories ?? 0)
  const consumedProtein = Math.round(summary?.total_protein_g ?? 0)
  const consumedCarbs = Math.round(summary?.total_carbs_g ?? 0)
  const consumedFat = Math.round(summary?.total_fat_g ?? 0)

  const remainingCalories = Math.max(0, targetCalories - consumedCalories)
  const remainingProtein = Math.max(0, targetProtein - consumedProtein)

  // Calorie %
  const caloriePercent = Math.min(100, Math.round((consumedCalories / targetCalories) * 100))
  const proteinPercent = Math.min(100, Math.round((consumedProtein / targetProtein) * 100))

  // Find plan for today or latest
  const todayPlan = useMemo(() => {
    return plans.find((p) => p.plan_date === today) || plans[0] || null
  }, [plans, today])

  // Continuous 7-day timeline for chart
  const chartData = useMemo(() => {
    const logMap = new Map<string, number>()
    weeklyRange.forEach((r) => {
      logMap.set(String(r.log_date), r.total_calories)
    })

    const days = []
    for (let i = 6; i >= 0; i--) {
      const d = subDays(new Date(), i)
      const key = format(d, 'yyyy-MM-dd')
      const val = logMap.get(key) || 0
      days.push({
        dateKey: key,
        displayDate: format(d, 'EEE, MMM d'),
        shortDay: format(d, 'EEE'),
        calories: Math.round(val),
      })
    }
    return days
  }, [weeklyRange])

  // Log planned meal as eaten mutation
  const logMealMutation = useMutation({
    mutationFn: (item: MealPlanItem) =>
      foodLogApi.create({
        food_name: item.food_name,
        meal_type: item.meal_type as MealType,
        quantity: item.quantity,
        unit: item.unit,
        calories: item.calories,
        protein_g: item.protein_g,
        carbs_g: item.carbs_g,
        fat_g: item.fat_g,
        logged_date: today,
      }),
    onSuccess: (_, item) => {
      queryClient.invalidateQueries({ queryKey: ['food-logs', today] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-daily', today] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-range'] })
      setToastMessage(`Logged "${item.food_name}" to your Food Log!`)
      setTimeout(() => setToastMessage(''), 3000)
    },
  })

  // Greeting based on time
  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
  const userName = profile?.full_name || user?.email?.split('@')[0] || 'Health Enthusiast'

  return (
    <div className="p-4 md:p-8 max-w-7xl mx-auto space-y-6">
      {/* ── Toast Feedback ─────────────────────────────────────────────── */}
      {toastMessage && (
        <div className="bg-emerald-600 text-white px-4 py-3 rounded-2xl shadow-lg flex items-center justify-between animate-fade-in">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <CheckCircle2 size={18} />
            {toastMessage}
          </div>
          <button onClick={() => setToastMessage('')} className="text-white/80 hover:text-white">
            ✕
          </button>
        </div>
      )}

      {/* ── Hero Welcome Banner ────────────────────────────────────────── */}
      <div className="relative overflow-hidden bg-gradient-to-r from-emerald-700 via-emerald-600 to-green-600 rounded-3xl p-6 md:p-8 text-white shadow-md">
        <div className="relative z-10 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-3 py-1 rounded-full text-xs font-bold bg-white/20 backdrop-blur-xs flex items-center gap-1.5">
                <Sparkles size={12} className="text-yellow-300" />
                AI Health Intelligence
              </span>
              <span className="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-800/50">
                {format(new Date(), 'EEEE, MMMM d')}
              </span>
            </div>
            <h1 className="text-2xl md:text-4xl font-black tracking-tight">
              {greeting}, {userName}! 👋
            </h1>
            <p className="text-xs md:text-sm text-emerald-100 max-w-xl">
              {profile?.goal
                ? `Active Goal: ${profile.goal.replace('_', ' ').toUpperCase()} · Aiming for ${targetCalories} kcal with balanced Indian nutrition.`
                : 'Welcome to your daily health dashboard. Track your nutrition and let AI optimize your meals.'}
            </p>
          </div>

          {/* Quick Action Shortcuts */}
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              to="/food-log"
              className="flex items-center gap-1.5 px-4 py-2.5 bg-white text-emerald-800 hover:bg-emerald-50 rounded-xl text-xs font-bold transition-all shadow-xs"
            >
              <Plus size={14} /> Log Meal
            </Link>
            <Link
              to="/meal-plan"
              className="flex items-center gap-1.5 px-4 py-2.5 bg-emerald-800/70 hover:bg-emerald-800 text-white rounded-xl text-xs font-bold transition-all border border-white/20"
            >
              <Sparkles size={14} /> AI Meal Plan
            </Link>
            <Link
              to="/what-if"
              className="flex items-center gap-1.5 px-4 py-2.5 bg-emerald-800/70 hover:bg-emerald-800 text-white rounded-xl text-xs font-bold transition-all border border-white/20"
            >
              <UtensilsCrossed size={14} /> What-If Swap
            </Link>
          </div>
        </div>

        {/* Decorative background circle */}
        <div className="absolute -right-10 -bottom-10 w-64 h-64 bg-white/10 rounded-full blur-2xl pointer-events-none" />
      </div>

      {/* ── Key Metrics & Consumed vs Target Cards ──────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Calories Card */}
        <div className="bg-white rounded-3xl p-5 border border-gray-100 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-gray-500 uppercase tracking-wide">Calories</span>
            <div className="w-9 h-9 rounded-xl bg-orange-50 text-orange-600 flex items-center justify-center">
              <Flame size={18} />
            </div>
          </div>
          <div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-2xl font-black text-gray-900">{consumedCalories}</span>
              <span className="text-xs text-gray-400 font-semibold">/ {targetCalories} kcal</span>
            </div>
            <p className="text-[11px] text-gray-400 mt-0.5">
              {remainingCalories} kcal remaining today
            </p>
          </div>
          <div className="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-orange-500 rounded-full transition-all duration-500"
              style={{ width: `${caloriePercent}%` }}
            />
          </div>
          <span className="text-[10px] font-bold text-orange-600 bg-orange-50 px-2 py-0.5 rounded-md inline-block">
            {caloriePercent}% of daily budget
          </span>
        </div>

        {/* Protein Card */}
        <div className="bg-white rounded-3xl p-5 border border-gray-100 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-gray-500 uppercase tracking-wide">Protein Target</span>
            <div className="w-9 h-9 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
              <Dumbbell size={18} />
            </div>
          </div>
          <div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-2xl font-black text-gray-900">{consumedProtein}</span>
              <span className="text-xs text-gray-400 font-semibold">/ {targetProtein}g</span>
            </div>
            <p className="text-[11px] text-gray-400 mt-0.5">
              {remainingProtein}g needed for muscle repair
            </p>
          </div>
          <div className="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-blue-500 rounded-full transition-all duration-500"
              style={{ width: `${proteinPercent}%` }}
            />
          </div>
          <span className="text-[10px] font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded-md inline-block">
            {proteinPercent}% achieved
          </span>
        </div>

        {/* Carbs & Fat Card */}
        <div className="bg-white rounded-3xl p-5 border border-gray-100 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-gray-500 uppercase tracking-wide">Carbs & Fat</span>
            <div className="w-9 h-9 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <UtensilsCrossed size={18} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <span className="text-[10px] text-gray-400 font-semibold block">Carbs</span>
              <span className="text-lg font-black text-amber-600">{consumedCarbs}g</span>
              <span className="text-[10px] text-gray-400 block">/ {targetCarbs}g</span>
            </div>
            <div>
              <span className="text-[10px] text-gray-400 font-semibold block">Fat</span>
              <span className="text-lg font-black text-rose-500">{consumedFat}g</span>
              <span className="text-[10px] text-gray-400 block">/ {targetFat}g</span>
            </div>
          </div>
          <div className="flex gap-1.5 h-2 w-full">
            <div
              className="h-full bg-amber-400 rounded-full"
              style={{ width: `${Math.min(50, (consumedCarbs / targetCarbs) * 50)}%` }}
            />
            <div
              className="h-full bg-rose-400 rounded-full"
              style={{ width: `${Math.min(50, (consumedFat / targetFat) * 50)}%` }}
            />
          </div>
          <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md inline-block">
            Balanced Indian ratio
          </span>
        </div>

        {/* Interactive Hydration Tracker */}
        <div className="bg-gradient-to-br from-sky-50 to-blue-50 rounded-3xl p-5 border border-sky-100 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-sky-800 uppercase tracking-wide flex items-center gap-1">
              <Droplets size={14} className="text-sky-600" /> Hydration
            </span>
            <span className="text-[11px] font-bold text-sky-700 bg-white/80 px-2 py-0.5 rounded-full">
              {waterGlasses * 250} / 2500 ml
            </span>
          </div>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-2xl font-black text-sky-950">
                {waterGlasses} <span className="text-xs font-bold text-sky-600">cups</span>
              </p>
              <p className="text-[11px] text-sky-700 mt-0.5">Target: 10 cups/day</p>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => handleWaterDelta(-1)}
                className="w-8 h-8 rounded-xl bg-white text-sky-700 hover:bg-sky-100 flex items-center justify-center font-bold shadow-2xs transition-colors"
                title="Remove 250ml"
              >
                <Minus size={14} />
              </button>
              <button
                onClick={() => handleWaterDelta(1)}
                className="w-8 h-8 rounded-xl bg-sky-600 text-white hover:bg-sky-700 flex items-center justify-center font-bold shadow-2xs transition-colors"
                title="Add 250ml"
              >
                <Plus size={14} />
              </button>
            </div>
          </div>
          <div className="w-full h-2 bg-sky-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-sky-500 rounded-full transition-all duration-300"
              style={{ width: `${Math.min(100, (waterGlasses / 10) * 100)}%` }}
            />
          </div>
          <span className="text-[10px] font-bold text-sky-700 bg-sky-100 px-2 py-0.5 rounded-md inline-block">
            {waterGlasses >= 10 ? '🎉 Goal Completed!' : `${10 - waterGlasses} cups left`}
          </span>
        </div>
      </div>

      {/* ── Middle Row: 7-Day Trend Chart & AI Insights ─────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* 7-Day Calorie Adherence Chart */}
        <div className="lg:col-span-2 bg-white rounded-3xl p-6 border border-gray-100 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-extrabold text-gray-900 text-base">7-Day Calorie Trend</h3>
              <p className="text-xs text-gray-400 mt-0.5">Your daily calorie intake compared against your target</p>
            </div>
            <Link
              to="/progress"
              className="text-xs font-bold text-emerald-600 hover:text-emerald-700 flex items-center gap-1"
            >
              Full Analytics <ArrowRight size={13} />
            </Link>
          </div>

          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="calorieGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10b981" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <XAxis
                  dataKey="shortDay"
                  stroke="#9ca3af"
                  fontSize={11}
                  tickLine={false}
                  axisLine={{ stroke: '#f3f4f6' }}
                />
                <YAxis
                  stroke="#9ca3af"
                  fontSize={11}
                  tickLine={false}
                  axisLine={{ stroke: '#f3f4f6' }}
                  domain={[0, Math.max(targetCalories + 400, 2500)]}
                />
                <Tooltip content={<CustomChartTooltip targetCalories={targetCalories} />} />
                <ReferenceLine
                  y={targetCalories}
                  stroke="#10b981"
                  strokeDasharray="4 4"
                  label={{
                    value: `Target ${targetCalories}`,
                    fill: '#059669',
                    fontSize: 10,
                    position: 'insideTopRight',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="calories"
                  stroke="#059669"
                  strokeWidth={2.5}
                  fillOpacity={1}
                  fill="url(#calorieGradient)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* AI Nutritionist Insights Panel */}
        <div className="bg-gradient-to-br from-emerald-50/60 to-white rounded-3xl p-6 border border-emerald-100 shadow-xs flex flex-col justify-between space-y-4">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <div className="p-2 bg-emerald-100 text-emerald-700 rounded-xl">
                <Lightbulb size={18} />
              </div>
              <div>
                <h3 className="font-extrabold text-gray-900 text-sm">AI Nutritionist Insights</h3>
                <span className="text-[10px] font-bold text-emerald-700 bg-emerald-100/60 px-2 py-0.5 rounded-full">
                  {insights?.is_ai_generated ? '✨ Personalized AI' : 'Deterministic Coach'}
                </span>
              </div>
            </div>

            <p className="text-xs text-gray-600 leading-relaxed bg-white/80 p-3.5 rounded-2xl border border-gray-100 shadow-2xs">
              {insights?.summary ||
                `You are tracking nicely towards your ${profile?.goal?.replace('_', ' ') || 'healthy nutrition'} goal. Prioritize high-protein Indian options like paneer bhurji, dal tadka, or sprouted chaat.`}
            </p>

            {insights?.recommendations && insights.recommendations.length > 0 && (
              <div className="space-y-1.5">
                <span className="text-[10px] font-bold uppercase tracking-wider text-gray-400 block">
                  Actionable Tips
                </span>
                {insights.recommendations.slice(0, 2).map((rec, i) => (
                  <div key={i} className="text-xs text-emerald-900 flex items-start gap-2 bg-white/60 p-2 rounded-xl">
                    <span className="text-emerald-500 font-bold">•</span>
                    <span>{rec}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <Link
            to="/what-if"
            className="w-full py-2.5 px-4 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-xl text-xs transition-colors text-center flex items-center justify-center gap-1.5 shadow-2xs"
          >
            <Sparkles size={13} />
            Try Food Swap Simulator
          </Link>
        </div>
      </div>

      {/* ── Today's Meals: Planned vs Logged ────────────────────────────── */}
      <div className="bg-white rounded-3xl p-6 border border-gray-100 shadow-xs space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-gray-100 pb-4">
          <div>
            <h2 className="text-lg font-black text-gray-900">Today's Meal Schedule</h2>
            <p className="text-xs text-gray-400">
              {todayLogs.length} meals logged · from your AI meal plan & daily logs
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link
              to="/meal-plan"
              className="text-xs font-bold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 px-3.5 py-2 rounded-xl transition-colors flex items-center gap-1"
            >
              View Full 7-Day Plan <ArrowRight size={13} />
            </Link>
          </div>
        </div>

        {/* 4 Meal Slots: Breakfast, Lunch, Dinner, Snack */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {(['breakfast', 'lunch', 'dinner', 'snack'] as MealType[]).map((mealType) => {
            const loggedItem = todayLogs.find((l) => l.meal_type === mealType)
            const plannedItem = todayPlan?.items?.find((i) => i.meal_type === mealType)
            const displayItem = loggedItem || plannedItem
            const isLogged = !!loggedItem

            const icons: Record<string, string> = {
              breakfast: '🌅',
              lunch: '☀️',
              dinner: '🌙',
              snack: '🍎',
            }

            return (
              <div
                key={mealType}
                className="bg-gray-50/70 rounded-2xl p-4 border border-gray-100 flex flex-col justify-between space-y-3 hover:border-gray-200 transition-all"
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-bold text-gray-700 capitalize flex items-center gap-1.5">
                      <span>{icons[mealType]}</span> {mealType}
                    </span>
                    {isLogged ? (
                      <span className="text-[10px] font-bold text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded-full flex items-center gap-1">
                        <CheckCircle2 size={10} /> Logged
                      </span>
                    ) : plannedItem ? (
                      <span className="text-[10px] font-bold text-blue-700 bg-blue-100 px-2 py-0.5 rounded-full">
                        Planned
                      </span>
                    ) : (
                      <span className="text-[10px] text-gray-400">Not planned</span>
                    )}
                  </div>

                  {displayItem ? (
                    <div className="space-y-2">
                      <div className="h-28 rounded-xl overflow-hidden relative">
                        <img
                          src={getDishImage(displayItem.food_name, mealType)}
                          alt={displayItem.food_name}
                          className="w-full h-full object-cover"
                          onError={(e) => {
                            ;(e.target as HTMLImageElement).src =
                              'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=400&q=80'
                          }}
                        />
                        <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent" />
                        <span className="absolute bottom-2 left-2 text-white font-bold text-xs drop-shadow-xs truncate max-w-[90%]">
                          {displayItem.food_name}
                        </span>
                      </div>

                      <div className="flex items-center justify-between text-xs text-gray-500 pt-1">
                        <span>{displayItem.quantity} {displayItem.unit}</span>
                        <span className="font-bold text-gray-800">
                          {displayItem.calories?.toFixed(0)} kcal
                        </span>
                      </div>

                      <div className="flex gap-2 text-[11px] text-gray-400">
                        <span className="text-blue-600 font-semibold">{displayItem.protein_g?.toFixed(0)}g P</span>
                        <span className="text-amber-600">{displayItem.carbs_g?.toFixed(0)}g C</span>
                        <span className="text-rose-500">{displayItem.fat_g?.toFixed(0)}g F</span>
                      </div>
                    </div>
                  ) : (
                    <div className="h-32 flex flex-col items-center justify-center text-center text-gray-400 border border-dashed border-gray-200 rounded-xl p-2">
                      <Apple size={20} className="mb-1 opacity-40" />
                      <p className="text-xs">No food recorded</p>
                      <Link
                        to="/food-log"
                        className="text-[11px] font-bold text-emerald-600 mt-1 hover:underline"
                      >
                        + Add meal
                      </Link>
                    </div>
                  )}
                </div>

                {/* If planned but not logged yet, offer 1-click log */}
                {!isLogged && plannedItem && (
                  <button
                    onClick={() => logMealMutation.mutate(plannedItem)}
                    disabled={logMealMutation.isPending}
                    className="w-full py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl text-xs transition-colors flex items-center justify-center gap-1 shadow-2xs disabled:opacity-60"
                  >
                    <UtensilsCrossed size={12} />
                    Log as Eaten
                  </button>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
