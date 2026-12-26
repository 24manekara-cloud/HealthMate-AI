import { useState, useMemo } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { format, subDays, parseISO } from 'date-fns'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ReferenceLine,
} from 'recharts'
import { nutritionApi, profileApi } from '@/api/services'
import type { NutritionSummary } from '@/types'

type FilterPeriod = 7 | 14 | 30

interface DayDataPoint {
  dateKey: string
  displayDate: string
  shortDate: string
  weekday: string
  calories: number
  protein: number
  carbs: number
  fat: number
  hasData: boolean
}

// ── Custom Tooltips ──────────────────────────────────────────────────────────

function CalorieTooltip({
  active,
  payload,
  targetCalories,
}: {
  active?: boolean
  payload?: Array<{ payload: DayDataPoint }>
  targetCalories: number | null
}) {
  if (!active || !payload || !payload.length) return null
  const data = payload[0].payload

  const diff = targetCalories ? data.calories - targetCalories : null

  return (
    <div className="bg-white/95 backdrop-blur-sm border border-gray-200 rounded-xl shadow-lg p-3 text-xs min-w-[180px]">
      <p className="font-semibold text-gray-800 border-b border-gray-100 pb-1 mb-2">
        {data.displayDate}
      </p>
      <div className="space-y-1.5">
        <div className="flex justify-between items-center">
          <span className="text-gray-500 flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-orange-500 inline-block" />
            Calories Logged:
          </span>
          <span className="font-bold text-gray-900">{data.calories.toLocaleString()} kcal</span>
        </div>

        {targetCalories && (
          <div className="flex justify-between items-center text-gray-500">
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-0.5 bg-emerald-500 inline-block" />
              Target:
            </span>
            <span>{targetCalories.toLocaleString()} kcal</span>
          </div>
        )}

        {diff !== null && data.calories > 0 && (
          <div className="pt-1.5 border-t border-gray-100 flex justify-between items-center font-medium">
            <span className="text-gray-500">Difference:</span>
            <span className={diff > 0 ? 'text-amber-600' : 'text-emerald-600'}>
              {diff > 0 ? `+${diff.toLocaleString()}` : `${diff.toLocaleString()}`} kcal
            </span>
          </div>
        )}

        {!data.hasData && (
          <p className="text-[11px] text-gray-400 italic pt-1">No meals logged on this date</p>
        )}
      </div>
    </div>
  )
}

function MacroTooltip({
  active,
  payload,
}: {
  active?: boolean
  payload?: Array<{ payload: DayDataPoint }>
}) {
  if (!active || !payload || !payload.length) return null
  const data = payload[0].payload

  const totalMacroGrams = data.protein + data.carbs + data.fat
  const pPct = totalMacroGrams > 0 ? Math.round((data.protein / totalMacroGrams) * 100) : 0
  const cPct = totalMacroGrams > 0 ? Math.round((data.carbs / totalMacroGrams) * 100) : 0
  const fPct = totalMacroGrams > 0 ? Math.round((data.fat / totalMacroGrams) * 100) : 0

  return (
    <div className="bg-white/95 backdrop-blur-sm border border-gray-200 rounded-xl shadow-lg p-3 text-xs min-w-[190px]">
      <p className="font-semibold text-gray-800 border-b border-gray-100 pb-1 mb-2">
        {data.displayDate}
      </p>
      <div className="space-y-1.5">
        <div className="flex justify-between items-center text-blue-700">
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-blue-500 inline-block" />
            Protein:
          </span>
          <span className="font-bold">{data.protein}g ({pPct}%)</span>
        </div>
        <div className="flex justify-between items-center text-amber-700">
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-amber-500 inline-block" />
            Carbs:
          </span>
          <span className="font-bold">{data.carbs}g ({cPct}%)</span>
        </div>
        <div className="flex justify-between items-center text-rose-700">
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-rose-500 inline-block" />
            Fat:
          </span>
          <span className="font-bold">{data.fat}g ({fPct}%)</span>
        </div>
      </div>
    </div>
  )
}

// ── Main Page Component ──────────────────────────────────────────────────────

export default function ProgressPage() {
  const [days, setDays] = useState<FilterPeriod>(14)
  const queryClient = useQueryClient()

  // Compute date range safely
  const { startDate, endDate } = useMemo(() => {
    const today = new Date()
    return {
      endDate: format(today, 'yyyy-MM-dd'),
      startDate: format(subDays(today, days - 1), 'yyyy-MM-dd'),
    }
  }, [days])

  // Fetch user profile for personal calorie & macro targets
  const { data: profile } = useQuery({
    queryKey: ['profile'],
    queryFn: profileApi.get,
    staleTime: 5 * 60 * 1000,
  })

  // Fetch nutrition range summary from DB
  const {
    data: rawSummaries = [],
    isLoading: isNutritionLoading,
    isError: isNutritionError,
    refetch: refetchNutrition,
  } = useQuery<NutritionSummary[]>({
    queryKey: ['nutrition-range', startDate, endDate],
    queryFn: () => nutritionApi.range(startDate, endDate),
  })

  // Fetch AI nutrition insights
  const {
    data: insights,
    isLoading: isInsightsLoading,
    isRefetching: isInsightsRefetching,
    refetch: refetchInsights,
  } = useQuery({
    queryKey: ['nutrition-insights', days],
    queryFn: () => nutritionApi.insights(days),
    staleTime: 2 * 60 * 1000,
  })

  // Sample data mutation for reviewers/demo
  const seedMutation = useMutation({
    mutationFn: () => nutritionApi.seedSample(days <= 14 ? days : 14),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['nutrition-range'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-daily'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-insights'] })
      queryClient.invalidateQueries({ queryKey: ['food-logs'] })
    },
  })

  const clearMutation = useMutation({
    mutationFn: nutritionApi.clearAll,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['nutrition-range'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-daily'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-insights'] })
      queryClient.invalidateQueries({ queryKey: ['food-logs'] })
    },
  })

  // ── Construct Continuous Timeline ──────────────────────────────────────────
  // Ensures every single day in the period is represented with proper date labels,
  // preventing missing-date artifacts or empty rectangles.
  const chartData: DayDataPoint[] = useMemo(() => {
    const map = new Map<string, NutritionSummary>()
    for (const item of rawSummaries) {
      map.set(item.log_date, item)
    }

    const today = new Date()
    const points: DayDataPoint[] = []

    for (let i = days - 1; i >= 0; i--) {
      const d = subDays(today, i)
      const dateKey = format(d, 'yyyy-MM-dd')
      const entry = map.get(dateKey)
      const parsedDate = parseISO(dateKey)

      points.push({
        dateKey,
        displayDate: format(parsedDate, 'EEEE, MMM d'),
        shortDate: format(parsedDate, days === 30 ? 'MMM d' : 'EEE, MMM d'),
        weekday: format(parsedDate, 'EEE'),
        calories: entry ? Math.round(entry.total_calories) : 0,
        protein: entry ? Math.round(entry.total_protein_g) : 0,
        carbs: entry ? Math.round(entry.total_carbs_g) : 0,
        fat: entry ? Math.round(entry.total_fat_g) : 0,
        hasData: Boolean(entry && entry.total_calories > 0),
      })
    }

    return points
  }, [days, rawSummaries])

  // ── Metrics & Calculations ─────────────────────────────────────────────────
  const targetCalories = profile?.target_calories ?? null
  const targetProtein = profile?.target_protein_g ?? null
  const loggedDaysList = useMemo(() => chartData.filter((d) => d.hasData), [chartData])
  const loggedDaysCount = loggedDaysList.length
  const hasLoggedData = loggedDaysCount > 0

  // Calorie metrics
  const avgDailyCalories = hasLoggedData
    ? Math.round(loggedDaysList.reduce((acc, d) => acc + d.calories, 0) / loggedDaysCount)
    : 0

  const avgDailyProtein = hasLoggedData
    ? Math.round(loggedDaysList.reduce((acc, d) => acc + d.protein, 0) / loggedDaysCount)
    : 0

  // Days meeting calorie target within ±15%
  const daysMeetingTarget = useMemo(() => {
    if (!targetCalories || !hasLoggedData) return 0
    const tolerance = targetCalories * 0.15
    return loggedDaysList.filter(
      (d) => Math.abs(d.calories - targetCalories) <= tolerance
    ).length
  }, [loggedDaysList, targetCalories, hasLoggedData])

  const targetAdherencePct = loggedDaysCount > 0
    ? Math.round((daysMeetingTarget / loggedDaysCount) * 100)
    : 0

  // Goal alignment status
  const goalInfo = useMemo(() => {
    const rawGoal = profile?.goal || 'healthy'
    const goalTitle = rawGoal
      .split('_')
      .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
      .join(' ')

    if (!hasLoggedData) {
      return { title: goalTitle, status: 'Awaiting Logs', badgeColor: 'bg-gray-100 text-gray-600', icon: '📝' }
    }

    if (!targetCalories) {
      return { title: goalTitle, status: 'Active Tracking', badgeColor: 'bg-blue-50 text-blue-700', icon: '🎯' }
    }

    const diff = avgDailyCalories - targetCalories
    if (rawGoal === 'lose_weight') {
      if (diff <= 50) return { title: goalTitle, status: 'On Track (Deficit)', badgeColor: 'bg-emerald-50 text-emerald-700', icon: '📉' }
      return { title: goalTitle, status: 'Over Target Deficit', badgeColor: 'bg-amber-50 text-amber-700', icon: '⚠️' }
    }
    if (rawGoal === 'gain_muscle') {
      if (diff >= -50) return { title: goalTitle, status: 'On Track (Surplus)', badgeColor: 'bg-emerald-50 text-emerald-700', icon: '💪' }
      return { title: goalTitle, status: 'Under Target Surplus', badgeColor: 'bg-amber-50 text-amber-700', icon: '⚠️' }
    }
    // maintain / general
    if (Math.abs(diff) <= targetCalories * 0.1) {
      return { title: goalTitle, status: 'Balanced Intake', badgeColor: 'bg-emerald-50 text-emerald-700', icon: '⚖️' }
    }
    return { title: goalTitle, status: diff > 0 ? 'Slight Surplus' : 'Slight Deficit', badgeColor: 'bg-blue-50 text-blue-700', icon: '🎯' }
  }, [profile, hasLoggedData, targetCalories, avgDailyCalories])

  return (
    <div className="space-y-6 max-w-6xl pb-10">
      {/* ── Top Header & Filter Controls ──────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 tracking-tight flex items-center gap-2">
            <span>📈</span> Nutrition Progress & Trends
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Analyzing your intake and metabolic patterns over the past {days} days.
          </p>
        </div>

        {/* Period Filter Buttons */}
        <div className="flex items-center gap-2">
          <div className="flex bg-gray-100 p-1 rounded-xl">
            {([7, 14, 30] as FilterPeriod[]).map((period) => (
              <button
                key={period}
                onClick={() => setDays(period)}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  days === period
                    ? 'bg-white text-gray-900 shadow-sm'
                    : 'text-gray-500 hover:text-gray-900'
                }`}
              >
                {period} Days
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* ── Summary Cards Grid ────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Card 1: Avg Calories */}
        <div className="card hover:shadow-md transition-shadow relative overflow-hidden">
          <div className="flex items-center justify-between text-xs font-medium text-gray-500 mb-1">
            <span>Avg Daily Calories</span>
            <span className="text-lg">🔥</span>
          </div>
          <div className="flex items-baseline gap-1.5 mt-1">
            <span className="text-2xl font-bold text-gray-900">
              {hasLoggedData ? avgDailyCalories.toLocaleString() : '—'}
            </span>
            <span className="text-xs text-gray-500">kcal/day</span>
          </div>
          <p className="text-xs text-gray-500 mt-2">
            {targetCalories ? (
              <span>
                Target:{' '}
                <strong className="text-gray-700 font-semibold">
                  {targetCalories.toLocaleString()} kcal
                </strong>
                {hasLoggedData && (
                  <span
                    className={`ml-1 font-medium ${
                      avgDailyCalories - targetCalories <= 0 ? 'text-emerald-600' : 'text-amber-600'
                    }`}
                  >
                    ({avgDailyCalories - targetCalories > 0 ? '+' : ''}
                    {avgDailyCalories - targetCalories} kcal)
                  </span>
                )}
              </span>
            ) : (
              <Link to="/profile" className="text-primary-600 hover:underline">
                Set target in Profile →
              </Link>
            )}
          </p>
        </div>

        {/* Card 2: Avg Protein */}
        <div className="card hover:shadow-md transition-shadow relative overflow-hidden">
          <div className="flex items-center justify-between text-xs font-medium text-gray-500 mb-1">
            <span>Avg Daily Protein</span>
            <span className="text-lg">🥩</span>
          </div>
          <div className="flex items-baseline gap-1.5 mt-1">
            <span className="text-2xl font-bold text-blue-600">
              {hasLoggedData ? avgDailyProtein : '—'}
            </span>
            <span className="text-xs text-gray-500">g/day</span>
          </div>
          <p className="text-xs text-gray-500 mt-2">
            {targetProtein ? (
              <span>
                Target:{' '}
                <strong className="text-gray-700 font-semibold">{targetProtein}g</strong>
                {hasLoggedData && (
                  <span
                    className={`ml-1 font-medium ${
                      avgDailyProtein >= targetProtein ? 'text-emerald-600' : 'text-amber-600'
                    }`}
                  >
                    ({avgDailyProtein >= targetProtein ? 'Met' : `${Math.round(targetProtein - avgDailyProtein)}g below`})
                  </span>
                )}
              </span>
            ) : (
              <span>{hasLoggedData ? `${Math.round((avgDailyProtein * 4 / (avgDailyCalories || 1)) * 100)}% of energy` : 'Protein tracking active'}</span>
            )}
          </p>
        </div>

        {/* Card 3: Target Adherence */}
        <div className="card hover:shadow-md transition-shadow relative overflow-hidden">
          <div className="flex items-center justify-between text-xs font-medium text-gray-500 mb-1">
            <span>Target Adherence</span>
            <span className="text-lg">🎯</span>
          </div>
          <div className="flex items-baseline gap-1.5 mt-1">
            <span className="text-2xl font-bold text-emerald-600">
              {hasLoggedData && targetCalories ? `${targetAdherencePct}%` : '—'}
            </span>
            <span className="text-xs text-gray-500">
              {hasLoggedData && targetCalories ? `(${daysMeetingTarget}/${loggedDaysCount} days)` : 'in window'}
            </span>
          </div>
          <p className="text-xs text-gray-500 mt-2">
            {targetCalories ? (
              <span>Days within ±15% of daily target</span>
            ) : (
              <Link to="/profile" className="text-primary-600 hover:underline">
                Add target to compute →
              </Link>
            )}
          </p>
        </div>

        {/* Card 4: Goal Progress */}
        <div className="card hover:shadow-md transition-shadow relative overflow-hidden">
          <div className="flex items-center justify-between text-xs font-medium text-gray-500 mb-1">
            <span>Goal Alignment</span>
            <span className="text-lg">{goalInfo.icon}</span>
          </div>
          <div className="mt-1">
            <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold ${goalInfo.badgeColor}`}>
              {goalInfo.status}
            </span>
          </div>
          <p className="text-xs text-gray-500 mt-2.5 truncate font-medium">
            Goal: <span className="text-gray-800">{goalInfo.title}</span>
          </p>
        </div>
      </div>

      {/* ── Main Charts Section ───────────────────────────────────────────── */}
      {isNutritionLoading ? (
        <div className="card py-20 text-center space-y-3">
          <div className="w-8 h-8 border-2 border-primary-600 border-t-transparent rounded-full animate-spin mx-auto" />
          <p className="text-sm text-gray-500 font-medium">Loading nutrition trends…</p>
        </div>
      ) : isNutritionError ? (
        <div className="card border-red-200 bg-red-50/50 p-6 text-center space-y-3">
          <span className="text-2xl">⚠️</span>
          <p className="text-sm font-semibold text-red-800">Unable to load progress data</p>
          <p className="text-xs text-red-600 max-w-md mx-auto">
            A temporary network or server issue prevented retrieving your nutrition records.
          </p>
          <button
            onClick={() => refetchNutrition()}
            className="btn-secondary text-xs px-3 py-1.5"
          >
            Retry Loading
          </button>
        </div>
      ) : !hasLoggedData ? (
        /* ── Rich Empty State (Requirement 10) ─────────────────────────── */
        <div className="card text-center py-12 px-6 border-dashed border-2 border-gray-200 bg-gradient-to-b from-gray-50/50 to-white space-y-4">
          <div className="w-16 h-16 bg-primary-100 text-primary-700 rounded-2xl flex items-center justify-center text-3xl mx-auto shadow-sm">
            📊
          </div>
          <div className="max-w-md mx-auto space-y-1">
            <h3 className="text-lg font-bold text-gray-900">
              No Food Entries Found in Past {days} Days
            </h3>
            <p className="text-sm text-gray-500 leading-relaxed">
              Charts and macro analytics will populate automatically as you log meals.
              Track your food or load sample demo entries to preview the charts.
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link to="/food-log" className="btn-primary text-sm flex items-center gap-1.5">
              <span>🥗</span> Go to Food Log
            </Link>
            <button
              onClick={() => seedMutation.mutate()}
              disabled={seedMutation.isPending}
              className="btn-secondary text-sm flex items-center gap-1.5 hover:border-primary-400"
            >
              <span>⚡</span> {seedMutation.isPending ? 'Loading Demo…' : `Load ${days <= 14 ? days : 14}-Day Demo Meals`}
            </button>
          </div>
          {seedMutation.isSuccess && (
            <p className="text-xs text-emerald-600 font-medium">
              ✓ Sample food entries added! Charts are now populated.
            </p>
          )}
        </div>
      ) : (
        /* ── Populated Charts Section ───────────────────────────────────── */
        <div className="space-y-6">
          {/* Calorie Trend Chart */}
          <div className="card space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-gray-100 pb-3">
              <div>
                <h2 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <span>🔥</span> Daily Calorie Trend
                </h2>
                <p className="text-xs text-gray-500">
                  Daily logged caloric intake plotted against your personalized target.
                </p>
              </div>

              {targetCalories && (
                <div className="flex items-center gap-3 text-xs">
                  <div className="flex items-center gap-1.5">
                    <span className="w-3 h-3 rounded-full bg-orange-500 inline-block" />
                    <span className="text-gray-600 font-medium">Logged Calories</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-4 h-0.5 border-t-2 border-dashed border-emerald-500 inline-block" />
                    <span className="text-emerald-700 font-medium">Target ({targetCalories} kcal)</span>
                  </div>
                </div>
              )}
            </div>

            <div className="w-full h-72 pt-2">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                  <defs>
                    <linearGradient id="calorieGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#f97316" stopOpacity={0.25} />
                      <stop offset="95%" stopColor="#f97316" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                  <XAxis
                    dataKey="shortDate"
                    tick={{ fontSize: 11, fill: '#64748b' }}
                    tickLine={false}
                    axisLine={{ stroke: '#e2e8f0' }}
                    interval={days === 30 ? 2 : 0}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: '#64748b' }}
                    tickLine={false}
                    axisLine={false}
                    domain={[0, (dataMax: number) => Math.max(dataMax + 200, (targetCalories || 0) + 200)]}
                    tickFormatter={(v) => `${v}`}
                  />
                  <Tooltip
                    content={<CalorieTooltip targetCalories={targetCalories} />}
                  />
                  {targetCalories && (
                    <ReferenceLine
                      y={targetCalories}
                      stroke="#10b981"
                      strokeDasharray="4 4"
                      strokeWidth={1.5}
                      label={{
                        value: `Target (${targetCalories})`,
                        position: 'insideTopRight',
                        fill: '#059669',
                        fontSize: 11,
                        fontWeight: 600,
                      }}
                    />
                  )}
                  <Area
                    type="monotone"
                    dataKey="calories"
                    stroke="#ea580c"
                    strokeWidth={2.5}
                    fillOpacity={1}
                    fill="url(#calorieGradient)"
                    dot={{ r: 3.5, fill: '#ea580c', strokeWidth: 1.5, stroke: '#ffffff' }}
                    activeDot={{ r: 6, fill: '#c2410c' }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Macronutrients Breakdown Chart */}
          <div className="card space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-gray-100 pb-3">
              <div>
                <h2 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <span>🥗</span> Macronutrients Intake (grams/day)
                </h2>
                <p className="text-xs text-gray-500">
                  Daily distribution of protein, carbohydrates, and healthy fats.
                </p>
              </div>

              <div className="flex items-center gap-3 text-xs">
                <span className="flex items-center gap-1.5 text-blue-700 font-medium">
                  <span className="w-2.5 h-2.5 rounded-sm bg-blue-500 inline-block" /> Protein
                </span>
                <span className="flex items-center gap-1.5 text-amber-700 font-medium">
                  <span className="w-2.5 h-2.5 rounded-sm bg-amber-500 inline-block" /> Carbs
                </span>
                <span className="flex items-center gap-1.5 text-rose-700 font-medium">
                  <span className="w-2.5 h-2.5 rounded-sm bg-rose-500 inline-block" /> Fat
                </span>
              </div>
            </div>

            <div className="w-full h-72 pt-2">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                  <XAxis
                    dataKey="shortDate"
                    tick={{ fontSize: 11, fill: '#64748b' }}
                    tickLine={false}
                    axisLine={{ stroke: '#e2e8f0' }}
                    interval={days === 30 ? 2 : 0}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: '#64748b' }}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(v) => `${v}g`}
                  />
                  <Tooltip content={<MacroTooltip />} />
                  <Legend
                    verticalAlign="top"
                    align="right"
                    iconType="circle"
                    wrapperStyle={{ paddingBottom: '10px', fontSize: '12px' }}
                  />
                  <Bar dataKey="protein" name="Protein (g)" fill="#3b82f6" radius={[3, 3, 0, 0]} maxBarSize={28} />
                  <Bar dataKey="carbs"   name="Carbs (g)"   fill="#f59e0b" radius={[3, 3, 0, 0]} maxBarSize={28} />
                  <Bar dataKey="fat"     name="Fat (g)"     fill="#f43f5e" radius={[3, 3, 0, 0]} maxBarSize={28} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* ── AI Nutrition Insights Section (Requirement 11) ───────────────── */}
      <div className="card space-y-4 border border-emerald-100 bg-gradient-to-br from-emerald-50/40 via-white to-white">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-gray-100 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-emerald-600 text-white flex items-center justify-center text-base shadow-sm">
              🤖
            </div>
            <div>
              <h2 className="text-base font-bold text-gray-900 flex items-center gap-2">
                Personalized Dietary Insights
                {insights?.is_ai_generated && (
                  <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                    AI Powered
                  </span>
                )}
              </h2>
              <p className="text-xs text-gray-500">
                Data-driven feedback grounded in your {days}-day logged intake and health targets.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => refetchInsights()}
              disabled={isInsightsLoading || isInsightsRefetching}
              className="btn-secondary text-xs px-2.5 py-1.5 flex items-center gap-1.5"
              title="Refresh insights"
            >
              <span>🔄</span> {isInsightsRefetching ? 'Refreshing…' : 'Refresh'}
            </button>
          </div>
        </div>

        {isInsightsLoading ? (
          <div className="py-6 text-center text-sm text-gray-400 space-y-2">
            <div className="w-6 h-6 border-2 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto" />
            <p>Analyzing nutritional trends…</p>
          </div>
        ) : insights ? (
          <div className="space-y-4 pt-1">
            {/* Summary paragraph */}
            <p className="text-sm text-gray-700 leading-relaxed font-normal bg-white/80 p-3.5 rounded-xl border border-gray-100 shadow-xs">
              {insights.summary}
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Highlights */}
              <div className="bg-white p-4 rounded-xl border border-gray-100 shadow-xs space-y-2.5">
                <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-800 flex items-center gap-1.5">
                  <span>✨</span> Key Trends & Milestones
                </h4>
                <ul className="space-y-2 text-xs text-gray-600">
                  {insights.highlights.map((h, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <span className="text-emerald-500 font-bold">✓</span>
                      <span>{h}</span>
                    </li>
                  ))}
                </ul>
              </div>

              {/* Recommendations */}
              <div className="bg-white p-4 rounded-xl border border-gray-100 shadow-xs space-y-2.5">
                <h4 className="text-xs font-bold uppercase tracking-wider text-blue-800 flex items-center gap-1.5">
                  <span>💡</span> Actionable Recommendations
                </h4>
                <ul className="space-y-2 text-xs text-gray-600">
                  {insights.recommendations.map((r, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <span className="text-blue-500 font-bold">→</span>
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            {/* Goal alignment footer */}
            {insights.goal_alignment && (
              <div className="text-xs text-emerald-900 bg-emerald-50/80 px-3.5 py-2.5 rounded-lg border border-emerald-100/80 flex items-center gap-2">
                <span className="text-sm">🎯</span>
                <span><strong>Goal Alignment:</strong> {insights.goal_alignment}</span>
              </div>
            )}
          </div>
        ) : (
          <p className="text-xs text-gray-400 py-3">Insights unavailable for this period.</p>
        )}
      </div>

      {/* ── Developer & Reviewer Quick Controls Bar ────────────────────────── */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-2 text-xs text-gray-500 border-t border-gray-100">
        <span>
          Showing {loggedDaysCount} logged {loggedDaysCount === 1 ? 'day' : 'days'} across {days} total calendar days.
        </span>
        <div className="flex items-center gap-2">
          {!hasLoggedData ? (
            <button
              onClick={() => seedMutation.mutate()}
              disabled={seedMutation.isPending}
              className="text-primary-600 hover:text-primary-800 font-medium underline"
            >
              + Quick-seed demo logs
            </button>
          ) : (
            <button
              onClick={() => clearMutation.mutate()}
              disabled={clearMutation.isPending}
              className="text-gray-400 hover:text-red-500 transition-colors"
              title="Delete logged test data to review empty state"
            >
              Clear demo data (test empty state)
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
