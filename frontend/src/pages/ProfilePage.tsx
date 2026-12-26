import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { profileApi } from '@/api/services'
import type { ProfileCreate } from '@/types'

const GOALS = ['lose_weight', 'gain_muscle', 'maintain', 'eat_healthy']
const ACTIVITY = ['sedentary', 'light', 'moderate', 'active', 'very_active']
const PREFERENCES = ['vegan', 'vegetarian', 'gluten_free', 'dairy_free', 'keto', 'paleo']
const COMMON_ALLERGIES = ['peanuts', 'tree_nuts', 'dairy', 'eggs', 'gluten', 'shellfish', 'soy', 'fish']

export default function ProfilePage() {
  const queryClient = useQueryClient()
  const { data: profile, isLoading } = useQuery({
    queryKey: ['profile'],
    queryFn: profileApi.get,
    retry: false,
  })

  const [form, setForm] = useState<Partial<ProfileCreate>>({})
  const [saved, setSaved] = useState(false)

  const isNew = !profile

  const save = useMutation({
    mutationFn: (data: Partial<ProfileCreate>) =>
      isNew ? profileApi.create(data as ProfileCreate) : profileApi.update(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['profile'] })
      setSaved(true)
      setTimeout(() => setSaved(false), 3000)
    },
  })

  const current = { ...profile, ...form }

  const toggleTag = (key: 'dietary_preferences' | 'allergies', value: string) => {
    const list = (current[key] as string[]) ?? []
    const next = list.includes(value) ? list.filter((v) => v !== value) : [...list, value]
    setForm((f) => ({ ...f, [key]: next }))
  }

  if (isLoading) return <p className="text-gray-400 text-sm">Loading profile…</p>

  return (
    <div className="space-y-6 max-w-2xl">
      <h1 className="text-2xl font-bold text-gray-900">👤 My Profile</h1>

      <div className="card space-y-4">
        <h2 className="font-semibold text-gray-800">Personal Details</h2>
        <div className="grid grid-cols-2 gap-4">
          {([
            ['Full name', 'full_name', 'text'],
            ['Age', 'age', 'number'],
            ['Height (cm)', 'height_cm', 'number'],
            ['Weight (kg)', 'weight_kg', 'number'],
          ] as [string, keyof ProfileCreate, string][]).map(([label, key, type]) => (
            <div key={key}>
              <label className="label">{label}</label>
              <input
                type={type}
                className="input-field"
                defaultValue={current[key] as string ?? ''}
                onChange={(e) => setForm((f) => ({ ...f, [key]: type === 'number' ? Number(e.target.value) : e.target.value }))}
              />
            </div>
          ))}
        </div>

        <div>
          <label className="label">Gender</label>
          <select
            className="input-field"
            defaultValue={current.gender ?? ''}
            onChange={(e) => setForm((f) => ({ ...f, gender: e.target.value as ProfileCreate['gender'] }))}
          >
            <option value="">Select</option>
            <option value="male">Male</option>
            <option value="female">Female</option>
            <option value="other">Other</option>
          </select>
        </div>

        <div>
          <label className="label">Health Goal</label>
          <div className="flex flex-wrap gap-2">
            {GOALS.map((g) => (
              <button
                key={g}
                type="button"
                onClick={() => setForm((f) => ({ ...f, goal: g as ProfileCreate['goal'] }))}
                className={`px-3 py-1 rounded-full text-sm border transition-colors ${
                  current.goal === g
                    ? 'bg-primary-600 text-white border-primary-600'
                    : 'border-gray-300 text-gray-600 hover:border-primary-400'
                }`}
              >
                {g.replace('_', ' ')}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="label">Activity Level</label>
          <select
            className="input-field"
            defaultValue={current.activity_level ?? ''}
            onChange={(e) => setForm((f) => ({ ...f, activity_level: e.target.value as ProfileCreate['activity_level'] }))}
          >
            <option value="">Select</option>
            {ACTIVITY.map((a) => (
              <option key={a} value={a}>{a.replace('_', ' ')}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="card space-y-4">
        <h2 className="font-semibold text-gray-800">Dietary Preferences</h2>
        <div className="flex flex-wrap gap-2">
          {PREFERENCES.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => toggleTag('dietary_preferences', p)}
              className={`px-3 py-1 rounded-full text-sm border transition-colors ${
                ((current.dietary_preferences as string[]) ?? []).includes(p)
                  ? 'bg-primary-600 text-white border-primary-600'
                  : 'border-gray-300 text-gray-600 hover:border-primary-400'
              }`}
            >
              {p.replace('_', '-')}
            </button>
          ))}
        </div>

        <h2 className="font-semibold text-gray-800">Allergies</h2>
        <div className="flex flex-wrap gap-2">
          {COMMON_ALLERGIES.map((a) => (
            <button
              key={a}
              type="button"
              onClick={() => toggleTag('allergies', a)}
              className={`px-3 py-1 rounded-full text-sm border transition-colors ${
                ((current.allergies as string[]) ?? []).includes(a)
                  ? 'bg-red-500 text-white border-red-500'
                  : 'border-gray-300 text-gray-600 hover:border-red-300'
              }`}
            >
              {a}
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-center gap-4">
        <button
          className="btn-primary"
          disabled={save.isPending}
          onClick={() => save.mutate(form)}
        >
          {save.isPending ? 'Saving…' : isNew ? 'Create profile' : 'Save changes'}
        </button>
        {saved && <span className="text-green-600 text-sm">✓ Profile saved!</span>}
        {save.isError && <span className="text-red-600 text-sm">Failed to save profile.</span>}
      </div>
    </div>
  )
}
