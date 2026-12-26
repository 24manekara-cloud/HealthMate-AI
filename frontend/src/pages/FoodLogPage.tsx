import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { format, addDays, subDays } from 'date-fns'
import { foodLogApi, nutritionApi } from '@/api/services'
import type { MealType, FoodLogCreate } from '@/types'

const MEAL_TYPES: { id: MealType; label: string; icon: string }[] = [
  { id: 'breakfast', label: 'Breakfast', icon: '🌅' },
  { id: 'lunch',     label: 'Lunch',     icon: '☀️' },
  { id: 'dinner',    label: 'Dinner',    icon: '🌙' },
  { id: 'snack',     label: 'Snack',     icon: '🍎' },
]

const QUICK_PRESETS = [
  { name: 'Oatmeal & Berries', meal: 'breakfast', qty: 150, unit: 'g', cal: 320, p: 10, c: 56, f: 6 },
  { name: 'Greek Yogurt & Honey', meal: 'breakfast', qty: 200, unit: 'g', cal: 260, p: 20, c: 32, f: 4 },
  { name: 'Grilled Chicken & Rice', meal: 'lunch', qty: 350, unit: 'g', cal: 540, p: 48, c: 52, f: 12 },
  { name: 'Tofu Quinoa Veggie Bowl', meal: 'lunch', qty: 300, unit: 'g', cal: 460, p: 24, c: 54, f: 16 },
  { name: 'Baked Salmon & Asparagus', meal: 'dinner', qty: 300, unit: 'g', cal: 520, p: 42, c: 14, f: 28 },
  { name: 'Handful of Mixed Almonds', meal: 'snack', qty: 30, unit: 'g', cal: 180, p: 6, c: 6, f: 15 },
]

export default function FoodLogPage() {
  const [selectedDate, setSelectedDate] = useState(format(new Date(), 'yyyy-MM-dd'))
  const [mealType, setMealType] = useState<MealType>('breakfast')
  const [foodName, setFoodName] = useState('')
  const [quantity, setQuantity] = useState<number>(100)
  const [unit, setUnit] = useState('grams')
  const [calories, setCalories] = useState<number | ''>('')
  const [protein, setProtein] = useState<number | ''>('')
  const [carbs, setCarbs] = useState<number | ''>('')
  const [fat, setFat] = useState<number | ''>('')
  const [showAddForm, setShowAddForm] = useState(false)

  const queryClient = useQueryClient()

  // Food logs for selected date
  const { data: logs = [], isLoading } = useQuery({
    queryKey: ['food-logs', selectedDate],
    queryFn: () => foodLogApi.list(selectedDate),
  })

  // Daily summary from DB
  const { data: dailySummary } = useQuery({
    queryKey: ['nutrition-daily', selectedDate],
    queryFn: () => nutritionApi.daily(selectedDate),
  })

  // Mutations
  const createLogMutation = useMutation({
    mutationFn: foodLogApi.create,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['food-logs'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-daily'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-range'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-insights'] })
      resetForm()
      setShowAddForm(false)
    },
  })

  const deleteLogMutation = useMutation({
    mutationFn: foodLogApi.delete,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['food-logs'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-daily'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-range'] })
      queryClient.invalidateQueries({ queryKey: ['nutrition-insights'] })
    },
  })

  const resetForm = () => {
    setFoodName('')
    setQuantity(100)
    setCalories('')
    setProtein('')
    setCarbs('')
    setFat('')
  }

  const handleQuickAdd = (preset: typeof QUICK_PRESETS[0]) => {
    createLogMutation.mutate({
      food_name: preset.name,
      meal_type: preset.meal as MealType,
      quantity: preset.qty,
      unit: preset.unit,
      calories: preset.cal,
      protein_g: preset.p,
      carbs_g: preset.c,
      fat_g: preset.f,
      logged_date: selectedDate,
    })
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!foodName.trim()) return

    // Auto-calc calories if omitted but macros entered
    const pNum = Number(protein) || 0
    const cNum = Number(carbs) || 0
    const fNum = Number(fat) || 0
    const calcCal = calories !== '' ? Number(calories) : Math.round(pNum * 4 + cNum * 4 + fNum * 9)

    const payload: FoodLogCreate = {
      food_name: foodName.trim(),
      meal_type: mealType,
      quantity: Number(quantity) || 100,
      unit,
      calories: calcCal || null,
      protein_g: protein !== '' ? pNum : null,
      carbs_g: carbs !== '' ? cNum : null,
      fat_g: fat !== '' ? fNum : null,
      fiber_g: null,
      sugar_g: null,
      sodium_mg: null,
      logged_date: selectedDate,
    }

    createLogMutation.mutate(payload)
  }

  // Navigation helpers
  const handlePrevDay = () => {
    const prev = subDays(new Date(selectedDate + 'T00:00:00'), 1)
    setSelectedDate(format(prev, 'yyyy-MM-dd'))
  }

  const handleNextDay = () => {
    const next = addDays(new Date(selectedDate + 'T00:00:00'), 1)
    setSelectedDate(format(next, 'yyyy-MM-dd'))
  }

  const handleToday = () => {
    setSelectedDate(format(new Date(), 'yyyy-MM-dd'))
  }

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Top Header & Date Navigation */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">🥗 Food Log</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            Track your daily nutrition and meal history.
          </p>
        </div>

        {/* Date Selector Bar */}
        <div className="flex items-center gap-2 bg-white border border-gray-200 rounded-xl p-1.5 shadow-sm">
          <button
            onClick={handlePrevDay}
            className="p-1.5 text-gray-500 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
            title="Previous Day"
          >
            ←
          </button>
          <input
            type="date"
            value={selectedDate}
            onChange={(e) => setSelectedDate(e.target.value)}
            className="text-sm font-semibold text-gray-800 bg-transparent border-none focus:outline-none cursor-pointer px-2"
          />
          <button
            onClick={handleNextDay}
            className="p-1.5 text-gray-500 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
            title="Next Day"
          >
            →
          </button>
          <button
            onClick={handleToday}
            className="text-xs font-medium text-primary-700 bg-primary-50 hover:bg-primary-100 px-2.5 py-1 rounded-md transition-colors ml-1"
          >
            Today
          </button>
        </div>
      </div>

      {/* Daily Nutrition Summary Ribbon */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="card border-l-4 border-l-orange-500">
          <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Calories</p>
          <p className="text-2xl font-bold text-orange-600 mt-1">
            {Math.round(dailySummary?.total_calories ?? 0)}
            <span className="text-xs font-normal text-gray-500 ml-1">kcal</span>
          </p>
        </div>
        <div className="card border-l-4 border-l-blue-500">
          <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Protein</p>
          <p className="text-2xl font-bold text-blue-600 mt-1">
            {Math.round(dailySummary?.total_protein_g ?? 0)}
            <span className="text-xs font-normal text-gray-500 ml-1">g</span>
          </p>
        </div>
        <div className="card border-l-4 border-l-amber-500">
          <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Carbohydrates</p>
          <p className="text-2xl font-bold text-amber-600 mt-1">
            {Math.round(dailySummary?.total_carbs_g ?? 0)}
            <span className="text-xs font-normal text-gray-500 ml-1">g</span>
          </p>
        </div>
        <div className="card border-l-4 border-l-rose-500">
          <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Fat</p>
          <p className="text-2xl font-bold text-rose-600 mt-1">
            {Math.round(dailySummary?.total_fat_g ?? 0)}
            <span className="text-xs font-normal text-gray-500 ml-1">g</span>
          </p>
        </div>
      </div>

      {/* Action Bar & Quick Presets */}
      <div className="card space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-gray-800">Quick Add Meals</h2>
            <p className="text-xs text-gray-500">One-click healthy favorites or enter custom food details</p>
          </div>
          <button
            onClick={() => setShowAddForm(!showAddForm)}
            className="btn-primary text-sm flex items-center justify-center gap-1.5"
          >
            {showAddForm ? '✕ Close Form' : '+ Custom Food Item'}
          </button>
        </div>

        {/* Quick Presets Pills */}
        <div className="flex flex-wrap gap-2 pt-1">
          {QUICK_PRESETS.map((preset) => (
            <button
              key={preset.name}
              onClick={() => handleQuickAdd(preset)}
              disabled={createLogMutation.isPending}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-gray-200 bg-gray-50 text-gray-700 hover:bg-primary-50 hover:border-primary-300 hover:text-primary-800 transition-colors disabled:opacity-50"
            >
              <span>+</span>
              <span>{preset.name}</span>
              <span className="text-gray-400">({preset.cal} kcal)</span>
            </button>
          ))}
        </div>

        {/* Custom Food Form */}
        {showAddForm && (
          <form onSubmit={handleSubmit} className="border-t border-gray-100 pt-4 mt-4 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
              <div className="sm:col-span-2">
                <label className="label">Food Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Scrambled Eggs with Spinach"
                  className="input-field"
                  value={foodName}
                  onChange={(e) => setFoodName(e.target.value)}
                />
              </div>

              <div>
                <label className="label">Meal Type</label>
                <select
                  value={mealType}
                  onChange={(e) => setMealType(e.target.value as MealType)}
                  className="input-field capitalize"
                >
                  {MEAL_TYPES.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.icon} {m.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="label">Amount</label>
                  <input
                    type="number"
                    min="1"
                    className="input-field"
                    value={quantity}
                    onChange={(e) => setQuantity(Number(e.target.value))}
                  />
                </div>
                <div>
                  <label className="label">Unit</label>
                  <select
                    value={unit}
                    onChange={(e) => setUnit(e.target.value)}
                    className="input-field"
                  >
                    <option value="grams">grams</option>
                    <option value="oz">oz</option>
                    <option value="serving">serving</option>
                    <option value="cup">cup</option>
                    <option value="piece">piece</option>
                    <option value="ml">ml</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Macros row */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div>
                <label className="label text-orange-700">Calories (kcal)</label>
                <input
                  type="number"
                  placeholder="e.g. 350"
                  className="input-field focus:border-orange-500 focus:ring-orange-500"
                  value={calories}
                  onChange={(e) => setCalories(e.target.value === '' ? '' : Number(e.target.value))}
                />
              </div>
              <div>
                <label className="label text-blue-700">Protein (g)</label>
                <input
                  type="number"
                  step="0.5"
                  placeholder="e.g. 25"
                  className="input-field focus:border-blue-500 focus:ring-blue-500"
                  value={protein}
                  onChange={(e) => setProtein(e.target.value === '' ? '' : Number(e.target.value))}
                />
              </div>
              <div>
                <label className="label text-amber-700">Carbs (g)</label>
                <input
                  type="number"
                  step="0.5"
                  placeholder="e.g. 40"
                  className="input-field focus:border-amber-500 focus:ring-amber-500"
                  value={carbs}
                  onChange={(e) => setCarbs(e.target.value === '' ? '' : Number(e.target.value))}
                />
              </div>
              <div>
                <label className="label text-rose-700">Fat (g)</label>
                <input
                  type="number"
                  step="0.5"
                  placeholder="e.g. 12"
                  className="input-field focus:border-rose-500 focus:ring-rose-500"
                  value={fat}
                  onChange={(e) => setFat(e.target.value === '' ? '' : Number(e.target.value))}
                />
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setShowAddForm(false)}
                className="btn-secondary text-sm"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={createLogMutation.isPending || !foodName.trim()}
                className="btn-primary text-sm"
              >
                {createLogMutation.isPending ? 'Logging…' : 'Save Food Entry'}
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Logged Meals by Category */}
      <div className="space-y-4">
        {isLoading ? (
          <div className="card text-center py-8 text-gray-400 text-sm">
            Loading food logs…
          </div>
        ) : logs.length === 0 ? (
          <div className="card text-center py-12 space-y-3">
            <span className="text-4xl block">🍽️</span>
            <h3 className="text-base font-semibold text-gray-800">
              No meals logged for {format(new Date(selectedDate + 'T00:00:00'), 'EEEE, MMMM d, yyyy')}
            </h3>
            <p className="text-sm text-gray-500 max-w-md mx-auto">
              Use the quick add pills above or click &quot;+ Custom Food Item&quot; to log your meals for this date.
            </p>
          </div>
        ) : (
          MEAL_TYPES.map(({ id: typeId, label, icon }) => {
            const mealLogs = logs.filter((l) => l.meal_type === typeId)
            const mealCals = mealLogs.reduce((acc, curr) => acc + (curr.calories || 0), 0)
            const mealProt = mealLogs.reduce((acc, curr) => acc + (curr.protein_g || 0), 0)

            return (
              <div key={typeId} className="card space-y-3">
                <div className="flex items-center justify-between border-b border-gray-100 pb-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xl">{icon}</span>
                    <h3 className="font-semibold text-gray-900">{label}</h3>
                  </div>
                  <div className="text-xs font-medium text-gray-500">
                    <span className="text-orange-600 font-semibold">{Math.round(mealCals)} kcal</span>
                    {' · '}
                    <span className="text-blue-600 font-semibold">{Math.round(mealProt)}g protein</span>
                  </div>
                </div>

                {mealLogs.length === 0 ? (
                  <p className="text-xs text-gray-400 italic py-1">Nothing logged yet</p>
                ) : (
                  <div className="divide-y divide-gray-50">
                    {mealLogs.map((log) => (
                      <div
                        key={log.id}
                        className="py-2.5 flex items-center justify-between text-sm group"
                      >
                        <div>
                          <p className="font-medium text-gray-800">{log.food_name}</p>
                          <p className="text-xs text-gray-500">
                            {log.quantity} {log.unit}
                            {log.protein_g !== null && ` · ${log.protein_g}g P`}
                            {log.carbs_g !== null && ` · ${log.carbs_g}g C`}
                            {log.fat_g !== null && ` · ${log.fat_g}g F`}
                          </p>
                        </div>

                        <div className="flex items-center gap-4">
                          <span className="text-xs font-semibold text-gray-700">
                            {log.calories !== null ? `${Math.round(log.calories)} kcal` : '—'}
                          </span>
                          <button
                            onClick={() => deleteLogMutation.mutate(log.id)}
                            className="text-gray-300 hover:text-red-500 transition-colors p-1"
                            title="Delete entry"
                          >
                            🗑️
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
