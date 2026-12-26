import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { mealPlanApi } from '@/api/services'

export default function WhatIfPage() {
  const [form, setForm] = useState({
    original_food: '',
    substitute_food: '',
    quantity: 100,
    unit: 'grams',
  })

  const simulate = useMutation({ mutationFn: mealPlanApi.whatIf })

  const result = simulate.data

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">🔄 What-If Meal Simulator</h1>
      <p className="text-sm text-gray-500">
        Compare the nutritional impact of swapping one food for another.
      </p>

      <div className="card space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="label">Original food</label>
            <input
              className="input-field"
              placeholder="e.g. White rice"
              value={form.original_food}
              onChange={(e) => setForm((f) => ({ ...f, original_food: e.target.value }))}
            />
          </div>
          <div>
            <label className="label">Substitute food</label>
            <input
              className="input-field"
              placeholder="e.g. Brown rice"
              value={form.substitute_food}
              onChange={(e) => setForm((f) => ({ ...f, substitute_food: e.target.value }))}
            />
          </div>
          <div>
            <label className="label">Quantity</label>
            <input
              type="number"
              className="input-field"
              value={form.quantity}
              onChange={(e) => setForm((f) => ({ ...f, quantity: Number(e.target.value) }))}
            />
          </div>
          <div>
            <label className="label">Unit</label>
            <select
              className="input-field"
              value={form.unit}
              onChange={(e) => setForm((f) => ({ ...f, unit: e.target.value }))}
            >
              {['grams', 'ml', 'oz', 'cup', 'piece'].map((u) => (
                <option key={u}>{u}</option>
              ))}
            </select>
          </div>
        </div>

        <button
          className="btn-primary"
          disabled={simulate.isPending || !form.original_food || !form.substitute_food}
          onClick={() => simulate.mutate(form)}
        >
          {simulate.isPending ? 'Simulating…' : 'Simulate swap'}
        </button>
      </div>

      {result && (
        <div className="card space-y-4">
          <h2 className="text-lg font-semibold">Results</h2>
          <div className="grid grid-cols-3 gap-4 text-sm">
            {['calories', 'protein_g', 'carbs_g', 'fat_g'].map((key) => (
              <div key={key} className="text-center">
                <p className="text-xs text-gray-400 capitalize">{key.replace('_g', ' (g)')}</p>
                <p className="font-medium">{result.original_nutrition[key]?.toFixed(1)}</p>
                <p className="text-primary-600 font-medium">→ {result.substitute_nutrition[key]?.toFixed(1)}</p>
                <p
                  className={`text-xs ${
                    (result.delta[key] ?? 0) < 0 ? 'text-green-600' : 'text-red-500'
                  }`}
                >
                  {(result.delta[key] ?? 0) > 0 ? '+' : ''}
                  {result.delta[key]?.toFixed(1)}
                </p>
              </div>
            ))}
          </div>
          <div className="bg-primary-50 border border-primary-100 rounded-lg p-4 text-sm text-primary-800">
            <span className="font-medium">AI Analysis: </span>
            {result.ai_commentary}
          </div>
        </div>
      )}
    </div>
  )
}
