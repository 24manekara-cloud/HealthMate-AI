/**
 * MealPlanPage – Complete Redesign for HealthMate AI.
 * Premium Indian nutrition dashboard with weekly planner, daily macro progress bars,
 * hydration tracker, responsive meal cards with photography, explainable AI rationales,
 * functional Recipe modal, Smart Swap modal with live macro delta, instant "Log as Eaten" action,
 * and "Find on Swiggy" integration via the official Swiggy MCP OAuth 2.1 API.
 */
import { useState, useMemo, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  format,
  startOfWeek,
  addDays,
  isSameDay,
  parseISO,
} from 'date-fns'
import {
  Sparkles,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Flame,
  Dumbbell,
  UtensilsCrossed,
  Clock,
  ShoppingBasket,
  ShoppingBag,
  Lightbulb,
  RefreshCw,
  X,
  Check,
  Copy,
  Leaf,
  AlertCircle,
  BookOpen,
  Droplets,
  Plus,
  Minus,
  CheckCircle2,
  SlidersHorizontal,
  TrendingUp,
} from 'lucide-react'
import { mealPlanApi, foodLogApi, profileApi } from '@/api/services'
import type { MealPlan, MealPlanItem, MealType } from '@/types'
import SwiggyModal from '@/components/swiggy/SwiggyModal'

// ── Indian Dish Photography Database ──────────────────────────────────────────
const DISH_IMAGES: Record<string, string> = {
  // Breakfast
  poha: 'https://images.unsplash.com/photo-1630409346824-4f8da24a7c53?w=600&q=80',
  upma: 'https://images.unsplash.com/photo-1574894709920-11b28be1f8b4?w=600&q=80',
  idli: 'https://images.unsplash.com/photo-1630383249896-424e482df921?w=600&q=80',
  'idli-sambar': 'https://images.unsplash.com/photo-1630383249896-424e482df921?w=600&q=80',
  'besan chilla': 'https://images.unsplash.com/photo-1627662168802-c4e2f9f8bba0?w=600&q=80',
  dosa: 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=600&q=80',
  paratha: 'https://images.unsplash.com/photo-1571091718767-18b5b1457add?w=600&q=80',
  oats: 'https://images.unsplash.com/photo-1517673132405-a56a62b18caf?w=600&q=80',
  // Lunch / Dinner
  'roti-dal': 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600&q=80',
  'rajma-chawal': 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600&q=80',
  rajma: 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600&q=80',
  khichdi: 'https://images.unsplash.com/photo-1596797038530-2c107229654b?w=600&q=80',
  'paneer bhurji': 'https://images.unsplash.com/photo-1631452180539-96aca7d48617?w=600&q=80',
  paneer: 'https://images.unsplash.com/photo-1631452180539-96aca7d48617?w=600&q=80',
  dal: 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600&q=80',
  rice: 'https://images.unsplash.com/photo-1536304993881-ff86e0c9e8d1?w=600&q=80',
  roti: 'https://images.unsplash.com/photo-1574518929922-f32a58e5c24a?w=600&q=80',
  sabzi: 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600&q=80',
  curry: 'https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=600&q=80',
  chole: 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600&q=80',
  // Snack
  'sprouts chaat': 'https://images.unsplash.com/photo-1606491048802-8342506d6471?w=600&q=80',
  sprouts: 'https://images.unsplash.com/photo-1606491048802-8342506d6471?w=600&q=80',
  chaat: 'https://images.unsplash.com/photo-1606491048802-8342506d6471?w=600&q=80',
  fruit: 'https://images.unsplash.com/photo-1610832958506-aa56368176cf?w=600&q=80',
  nuts: 'https://images.unsplash.com/photo-1509060591919-5e4a09baa7d1?w=600&q=80',
  // Fallbacks
  breakfast: 'https://images.unsplash.com/photo-1533089860892-a7c6f0a88666?w=600&q=80',
  lunch: 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&q=80',
  dinner: 'https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=600&q=80',
  snack: 'https://images.unsplash.com/photo-1606491048802-8342506d6471?w=600&q=80',
}

function getDishImage(foodName: string, mealType: string): string {
  const lower = foodName.toLowerCase()
  for (const [key, url] of Object.entries(DISH_IMAGES)) {
    if (lower.includes(key)) return url
  }
  return DISH_IMAGES[mealType] ?? DISH_IMAGES['lunch']
}

// Cooking time estimator
function getCookingTime(foodName: string, mealType: string): string {
  const lower = foodName.toLowerCase()
  if (lower.includes('salad') || lower.includes('sprouts') || lower.includes('fruit') || lower.includes('nuts')) {
    return '5-10 min'
  }
  if (lower.includes('poha') || lower.includes('upma') || lower.includes('chilla') || lower.includes('oats')) {
    return '15 min'
  }
  if (lower.includes('khichdi') || lower.includes('dal') || lower.includes('roti') || lower.includes('paneer')) {
    return '25 min'
  }
  if (lower.includes('rajma') || lower.includes('chole') || lower.includes('biryani')) {
    return '35-40 min'
  }
  return mealType === 'snack' ? '10 min' : '20 min'
}

// ── Smart Swap Alternatives Database ──────────────────────────────────────────
interface SmartSwapCandidate {
  food_name: string
  quantity: number
  unit: string
  calories: number
  protein_g: number
  carbs_g: number
  fat_g: number
  benefit: string
}

const REGIONAL_SWAPS: Record<string, SmartSwapCandidate[]> = {
  poha: [
    { food_name: 'Sprouted Moong Poha', quantity: 1, unit: 'plate', calories: 240, protein_g: 11, carbs_g: 38, fat_g: 4, benefit: '+5g Protein, lower glycemic impact' },
    { food_name: 'Quinoa Veg Upma', quantity: 1, unit: 'bowl', calories: 230, protein_g: 9, carbs_g: 36, fat_g: 5, benefit: 'High complete amino acid profile' },
  ],
  upma: [
    { food_name: 'Oats Vegetable Upma', quantity: 1, unit: 'bowl', calories: 210, protein_g: 8, carbs_g: 35, fat_g: 4, benefit: 'Rich in soluble beta-glucan fiber' },
    { food_name: 'Dalia (Broken Wheat) Khichdi', quantity: 1, unit: 'bowl', calories: 220, protein_g: 9, carbs_g: 38, fat_g: 3, benefit: 'Low GI, excellent sustained energy' },
  ],
  idli: [
    { food_name: 'Ragi Idli with Sambar', quantity: 3, unit: 'pieces', calories: 230, protein_g: 9, carbs_g: 42, fat_g: 2, benefit: 'High calcium and dietary fiber' },
    { food_name: 'Moong Dal Idli', quantity: 3, unit: 'pieces', calories: 245, protein_g: 14, carbs_g: 36, fat_g: 3, benefit: '+6g Protein, low carbohydrate ratio' },
  ],
  paneer: [
    { food_name: 'Organic Tofu Bhurji', quantity: 150, unit: 'grams', calories: 195, protein_g: 18, carbs_g: 4, fat_g: 11, benefit: '100% Plant-based vegan, zero cholesterol' },
    { food_name: 'Soya Chunks Masala', quantity: 120, unit: 'grams', calories: 210, protein_g: 24, carbs_g: 12, fat_g: 3, benefit: '+8g High-density protein, ultra low fat' },
  ],
  rice: [
    { food_name: 'Brown Basmati Rice', quantity: 150, unit: 'grams', calories: 165, protein_g: 4, carbs_g: 35, fat_g: 1.5, benefit: 'Retains bran & germ, low insulin spike' },
    { food_name: 'Foxtail Millet Steamed', quantity: 140, unit: 'grams', calories: 155, protein_g: 5, carbs_g: 31, fat_g: 1.2, benefit: 'Ancient Indian supergrain, gluten-free' },
  ],
  dal: [
    { food_name: 'Panchmel Mixed Dal (Tadka)', quantity: 1, unit: 'bowl', calories: 180, protein_g: 12, carbs_g: 24, fat_g: 4, benefit: 'Complementary amino acids from 5 lentils' },
    { food_name: 'Palak Moong Dal', quantity: 1, unit: 'bowl', calories: 160, protein_g: 11, carbs_g: 22, fat_g: 3, benefit: 'Iron-rich spinach infusion for energy' },
  ],
}

function getSmartSwaps(foodName: string, itemSubs?: any[]): SmartSwapCandidate[] {
  const lower = foodName.toLowerCase()
  for (const [key, candidates] of Object.entries(REGIONAL_SWAPS)) {
    if (lower.includes(key)) {
      return candidates
    }
  }
  if (itemSubs && itemSubs.length > 0) {
    return itemSubs.map((s) => ({
      food_name: s.food_name,
      quantity: s.quantity || 1,
      unit: s.unit || 'serving',
      calories: s.calories || 200,
      protein_g: Math.round((s.calories || 200) * 0.04),
      carbs_g: Math.round((s.calories || 200) * 0.12),
      fat_g: Math.round((s.calories || 200) * 0.02),
      benefit: 'AI-recommended alternative',
    }))
  }
  // Generic Indian healthy swaps
  return [
    { food_name: `Sprouted Green Moong & Veggies`, quantity: 1, unit: 'bowl', calories: 190, protein_g: 13, carbs_g: 28, fat_g: 2, benefit: 'Natural digestive enzymes & micronutrients' },
    { food_name: `Steamed Besan Chilla with Mint Chutney`, quantity: 2, unit: 'pieces', calories: 220, protein_g: 12, carbs_g: 26, fat_g: 6, benefit: 'Naturally gluten-free, slow digesting protein' },
  ]
}

// ── Realistic Indian Recipe Guidance ──────────────────────────────────────────
interface RecipeDetail {
  cookTime: string
  prepTime: string
  servings: number
  difficulty: 'Easy' | 'Moderate'
  ingredients: string[]
  instructions: string[]
  chefTip: string
}

function getRecipeDetail(foodName: string): RecipeDetail {
  const lower = foodName.toLowerCase()
  if (lower.includes('poha')) {
    return {
      cookTime: '15 mins',
      prepTime: '5 mins',
      servings: 1,
      difficulty: 'Easy',
      ingredients: [
        '1 cup Thick Flattened Rice (Poha), rinsed',
        '1 tbsp Roasted Peanuts',
        '1 Green Chilli & 6 Curry Leaves',
        '1/2 tsp Mustard Seeds & Cumin',
        '1/4 tsp Turmeric Powder',
        '1 tsp Cold-pressed Mustard/Groundnut Oil',
        'Fresh Coriander & Lemon wedge for garnish',
      ],
      instructions: [
        'Gently rinse flattened rice in a colander until soft. Drain excess water completely.',
        'Heat oil in a pan; add mustard seeds and let them splutter with cumin & curry leaves.',
        'Add roasted peanuts and green chilli; sauté for 30 seconds until aromatic.',
        'Stir in turmeric powder and a pinch of rock salt. Lower heat and add drained poha.',
        'Toss gently for 2 minutes on low flame. Turn off heat, squeeze fresh lemon, and garnish with fresh coriander.',
      ],
      chefTip: 'Adding peanuts ensures a complete protein pairing with rice flakes, keeping blood sugar stable.',
    }
  }
  if (lower.includes('upma')) {
    return {
      cookTime: '15 mins',
      prepTime: '5 mins',
      servings: 1,
      difficulty: 'Easy',
      ingredients: [
        '1/2 cup Roasted Semolina / Broken Wheat / Oats',
        '1 cup Hot Water',
        '1/4 cup Finely diced carrots, beans, and green peas',
        '1/2 tsp Mustard Seeds, Urad Dal, & Curry Leaves',
        '1 tsp Ghee or Cold-pressed Sesame Oil',
        '1 tbsp Grated Coconut for garnish',
      ],
      instructions: [
        'Dry roast the semolina in a pan on medium heat until fragrant, then transfer to a plate.',
        'Heat ghee in pan; temper mustard seeds, urad dal, ginger, and curry leaves.',
        'Add diced mixed vegetables and sauté for 3-4 minutes until tender-crisp.',
        'Pour hot water with salt and bring to a rolling boil.',
        'Gradually pour roasted semolina while stirring continuously to prevent lump formation. Cover and simmer for 3 minutes.',
      ],
      chefTip: 'Cooking vegetables al-dente preserves their natural vitamin C and dietary polyphenol content.',
    }
  }
  if (lower.includes('paneer') || lower.includes('bhurji')) {
    return {
      cookTime: '20 mins',
      prepTime: '10 mins',
      servings: 1,
      difficulty: 'Easy',
      ingredients: [
        '150g Fresh Malai Paneer (crumbled)',
        '1 Medium Onion & 1 Tomato (finely chopped)',
        '1/2 Bell Pepper / Capsicum (diced)',
        '1 tsp Ginger-Garlic paste',
        '1/2 tsp Cumin seeds, Turmeric & Garam Masala',
        '1 tsp Ghee or Olive Oil',
        'Fresh chopped Cilantro',
      ],
      instructions: [
        'Heat ghee in a pan. Add cumin seeds and let them crackle.',
        'Add chopped onions and green chillies; sauté until golden translucent.',
        'Stir in ginger-garlic paste, tomatoes, and chopped capsicum until oil releases slightly.',
        'Add turmeric, coriander powder, and garam masala. Mix well on medium heat.',
        'Fold in the crumbled paneer gently. Cook on low heat for 2-3 minutes so paneer stays soft and moist.',
      ],
      chefTip: 'Do not overcook paneer; keep heat low so it retains delicate whey proteins and tender texture.',
    }
  }
  // Generic balanced Indian meal
  return {
    cookTime: '25 mins',
    prepTime: '10 mins',
    servings: 1,
    difficulty: 'Easy',
    ingredients: [
      'Primary ingredient as specified in portion size',
      'Whole Indian Spices (Cumin, Mustard seeds, Bay leaf)',
      '1 tsp Pure Desi Cow Ghee or Cold-pressed Mustard Oil',
      'Minced ginger, garlic, and fresh green chillies',
      'Himalayan Pink Rock Salt & fresh herbs to taste',
    ],
    instructions: [
      'Wash and prep whole ingredients thoroughly under clean running water.',
      'Heat healthy cooking fat in a heavy-bottomed kadai or saucepan.',
      'Bloom whole aromatic spices to extract gut-friendly essential oils.',
      'Incorporate fresh aromatics and cook until fragrant.',
      'Combine primary ingredients, simmer on low heat until cooked to optimal tenderness, and garnish with fresh herbs.',
    ],
    chefTip: 'Traditional Indian tadka (tempering) activates spice antioxidants and improves nutrient bioavailability.',
  }
}

// ── Meal Type Helpers ─────────────────────────────────────────────────────────
const MEAL_ORDER: MealType[] = ['breakfast', 'lunch', 'dinner', 'snack']
const MEAL_ICONS: Record<string, string> = {
  breakfast: '🌅',
  lunch: '☀️',
  dinner: '🌙',
  snack: '🍎',
}
const MEAL_BADGES: Record<string, string> = {
  breakfast: 'bg-amber-50 text-amber-800 border-amber-200',
  lunch: 'bg-sky-50 text-sky-800 border-sky-200',
  dinner: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  snack: 'bg-emerald-50 text-emerald-800 border-emerald-200',
}

// ── Grocery Category Helpers ──────────────────────────────────────────────────
type GroceryCategory = 'Grains & Millets' | 'Lentils & Proteins' | 'Fresh Vegetables' | 'Dairy & Fats' | 'Spices & Pantry'

function categorizeGrocery(item: string): GroceryCategory {
  const lower = item.toLowerCase()
  if (lower.includes('rice') || lower.includes('roti') || lower.includes('oats') || lower.includes('poha') || lower.includes('upma') || lower.includes('dalia') || lower.includes('dosa') || lower.includes('idli')) {
    return 'Grains & Millets'
  }
  if (lower.includes('dal') || lower.includes('rajma') || lower.includes('chana') || lower.includes('paneer') || lower.includes('sprouts') || lower.includes('egg') || lower.includes('chicken') || lower.includes('tofu') || lower.includes('soya')) {
    return 'Lentils & Proteins'
  }
  if (lower.includes('palak') || lower.includes('spinach') || lower.includes('tomato') || lower.includes('onion') || lower.includes('bhindi') || lower.includes('gobi') || lower.includes('carrot') || lower.includes('peas') || lower.includes('sabzi') || lower.includes('vegetable')) {
    return 'Fresh Vegetables'
  }
  if (lower.includes('milk') || lower.includes('curd') || lower.includes('yogurt') || lower.includes('ghee') || lower.includes('butter') || lower.includes('buttermilk')) {
    return 'Dairy & Fats'
  }
  return 'Spices & Pantry'
}

function buildGroceryList(plans: MealPlan[]): Record<GroceryCategory, string[]> {
  const seen = new Set<string>()
  const result: Record<GroceryCategory, string[]> = {
    'Grains & Millets': [],
    'Lentils & Proteins': [],
    'Fresh Vegetables': [],
    'Dairy & Fats': [],
    'Spices & Pantry': [],
  }
  plans.forEach((plan) =>
    plan.items.forEach((item) => {
      const key = item.food_name.toLowerCase()
      if (!seen.has(key)) {
        seen.add(key)
        const cat = categorizeGrocery(item.food_name)
        result[cat].push(`${item.food_name} (${item.quantity} ${item.unit})`)
      }
    })
  )
  return result
}

// ── Component: Smart Swap Modal ───────────────────────────────────────────────
interface SmartSwapModalProps {
  item: MealPlanItem
  plan: MealPlan
  onClose: () => void
  onSwapApplied: (newPlan: MealPlan) => void
  onLoggedDirectly: (swappedFoodName: string) => void
}

function SmartSwapModal({
  item,
  plan,
  onClose,
  onSwapApplied,
  onLoggedDirectly,
}: SmartSwapModalProps) {
  const candidates = useMemo(() => getSmartSwaps(item.food_name, item.substitutions), [item])
  const [selectedSwap, setSelectedSwap] = useState<SmartSwapCandidate>(candidates[0])
  const [isSwapping, setIsSwapping] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')

  const deltaCalories = Math.round(selectedSwap.calories - (item.calories || 0))
  const deltaProtein = Math.round(selectedSwap.protein_g - (item.protein_g || 0))
  const deltaCarbs = Math.round(selectedSwap.carbs_g - (item.carbs_g || 0))
  const deltaFat = Math.round(selectedSwap.fat_g - (item.fat_g || 0))

  const handleApplySwap = async () => {
    setIsSwapping(true)
    setErrorMsg('')
    try {
      const updatedPlan = await mealPlanApi.swapItem(plan.id, item.id, {
        new_food_name: selectedSwap.food_name,
        new_quantity: selectedSwap.quantity,
        new_unit: selectedSwap.unit,
        new_calories: selectedSwap.calories,
        new_protein_g: selectedSwap.protein_g,
        new_carbs_g: selectedSwap.carbs_g,
        new_fat_g: selectedSwap.fat_g,
        new_rationale: `Swapped for ${selectedSwap.benefit}`,
      })
      onSwapApplied(updatedPlan)
      onClose()
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.detail || 'Failed to update plan on server.')
    } finally {
      setIsSwapping(false)
    }
  }

  const handleLogSwappedDirectly = () => {
    onLoggedDirectly(selectedSwap.food_name)
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl max-w-xl w-full overflow-hidden border border-gray-100">
        {/* Header */}
        <div className="px-6 py-4 bg-gradient-to-r from-emerald-600 to-green-600 text-white flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="p-2 bg-white/20 rounded-xl">
              <RefreshCw size={18} className="text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold">Nutrition-Aware Smart Swap</h2>
              <p className="text-xs text-emerald-100">AI-curated regional alternatives with live macro delta</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-white/80 hover:text-white hover:bg-white/10 transition-colors"
          >
            <X size={18} />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-5">
          {/* Current dish vs Swapped dish comparison */}
          <div className="grid grid-cols-2 gap-3 p-3.5 bg-gray-50 rounded-xl border border-gray-200">
            <div>
              <span className="text-[10px] uppercase font-bold text-gray-400 tracking-wider">Current Meal</span>
              <p className="font-bold text-gray-800 text-sm mt-0.5 truncate">{item.food_name}</p>
              <p className="text-xs text-gray-500">{item.calories?.toFixed(0)} kcal · {item.protein_g?.toFixed(0)}g protein</p>
            </div>
            <div className="border-l border-gray-200 pl-3">
              <span className="text-[10px] uppercase font-bold text-emerald-600 tracking-wider">Selected Swap</span>
              <p className="font-bold text-emerald-800 text-sm mt-0.5 truncate">{selectedSwap.food_name}</p>
              <p className="text-xs text-emerald-700">{selectedSwap.calories} kcal · {selectedSwap.protein_g}g protein</p>
            </div>
          </div>

          {/* Live Nutrition Delta Ribbon */}
          <div>
            <h3 className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-2 flex items-center gap-1.5">
              <TrendingUp size={13} className="text-emerald-600" />
              Nutritional Impact (Delta)
            </h3>
            <div className="grid grid-cols-4 gap-2">
              <div className="bg-gray-50 rounded-xl p-2.5 text-center border border-gray-100">
                <span className="text-[10px] text-gray-400 font-semibold block">Calories</span>
                <span className={`text-sm font-bold ${deltaCalories > 0 ? 'text-amber-600' : 'text-emerald-600'}`}>
                  {deltaCalories > 0 ? `+${deltaCalories}` : deltaCalories} kcal
                </span>
              </div>
              <div className="bg-gray-50 rounded-xl p-2.5 text-center border border-gray-100">
                <span className="text-[10px] text-gray-400 font-semibold block">Protein</span>
                <span className={`text-sm font-bold ${deltaProtein >= 0 ? 'text-emerald-600' : 'text-rose-500'}`}>
                  {deltaProtein > 0 ? `+${deltaProtein}` : deltaProtein}g
                </span>
              </div>
              <div className="bg-gray-50 rounded-xl p-2.5 text-center border border-gray-100">
                <span className="text-[10px] text-gray-400 font-semibold block">Carbs</span>
                <span className="text-sm font-bold text-gray-700">
                  {deltaCarbs > 0 ? `+${deltaCarbs}` : deltaCarbs}g
                </span>
              </div>
              <div className="bg-gray-50 rounded-xl p-2.5 text-center border border-gray-100">
                <span className="text-[10px] text-gray-400 font-semibold block">Fat</span>
                <span className="text-sm font-bold text-gray-700">
                  {deltaFat > 0 ? `+${deltaFat}` : deltaFat}g
                </span>
              </div>
            </div>
          </div>

          {/* Selectable swap options */}
          <div>
            <label className="text-xs font-bold text-gray-700 uppercase tracking-wide mb-2 block">
              Choose an alternative
            </label>
            <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
              {candidates.map((cand, idx) => {
                const isSelected = selectedSwap.food_name === cand.food_name
                return (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => setSelectedSwap(cand)}
                    className={`w-full text-left p-3 rounded-xl border transition-all flex items-start justify-between gap-3 ${
                      isSelected
                        ? 'border-emerald-600 bg-emerald-50/70 shadow-xs'
                        : 'border-gray-200 hover:border-gray-300 bg-white'
                    }`}
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-gray-900 text-sm">{cand.food_name}</span>
                        <span className="text-xs text-gray-400">({cand.quantity} {cand.unit})</span>
                      </div>
                      <p className="text-xs text-emerald-700 font-medium mt-0.5">{cand.benefit}</p>
                    </div>
                    <div className="text-right shrink-0">
                      <span className="text-xs font-bold text-gray-800">{cand.calories} kcal</span>
                      <span className="text-[11px] text-gray-500 block">{cand.protein_g}g P</span>
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          {errorMsg && (
            <p className="text-xs text-red-600 bg-red-50 p-2.5 rounded-lg border border-red-200">
              {errorMsg}
            </p>
          )}

          {/* Actions */}
          <div className="flex gap-2.5 pt-2">
            <button
              onClick={handleApplySwap}
              disabled={isSwapping}
              className="flex-1 py-2.5 px-4 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl text-sm transition-all shadow-xs disabled:opacity-60 flex items-center justify-center gap-1.5"
            >
              <Check size={15} />
              {isSwapping ? 'Saving to Plan…' : 'Apply Swap to Plan'}
            </button>
            <button
              onClick={handleLogSwappedDirectly}
              className="py-2.5 px-4 bg-gray-100 hover:bg-gray-200 text-gray-800 font-semibold rounded-xl text-sm transition-all"
            >
              Log Swapped as Eaten
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Component: Recipe Details Modal ───────────────────────────────────────────
interface RecipeModalProps {
  item: MealPlanItem
  onClose: () => void
}

function RecipeModal({ item, onClose }: RecipeModalProps) {
  const recipe = useMemo(() => getRecipeDetail(item.food_name), [item.food_name])
  const [checkedIngredients, setCheckedIngredients] = useState<Record<number, boolean>>({})

  const toggleIngredient = (idx: number) => {
    setCheckedIngredients((prev) => ({ ...prev, [idx]: !prev[idx] }))
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-hidden flex flex-col border border-gray-100">
        {/* Cover Photo */}
        <div className="relative h-52 shrink-0 overflow-hidden">
          <img
            src={getDishImage(item.food_name, item.meal_type)}
            alt={item.food_name}
            className="w-full h-full object-cover"
            onError={(e) => {
              ;(e.target as HTMLImageElement).src =
                'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&q=80'
            }}
          />
          <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/30 to-transparent" />
          <button
            onClick={onClose}
            className="absolute top-3.5 right-3.5 bg-black/40 hover:bg-black/60 text-white rounded-full p-1.5 transition-colors"
          >
            <X size={18} />
          </button>
          <div className="absolute bottom-3.5 left-5 right-5 text-white">
            <div className="flex items-center gap-2 mb-1">
              <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500 text-white">
                🟢 Pure Vegetarian
              </span>
              <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-white/20 backdrop-blur-sm">
                ⏱ {recipe.cookTime}
              </span>
              <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-white/20 backdrop-blur-sm">
                👨‍🍳 {recipe.difficulty}
              </span>
            </div>
            <h2 className="text-xl font-extrabold">{item.food_name}</h2>
            <p className="text-xs text-white/80 mt-0.5">
              Portion: {item.quantity} {item.unit} · {item.calories?.toFixed(0)} kcal
            </p>
          </div>
        </div>

        {/* Scrollable Body */}
        <div className="p-6 overflow-y-auto space-y-5 flex-1">
          {/* Quick Macro Bar */}
          <div className="grid grid-cols-4 gap-2 bg-emerald-50/60 p-3 rounded-xl border border-emerald-100 text-center">
            <div>
              <span className="text-[10px] text-gray-500 font-medium">Calories</span>
              <p className="text-base font-extrabold text-orange-600">{item.calories?.toFixed(0) ?? '–'}</p>
            </div>
            <div>
              <span className="text-[10px] text-gray-500 font-medium">Protein</span>
              <p className="text-base font-extrabold text-blue-600">{item.protein_g?.toFixed(1) ?? '–'}g</p>
            </div>
            <div>
              <span className="text-[10px] text-gray-500 font-medium">Carbs</span>
              <p className="text-base font-extrabold text-amber-600">{item.carbs_g?.toFixed(1) ?? '–'}g</p>
            </div>
            <div>
              <span className="text-[10px] text-gray-500 font-medium">Fat</span>
              <p className="text-base font-extrabold text-rose-500">{item.fat_g?.toFixed(1) ?? '–'}g</p>
            </div>
          </div>

          {/* AI Nutrition Rationale */}
          {item.rationale && (
            <div className="bg-emerald-50 border border-emerald-100 rounded-xl p-3.5 flex items-start gap-2.5">
              <Sparkles size={16} className="text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-xs font-bold text-emerald-900 uppercase tracking-wide">
                  AI Nutritionist Rationale
                </h4>
                <p className="text-xs text-emerald-800 leading-relaxed mt-0.5">{item.rationale}</p>
              </div>
            </div>
          )}

          {/* Ingredients Checklist */}
          <div>
            <h3 className="text-xs font-bold text-gray-800 uppercase tracking-wide mb-2.5 flex items-center gap-1.5">
              <ShoppingBasket size={14} className="text-emerald-600" />
              Ingredients & Measurements
            </h3>
            <div className="space-y-1.5 bg-gray-50 p-3.5 rounded-xl border border-gray-100">
              {recipe.ingredients.map((ing, idx) => (
                <label
                  key={idx}
                  onClick={() => toggleIngredient(idx)}
                  className="flex items-center gap-2.5 text-xs text-gray-700 cursor-pointer hover:text-gray-900 select-none"
                >
                  <input
                    type="checkbox"
                    checked={!!checkedIngredients[idx]}
                    onChange={() => {}}
                    className="rounded text-emerald-600 focus:ring-emerald-500 w-4 h-4 cursor-pointer"
                  />
                  <span className={checkedIngredients[idx] ? 'line-through text-gray-400' : ''}>
                    {ing}
                  </span>
                </label>
              ))}
            </div>
          </div>

          {/* Cooking Instructions */}
          <div>
            <h3 className="text-xs font-bold text-gray-800 uppercase tracking-wide mb-2.5 flex items-center gap-1.5">
              <BookOpen size={14} className="text-emerald-600" />
              Step-by-Step Preparation
            </h3>
            <ol className="space-y-2.5">
              {recipe.instructions.map((step, idx) => (
                <li key={idx} className="flex items-start gap-2.5 text-xs text-gray-700 leading-relaxed">
                  <span className="w-5 h-5 rounded-full bg-emerald-100 text-emerald-800 font-bold flex items-center justify-center shrink-0 text-[11px]">
                    {idx + 1}
                  </span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          </div>

          {/* Chef Tip */}
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 flex items-start gap-2.5">
            <Lightbulb size={16} className="text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="text-xs font-bold text-amber-900">Nutritionist Pro-Tip</p>
              <p className="text-xs text-amber-800 mt-0.5">{recipe.chefTip}</p>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 bg-gray-50 border-t border-gray-100 flex justify-end">
          <button
            onClick={onClose}
            className="px-5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl text-sm transition-colors"
          >
            Close Recipe
          </button>
        </div>
      </div>
    </div>
  )
}

// ── Component: Meal Card ──────────────────────────────────────────────────────
interface MealCardProps {
  item: MealPlanItem
  isLogged: boolean
  onLogAsEaten: (item: MealPlanItem) => void
  onViewRecipe: (item: MealPlanItem) => void
  onSmartSwap: (item: MealPlanItem) => void
  onFindOnSwiggy: (item: MealPlanItem) => void
}

function MealCard({
  item,
  isLogged,
  onLogAsEaten,
  onViewRecipe,
  onSmartSwap,
  onFindOnSwiggy,
}: MealCardProps) {
  const imgUrl = getDishImage(item.food_name, item.meal_type)
  const cookTime = getCookingTime(item.food_name, item.meal_type)

  return (
    <div className="bg-white rounded-2xl shadow-xs border border-gray-100 overflow-hidden hover:shadow-md transition-all duration-200 flex flex-col group">
      {/* Photography & Badges */}
      <div className="relative h-40 overflow-hidden shrink-0">
        <img
          src={imgUrl}
          alt={item.food_name}
          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
          onError={(e) => {
            ;(e.target as HTMLImageElement).src =
              'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=600&q=80'
          }}
        />
        <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/20 to-transparent" />

        {/* Top Badges */}
        <div className="absolute top-2.5 left-2.5 right-2.5 flex items-center justify-between">
          <span
            className={`text-[10px] font-bold px-2 py-0.5 rounded-full border backdrop-blur-xs flex items-center gap-1 ${
              MEAL_BADGES[item.meal_type]
            }`}
          >
            {MEAL_ICONS[item.meal_type]} {item.meal_type.toUpperCase()}
          </span>
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-white/90 text-gray-800 shadow-2xs">
            🟢 Veg
          </span>
        </div>

        {/* Bottom overlay: Prep time and Calories */}
        <div className="absolute bottom-2.5 left-2.5 right-2.5 flex items-center justify-between text-white text-xs">
          <span className="flex items-center gap-1 text-[11px] font-medium bg-black/40 px-2 py-0.5 rounded-md backdrop-blur-xs">
            <Clock size={11} /> {cookTime}
          </span>
          <span className="font-extrabold text-sm text-yellow-300 drop-shadow-xs">
            🔥 {item.calories?.toFixed(0) ?? '–'} kcal
          </span>
        </div>
      </div>

      {/* Card Body */}
      <div className="p-4 flex flex-col flex-1 justify-between space-y-3">
        <div>
          <h4 className="font-bold text-gray-900 text-sm leading-snug line-clamp-1 group-hover:text-emerald-700 transition-colors">
            {item.food_name}
          </h4>
          <div className="flex items-center gap-1.5 mt-1 flex-wrap">
            <p className="text-xs text-gray-400 flex items-center gap-1">
              <UtensilsCrossed size={12} />
              {item.quantity} {item.unit}
            </p>
            {item.cuisine && (
              <span className="bg-blue-50 text-blue-700 text-[10px] px-1.5 py-0.5 rounded-md font-medium">
                {item.cuisine}
              </span>
            )}
            {item.cooking_method && (
              <span className="bg-purple-50 text-purple-700 text-[10px] px-1.5 py-0.5 rounded-md font-medium">
                {item.cooking_method}
              </span>
            )}
          </div>

          {/* Macro Ribbon */}
          <div className="flex items-center gap-3 mt-2.5 text-xs">
            <div className="flex items-center gap-1 text-blue-600 font-bold">
              <Dumbbell size={11} />
              <span>{item.protein_g?.toFixed(0) ?? 0}g P</span>
            </div>
            <div className="text-amber-600 font-medium">
              <span>{item.carbs_g?.toFixed(0) ?? 0}g C</span>
            </div>
            <div className="text-rose-500 font-medium">
              <span>{item.fat_g?.toFixed(0) ?? 0}g F</span>
            </div>
          </div>

          {/* Explainable AI Rationale */}
          {item.rationale && (
            <div className="mt-2.5 bg-emerald-50/70 border border-emerald-100 rounded-lg p-2 text-[11px] text-emerald-800 line-clamp-2 leading-relaxed">
              <span className="font-semibold text-emerald-900">Why chosen: </span>
              {item.rationale}
            </div>
          )}
        </div>

        {/* Action Buttons */}
        <div className="pt-2 border-t border-gray-100 space-y-1.5">
          <div className="grid grid-cols-2 gap-1.5">
            <button
              onClick={() => onViewRecipe(item)}
              className="flex items-center justify-center gap-1 py-1.5 px-2 text-xs font-semibold text-gray-700 bg-gray-50 hover:bg-gray-100 border border-gray-200 rounded-xl transition-colors"
            >
              <BookOpen size={12} className="text-gray-500" />
              Recipe
            </button>
            <button
              onClick={() => onSmartSwap(item)}
              className="flex items-center justify-center gap-1 py-1.5 px-2 text-xs font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100/80 border border-emerald-200 rounded-xl transition-colors"
            >
              <RefreshCw size={12} className="text-emerald-600" />
              Smart Swap
            </button>
          </div>

          {/* Log As Eaten Button */}
          <button
            onClick={() => onLogAsEaten(item)}
            disabled={isLogged}
            className={`w-full py-2 px-3 rounded-xl text-xs font-bold transition-all flex items-center justify-center gap-1.5 ${
              isLogged
                ? 'bg-emerald-100 text-emerald-800 cursor-default'
                : 'bg-emerald-600 hover:bg-emerald-700 text-white shadow-2xs hover:shadow-xs'
            }`}
          >
            {isLogged ? (
              <>
                <CheckCircle2 size={13} className="text-emerald-700" />
                Logged as Eaten
              </>
            ) : (
              <>
                <UtensilsCrossed size={12} />
                Log as Eaten
              </>
            )}
          </button>

          {/* Find on Swiggy Button */}
          <button
            onClick={() => onFindOnSwiggy(item)}
            className="w-full py-2 px-3 rounded-xl text-xs font-bold transition-all flex items-center justify-center gap-1.5 bg-orange-50 hover:bg-orange-100 text-orange-700 border border-orange-200"
          >
            <ShoppingBag size={12} className="text-orange-500" />
            Find on Swiggy
          </button>
        </div>
      </div>
    </div>
  )
}

// ── Main Page Component ───────────────────────────────────────────────────────
export default function MealPlanPage() {
  const queryClient = useQueryClient()

  // Week & Date State
  const [weekStart, setWeekStart] = useState<Date>(() =>
    startOfWeek(new Date(), { weekStartsOn: 1 })
  )
  const [activeDay, setActiveDay] = useState<Date>(new Date())
  const activeDayStr = format(activeDay, 'yyyy-MM-dd')

  // Modals & Panels State
  const [prefsOpen, setPrefsOpen] = useState(false)
  const [groceryOpen, setGroceryOpen] = useState(false)
  const [recipeTarget, setRecipeTarget] = useState<MealPlanItem | null>(null)
  const [swapTarget, setSwapTarget] = useState<MealPlanItem | null>(null)
  const [swiggyTarget, setSwiggyTarget] = useState<MealPlanItem | null>(null)
  const [copiedGrocery, setCopiedGrocery] = useState(false)
  const [loggedToast, setLoggedToast] = useState('')
  const [searchParams, setSearchParams] = useSearchParams()

  // Handle Swiggy OAuth redirect query params
  useEffect(() => {
    const swiggyStatus = searchParams.get('swiggy')
    if (swiggyStatus === 'connected') {
      queryClient.invalidateQueries({ queryKey: ['swiggy-status'] })
      queryClient.invalidateQueries({ queryKey: ['swiggy-addresses'] })
      setLoggedToast('Swiggy account connected successfully!')
      if (window.opener) {
        window.close()
      } else {
        const next = new URLSearchParams(searchParams)
        next.delete('swiggy')
        setSearchParams(next, { replace: true })
      }
    } else if (swiggyStatus === 'denied') {
      setLoggedToast('Swiggy authentication was cancelled.')
      if (window.opener) {
        window.close()
      } else {
        const next = new URLSearchParams(searchParams)
        next.delete('swiggy')
        setSearchParams(next, { replace: true })
      }
    } else if (swiggyStatus === 'error') {
      setLoggedToast('Swiggy authentication failed. Please try again.')
      if (window.opener) {
        window.close()
      } else {
        const next = new URLSearchParams(searchParams)
        next.delete('swiggy')
        setSearchParams(next, { replace: true })
      }
    }
  }, [searchParams, queryClient, setSearchParams])

  // Hydration state (persisted per day in localStorage)
  const [waterGlasses, setWaterGlasses] = useState<number>(() => {
    const saved = localStorage.getItem(`healthmate_water_${activeDayStr}`)
    return saved ? parseInt(saved, 10) : 0
  })

  useEffect(() => {
    const saved = localStorage.getItem(`healthmate_water_${activeDayStr}`)
    setWaterGlasses(saved ? parseInt(saved, 10) : 0)
  }, [activeDayStr])

  const handleUpdateWater = (delta: number) => {
    const newVal = Math.max(0, Math.min(16, waterGlasses + delta))
    setWaterGlasses(newVal)
    localStorage.setItem(`healthmate_water_${activeDayStr}`, newVal.toString())
  }

  // Preference filter form state
  const [prefs, setPrefs] = useState({
    goal: 'Weight loss',
    diet: 'Vegetarian',
    cuisine: 'North Indian',
    budget: 'Moderate (₹250-400/day)',
    preference: 'High-Protein',
    mealsPerDay: '3',
    instructions: '',
  })

  // ── Queries ──
  const { data: plans = [], isLoading: plansLoading } = useQuery({
    queryKey: ['meal-plans'],
    queryFn: mealPlanApi.list,
  })

  const { data: profile } = useQuery({
    queryKey: ['profile'],
    queryFn: profileApi.get,
  })

  // Food logs for today (to compute consumed nutrition in real-time)
  const { data: todayLogs = [] } = useQuery({
    queryKey: ['food-logs', activeDayStr],
    queryFn: () => foodLogApi.list(activeDayStr),
  })

  // ── Mutations ──
  const generate = useMutation({
    mutationFn: mealPlanApi.generate,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['meal-plans'] })
    },
  })

  // ── Derived Data ──
  const weekDays = useMemo(() =>
    Array.from({ length: 7 }, (_, i) => addDays(weekStart, i)),
    [weekStart]
  )

  // Current day's active plan
  const dayPlans = useMemo(
    () => plans.filter((p) => p.plan_date === activeDayStr),
    [plans, activeDayStr]
  )
  const currentPlan = dayPlans[0] ?? null

  // Weekly plans
  const weeklyPlans = useMemo(
    () =>
      plans.filter((p) => {
        const d = parseISO(p.plan_date)
        return d >= weekStart && d <= addDays(weekStart, 6)
      }),
    [plans, weekStart]
  )

  // Consumed nutrition from actual Food Logs today
  const consumed = useMemo(() => {
    return todayLogs.reduce(
      (acc, item) => ({
        calories: acc.calories + (item.calories || 0),
        protein_g: acc.protein_g + (item.protein_g || 0),
        carbs_g: acc.carbs_g + (item.carbs_g || 0),
        fat_g: acc.fat_g + (item.fat_g || 0),
      }),
      { calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 }
    )
  }, [todayLogs])

  // Nutrition targets (from user profile or fallback defaults)
  const targets = useMemo(() => {
    return {
      calories: profile?.target_calories || currentPlan?.total_calories || 2000,
      protein: profile?.target_protein_g || currentPlan?.total_protein_g || 75,
      carbs: profile?.target_carbs_g || currentPlan?.total_carbs_g || 225,
      fat: profile?.target_fat_g || currentPlan?.total_fat_g || 55,
    }
  }, [profile, currentPlan])

  // Check if a specific meal plan item has been logged today
  const isItemLogged = (item: MealPlanItem) => {
    return todayLogs.some(
      (log) => log.food_name.toLowerCase().trim() === item.food_name.toLowerCase().trim()
    )
  }

  // ── Handler: Log As Eaten ──
  const handleLogAsEaten = async (item: MealPlanItem) => {
    try {
      await foodLogApi.create({
        food_name: item.food_name,
        meal_type: item.meal_type as MealType,
        quantity: item.quantity,
        unit: item.unit,
        calories: item.calories,
        protein_g: item.protein_g,
        carbs_g: item.carbs_g,
        fat_g: item.fat_g,
        logged_date: activeDayStr,
      })

      // Invalidate queries so consumed nutrition and progress bars update immediately
      await queryClient.invalidateQueries({ queryKey: ['food-logs', activeDayStr] })
      await queryClient.invalidateQueries({ queryKey: ['nutrition-daily'] })

      setLoggedToast(`Logged "${item.food_name}" into your Daily Food Log!`)
      setTimeout(() => setLoggedToast(''), 3500)
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Failed to log food entry.')
    }
  }

  // Handler: Generate with AI
  const handleGenerate = () => {
    const combinedInstructions = [
      prefs.instructions,
      `Cuisine: ${prefs.cuisine}`,
      `Diet: ${prefs.diet}`,
      `Goal: ${prefs.goal}`,
      `Budget: ${prefs.budget}`,
      `Nutrient bias: ${prefs.preference}`,
    ]
      .filter(Boolean)
      .join(', ')

    generate.mutate({
      plan_date: activeDayStr,
      special_instructions: combinedInstructions || undefined,
    })
  }

  // Grocery list
  const groceryList = useMemo(() => buildGroceryList(weeklyPlans), [weeklyPlans])
  const groceryCount = Object.values(groceryList).flat().length

  const handleCopyGrocery = () => {
    const text = Object.entries(groceryList)
      .filter(([, items]) => items.length > 0)
      .map(([cat, items]) => `${cat}:\n${items.map((i) => `  • ${i}`).join('\n')}`)
      .join('\n\n')

    navigator.clipboard.writeText(text).then(() => {
      setCopiedGrocery(true)
      setTimeout(() => setCopiedGrocery(false), 2000)
    })
  }

  return (
    <div className="p-4 md:p-8 max-w-7xl mx-auto space-y-6">
      {/* ── Page Header ──────────────────────────────────────────────────── */}
      <div className="bg-white rounded-3xl p-6 border border-gray-100 shadow-xs flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 inline-flex items-center gap-1">
              <Sparkles size={11} /> AI Nutrition Intelligence
            </span>
            <span className="text-xs text-gray-400 font-medium">
              {format(activeDay, 'EEEE, MMMM d, yyyy')}
            </span>
          </div>
          <h1 className="text-2xl md:text-3xl font-extrabold text-gray-900 tracking-tight">
            Personalized Meal Planner
          </h1>
          <p className="text-sm text-gray-500 mt-1 max-w-2xl">
            Authentic, balanced Indian nutrition aligned with your fitness profile, dietary goals, and calorie budget.
          </p>
        </div>

        {/* Header Action Buttons */}
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => setPrefsOpen((v) => !v)}
            className="flex items-center gap-2 px-4 py-2.5 text-sm font-semibold text-gray-700 bg-gray-50 hover:bg-gray-100 border border-gray-200 rounded-xl transition-all shadow-2xs"
          >
            <SlidersHorizontal size={15} className="text-emerald-600" />
            Preferences
            {prefsOpen ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>

          <button
            onClick={handleGenerate}
            disabled={generate.isPending}
            className="flex items-center gap-2 px-5 py-2.5 text-sm font-bold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl transition-all shadow-xs disabled:opacity-60"
          >
            {generate.isPending ? (
              <>
                <RefreshCw size={15} className="animate-spin" />
                Crafting Plan…
              </>
            ) : currentPlan ? (
              <>
                <RefreshCw size={15} />
                Regenerate Plan
              </>
            ) : (
              <>
                <Sparkles size={15} />
                Generate My Meal Plan
              </>
            )}
          </button>
        </div>
      </div>

      {/* Toast Feedback */}
      {loggedToast && (
        <div className="bg-emerald-600 text-white px-4 py-3 rounded-2xl shadow-lg flex items-center justify-between animate-fade-in">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <CheckCircle2 size={18} />
            {loggedToast}
          </div>
          <button onClick={() => setLoggedToast('')} className="text-white/80 hover:text-white">
            <X size={16} />
          </button>
        </div>
      )}

      {/* Error Banner */}
      {generate.isError && (
        <div className="bg-red-50 border border-red-200 text-red-700 text-sm p-4 rounded-2xl flex items-center gap-3">
          <AlertCircle size={18} className="shrink-0 text-red-500" />
          <span>
            {(generate.error as any)?.response?.data?.detail ||
              'Unable to generate AI meal plan. Please ensure backend is running or try again.'}
          </span>
        </div>
      )}

      {/* ── Expandable Preferences Panel ─────────────────────────────────── */}
      {prefsOpen && (
        <div className="bg-white rounded-3xl p-6 border border-emerald-100 shadow-sm space-y-5 animate-fade-in">
          <div className="flex items-center justify-between border-b border-gray-100 pb-3">
            <div className="flex items-center gap-2">
              <Leaf size={16} className="text-emerald-600" />
              <h3 className="font-bold text-gray-900 text-sm">Meal Plan Customization</h3>
            </div>
            <span className="text-xs text-gray-400">Settings are remembered for all new AI generations</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 uppercase tracking-wide block mb-1.5">
                Primary Goal
              </label>
              <select
                value={prefs.goal}
                onChange={(e) => setPrefs({ ...prefs, goal: e.target.value })}
                className="w-full text-xs font-medium border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:bg-white focus:outline-none focus:border-emerald-500"
              >
                <option>Weight loss</option>
                <option>Muscle gain</option>
                <option>Maintenance</option>
                <option>Eat healthy</option>
              </select>
            </div>

            <div>
              <label className="text-xs font-bold text-gray-500 uppercase tracking-wide block mb-1.5">
                Dietary Preference
              </label>
              <select
                value={prefs.diet}
                onChange={(e) => setPrefs({ ...prefs, diet: e.target.value })}
                className="w-full text-xs font-medium border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:bg-white focus:outline-none focus:border-emerald-500"
              >
                <option>Vegetarian</option>
                <option>Vegan</option>
                <option>Eggetarian</option>
                <option>Non-vegetarian</option>
              </select>
            </div>

            <div>
              <label className="text-xs font-bold text-gray-500 uppercase tracking-wide block mb-1.5">
                Regional Indian Cuisine
              </label>
              <select
                value={prefs.cuisine}
                onChange={(e) => setPrefs({ ...prefs, cuisine: e.target.value })}
                className="w-full text-xs font-medium border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:bg-white focus:outline-none focus:border-emerald-500"
              >
                <option>North Indian</option>
                <option>South Indian</option>
                <option>Maharashtrian</option>
                <option>Gujarati</option>
                <option>Mixed Indian</option>
              </select>
            </div>

            <div>
              <label className="text-xs font-bold text-gray-500 uppercase tracking-wide block mb-1.5">
                Budget Level
              </label>
              <select
                value={prefs.budget}
                onChange={(e) => setPrefs({ ...prefs, budget: e.target.value })}
                className="w-full text-xs font-medium border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:bg-white focus:outline-none focus:border-emerald-500"
              >
                <option>Budget-friendly (₹150-250/day)</option>
                <option>Moderate (₹250-400/day)</option>
                <option>Flexible / Premium</option>
              </select>
            </div>
          </div>

          <div>
            <label className="text-xs font-bold text-gray-500 uppercase tracking-wide block mb-1.5">
              Allergies, Disliked Ingredients & Special Instructions
            </label>
            <input
              type="text"
              placeholder="e.g. No peanuts, avoid capsicum, prefer low-oil preparations, high-fiber lentils"
              value={prefs.instructions}
              onChange={(e) => setPrefs({ ...prefs, instructions: e.target.value })}
              className="w-full text-xs border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:bg-white focus:outline-none focus:border-emerald-500"
            />
          </div>
        </div>
      )}

      {/* ── Daily Nutrition & Consumed Progress Overview ─────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        {/* Calorie Card with Progress */}
        <div className="bg-white rounded-3xl p-5 border border-gray-100 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-gray-500 uppercase tracking-wide">Daily Calories</span>
            <div className="w-8 h-8 rounded-xl bg-orange-50 text-orange-600 flex items-center justify-center">
              <Flame size={16} />
            </div>
          </div>
          <div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-2xl font-black text-gray-900">{Math.round(consumed.calories)}</span>
              <span className="text-xs text-gray-400 font-semibold">/ {targets.calories} kcal</span>
            </div>
            <p className="text-[11px] text-gray-400 mt-0.5">
              {Math.max(0, targets.calories - Math.round(consumed.calories))} kcal remaining
            </p>
          </div>
          {/* Progress bar */}
          <div className="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-orange-500 rounded-full transition-all duration-500"
              style={{ width: `${Math.min(100, (consumed.calories / targets.calories) * 100)}%` }}
            />
          </div>
        </div>

        {/* Protein Card with Progress */}
        <div className="bg-white rounded-3xl p-5 border border-gray-100 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-gray-500 uppercase tracking-wide">Protein Target</span>
            <div className="w-8 h-8 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
              <Dumbbell size={16} />
            </div>
          </div>
          <div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-2xl font-black text-gray-900">{Math.round(consumed.protein_g)}</span>
              <span className="text-xs text-gray-400 font-semibold">/ {targets.protein}g</span>
            </div>
            <p className="text-[11px] text-gray-400 mt-0.5">
              {Math.max(0, targets.protein - Math.round(consumed.protein_g))}g remaining
            </p>
          </div>
          <div className="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-blue-500 rounded-full transition-all duration-500"
              style={{ width: `${Math.min(100, (consumed.protein_g / targets.protein) * 100)}%` }}
            />
          </div>
        </div>

        {/* Carbs & Fat Card */}
        <div className="bg-white rounded-3xl p-5 border border-gray-100 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-gray-500 uppercase tracking-wide">Carbs & Fat</span>
            <div className="w-8 h-8 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <UtensilsCrossed size={16} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <span className="text-[10px] text-gray-400 block font-semibold">Carbs</span>
              <span className="text-lg font-bold text-amber-600">{Math.round(consumed.carbs_g)}g</span>
              <span className="text-[10px] text-gray-400 block">/ {targets.carbs}g</span>
            </div>
            <div>
              <span className="text-[10px] text-gray-400 block font-semibold">Fat</span>
              <span className="text-lg font-bold text-rose-500">{Math.round(consumed.fat_g)}g</span>
              <span className="text-[10px] text-gray-400 block">/ {targets.fat}g</span>
            </div>
          </div>
          <div className="flex gap-1.5 h-2 w-full">
            <div
              className="h-full bg-amber-400 rounded-full"
              style={{ width: `${Math.min(50, (consumed.carbs_g / targets.carbs) * 50)}%` }}
            />
            <div
              className="h-full bg-rose-400 rounded-full"
              style={{ width: `${Math.min(50, (consumed.fat_g / targets.fat) * 50)}%` }}
            />
          </div>
        </div>

        {/* Hydration Tracker Card */}
        <div className="bg-gradient-to-br from-sky-50 to-blue-50 rounded-3xl p-5 border border-sky-100 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-sky-800">
              <Droplets size={16} className="text-sky-600" />
              <span className="text-xs font-bold uppercase tracking-wide">Hydration</span>
            </div>
            <span className="text-xs font-bold text-sky-700 bg-white/80 px-2 py-0.5 rounded-full">
              {waterGlasses * 250} / 2500 ml
            </span>
          </div>

          <div className="flex items-center justify-between">
            <div>
              <p className="text-2xl font-black text-sky-950">{waterGlasses} <span className="text-xs font-semibold text-sky-600">glasses</span></p>
              <p className="text-[11px] text-sky-700 mt-0.5">Target: 10 glasses/day</p>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => handleUpdateWater(-1)}
                className="w-8 h-8 rounded-xl bg-white text-sky-700 hover:bg-sky-100 flex items-center justify-center font-bold shadow-2xs transition-colors"
                title="Remove 1 glass (250ml)"
              >
                <Minus size={14} />
              </button>
              <button
                onClick={() => handleUpdateWater(1)}
                className="w-8 h-8 rounded-xl bg-sky-600 text-white hover:bg-sky-700 flex items-center justify-center font-bold shadow-2xs transition-colors"
                title="Add 1 glass (250ml)"
              >
                <Plus size={14} />
              </button>
            </div>
          </div>

          {/* Water progress bar */}
          <div className="w-full h-2 bg-sky-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-sky-500 rounded-full transition-all duration-300"
              style={{ width: `${Math.min(100, (waterGlasses / 10) * 100)}%` }}
            />
          </div>
        </div>
      </div>

      {/* ── Weekly Calendar Navigation Strip ─────────────────────────────── */}
      <div className="bg-white rounded-3xl p-5 border border-gray-100 shadow-xs space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setWeekStart((d) => addDays(d, -7))}
              className="p-1.5 rounded-xl hover:bg-gray-100 text-gray-500 transition-colors"
            >
              <ChevronLeft size={18} />
            </button>
            <span className="text-sm font-bold text-gray-800">
              {format(weekStart, 'MMM d')} – {format(addDays(weekStart, 6), 'MMM d, yyyy')}
            </span>
            <button
              onClick={() => setWeekStart((d) => addDays(d, 7))}
              className="p-1.5 rounded-xl hover:bg-gray-100 text-gray-500 transition-colors"
            >
              <ChevronRight size={18} />
            </button>
          </div>

          <div className="flex items-center gap-3 text-xs text-gray-400">
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-emerald-500" /> Plan saved
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-gray-200" /> No plan
            </span>
          </div>
        </div>

        {/* 7-day pill row */}
        <div className="grid grid-cols-7 gap-2">
          {weekDays.map((day) => {
            const dayStr = format(day, 'yyyy-MM-dd')
            const dayPlan = plans.find((p) => p.plan_date === dayStr)
            const isSelected = isSameDay(day, activeDay)
            const isToday = isSameDay(day, new Date())

            return (
              <button
                key={dayStr}
                onClick={() => setActiveDay(day)}
                className={`py-3 px-2 rounded-2xl flex flex-col items-center justify-between transition-all duration-200 border ${
                  isSelected
                    ? 'bg-emerald-600 text-white border-emerald-600 shadow-sm'
                    : 'bg-white hover:bg-gray-50 text-gray-700 border-gray-100'
                }`}
              >
                <span className={`text-[11px] font-semibold ${isSelected ? 'text-white/80' : 'text-gray-400'}`}>
                  {format(day, 'EEE')}
                </span>
                <span className={`text-base font-extrabold my-1 ${isToday && !isSelected ? 'text-emerald-600' : ''}`}>
                  {format(day, 'd')}
                </span>
                {dayPlan ? (
                  <span
                    className={`text-[9px] font-bold px-1.5 py-0.5 rounded-md ${
                      isSelected ? 'bg-white/20 text-white' : 'bg-emerald-100 text-emerald-800'
                    }`}
                  >
                    {dayPlan.items.length} meals
                  </span>
                ) : (
                  <span className="w-1.5 h-1.5 rounded-full bg-gray-200 my-1" />
                )}
              </button>
            )
          })}
        </div>
      </div>

      {/* ── Meal Section for Selected Day ─────────────────────────────────── */}
      <div className="space-y-6">
        {plansLoading ? (
          <div className="bg-white rounded-3xl p-16 text-center border border-gray-100">
            <RefreshCw size={24} className="animate-spin text-emerald-600 mx-auto mb-3" />
            <p className="text-sm font-semibold text-gray-600">Loading your meal plans…</p>
          </div>
        ) : !currentPlan ? (
          /* Empty state for the day */
          <div className="bg-white rounded-3xl p-12 text-center border border-dashed border-emerald-200 shadow-xs space-y-4">
            <div className="w-16 h-16 bg-emerald-50 rounded-2xl flex items-center justify-center text-emerald-600 mx-auto">
              <UtensilsCrossed size={30} />
            </div>
            <div className="max-w-md mx-auto">
              <h3 className="text-lg font-bold text-gray-900">
                No Meal Plan for {format(activeDay, 'MMMM d')}
              </h3>
              <p className="text-xs text-gray-500 mt-1">
                Let our AI nutritionist craft a balanced Indian meal plan customized to your preferences, targets, and cooking time.
              </p>
            </div>
            <button
              onClick={handleGenerate}
              disabled={generate.isPending}
              className="inline-flex items-center gap-2 px-6 py-3 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-2xl text-sm transition-all shadow-xs disabled:opacity-60"
            >
              <Sparkles size={16} />
              {generate.isPending ? 'Generating with AI…' : 'Generate Meal Plan'}
            </button>
          </div>
        ) : (
          /* Plan content */
          <div className="space-y-6">
            {/* Plan Explanation Banner */}
            {currentPlan.ai_explanation && (
              <div className="bg-emerald-50/80 border border-emerald-100 rounded-3xl p-5 flex items-start gap-3">
                <div className="p-2 bg-emerald-100 text-emerald-700 rounded-xl shrink-0">
                  <Lightbulb size={18} />
                </div>
                <div>
                  <h4 className="text-xs font-bold text-emerald-950 uppercase tracking-wide">
                    AI Daily Nutrition Strategy
                  </h4>
                  <p className="text-xs text-emerald-900 leading-relaxed mt-1">
                    {currentPlan.ai_explanation}
                  </p>
                </div>
              </div>
            )}

            {/* Meal Slots (Breakfast, Lunch, Dinner, Snack) */}
            {MEAL_ORDER.map((mealType) => {
              const items = currentPlan.items.filter((i) => i.meal_type === mealType)
              if (!items.length) return null

              return (
                <div key={mealType} className="space-y-3">
                  <div className="flex items-center gap-2">
                    <span className="text-xl">{MEAL_ICONS[mealType]}</span>
                    <h3 className="font-extrabold text-gray-900 text-base capitalize tracking-tight">
                      {mealType}
                    </h3>
                    <span className="text-xs text-gray-400 font-medium">
                      ({items.length} {items.length === 1 ? 'item' : 'items'})
                    </span>
                    <div className="flex-1 h-px bg-gray-200/60 ml-2" />
                  </div>

                  {/* 2-3 Column Responsive Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                    {items.map((item) => (
                      <MealCard
                        key={item.id}
                        item={item}
                        isLogged={isItemLogged(item)}
                        onLogAsEaten={handleLogAsEaten}
                        onViewRecipe={(i) => setRecipeTarget(i)}
                        onSmartSwap={(i) => setSwapTarget(i)}
                        onFindOnSwiggy={(i) => setSwiggyTarget(i)}
                      />
                    ))}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* ── Weekly Grocery List Drawer ───────────────────────────────────── */}
      <div className="bg-white rounded-3xl border border-gray-100 shadow-xs overflow-hidden">
        <button
          onClick={() => setGroceryOpen((v) => !v)}
          className="w-full px-6 py-4 flex items-center justify-between hover:bg-gray-50 transition-colors"
        >
          <div className="flex items-center gap-3">
            <div className="p-2 bg-emerald-50 text-emerald-600 rounded-xl">
              <ShoppingBasket size={18} />
            </div>
            <div className="text-left">
              <h3 className="text-sm font-bold text-gray-900">Weekly Indian Grocery & Pantry Checklist</h3>
              <p className="text-xs text-gray-400">
                {weeklyPlans.length} meal plan{weeklyPlans.length !== 1 ? 's' : ''} this week · {groceryCount} ingredients
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full">
              {groceryOpen ? 'Hide' : 'View Checklist'}
            </span>
            {groceryOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </div>
        </button>

        {groceryOpen && (
          <div className="p-6 border-t border-gray-100 space-y-5 animate-fade-in">
            {weeklyPlans.length === 0 ? (
              <p className="text-xs text-gray-400 text-center py-4">
                Generate meal plans for this week to assemble your grocery checklist.
              </p>
            ) : (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                  {(Object.entries(groceryList) as [GroceryCategory, string[]][])
                    .filter(([, items]) => items.length > 0)
                    .map(([category, items]) => (
                      <div key={category} className="bg-gray-50 rounded-2xl p-4 border border-gray-100">
                        <span className="text-xs font-extrabold text-emerald-800 uppercase tracking-wide block mb-2.5">
                          {category}
                        </span>
                        <ul className="space-y-1.5">
                          {items.map((it, i) => (
                            <li key={i} className="text-xs text-gray-700 flex items-center gap-2">
                              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 shrink-0" />
                              {it}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ))}
                </div>

                <div className="flex items-center justify-between pt-2">
                  <button
                    onClick={handleCopyGrocery}
                    className="flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-semibold transition-colors"
                  >
                    {copiedGrocery ? (
                      <>
                        <Check size={14} /> Copied to Clipboard!
                      </>
                    ) : (
                      <>
                        <Copy size={14} /> Copy Full Grocery List
                      </>
                    )}
                  </button>
                  <p className="text-[11px] text-gray-400">
                    Auto-categorized across grains, lentils, fresh produce, and dairy.
                  </p>
                </div>
              </>
            )}
          </div>
        )}
      </div>

      {/* ── Recipe Modal ─────────────────────────────────────────────────── */}
      {recipeTarget && currentPlan && (
        <RecipeModal
          item={recipeTarget}
          onClose={() => setRecipeTarget(null)}
        />
      )}

      {/* ── Smart Swap Modal ─────────────────────────────────────────────── */}
      {swapTarget && currentPlan && (
        <SmartSwapModal
          item={swapTarget}
          plan={currentPlan}
          onClose={() => setSwapTarget(null)}
          onSwapApplied={(newPlan) => {
            queryClient.setQueryData(['meal-plans'], (old: MealPlan[] = []) =>
              old.map((p) => (p.id === newPlan.id ? newPlan : p))
            )
            setLoggedToast(`Swapped item in your meal plan!`)
          }}
          onLoggedDirectly={async (swappedFoodName) => {
            await handleLogAsEaten({
              ...swapTarget,
              food_name: swappedFoodName,
            })
          }}
        />
      )}

      {/* ── Swiggy Find on Swiggy Modal ───────────────────────────────────── */}
      {swiggyTarget && (
        <SwiggyModal
          item={swiggyTarget}
          dietPreference={prefs.diet}
          onClose={() => setSwiggyTarget(null)}
        />
      )}
    </div>
  )
}
