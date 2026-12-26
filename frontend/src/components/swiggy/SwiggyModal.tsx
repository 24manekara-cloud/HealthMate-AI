/**
 * SwiggyModal – "Find on Swiggy" integration for HealthMate AI meal cards.
 *
 * Flow:
 *  1. Check if user has connected Swiggy (GET /swiggy/status)
 *  2. If not → show "Connect Swiggy" button → open OAuth URL in new tab
 *  3. If connected → fetch addresses (GET /swiggy/addresses)
 *  4. If multiple addresses → show address picker
 *  5. Search restaurants (POST /swiggy/search-restaurants)
 *  6. Show results; "View Menu" triggers POST /swiggy/search-menu
 *  7. All data shown is ONLY what Swiggy actually returns — nothing fabricated.
 */
import { useState, useEffect } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  X,
  ShoppingBag,
  MapPin,
  Star,
  Clock,
  RefreshCw,
  ExternalLink,
  AlertCircle,
  ChevronDown,
  Leaf,
  UtensilsCrossed,
  Info,
  CheckCircle2,
} from 'lucide-react'
import { swiggyApi } from '@/api/services'
import type {
  MealPlanItem,
  SwiggyAddress,
  SwiggyRestaurant,
  SwiggyMenuItem,
} from '@/types'

interface SwiggyModalProps {
  item: MealPlanItem
  dietPreference?: string
  onClose: () => void
}

// ── Helper: extract address ID from various Swiggy address shapes ─────────────
function extractAddressId(addr: SwiggyAddress): string {
  return String(addr.id || addr.addressId || '')
}

function extractAddressLabel(addr: SwiggyAddress): string {
  const tag = (addr.addressTag || addr.addressCategory || addr.label || addr.type || '') as string
  const line = (addr.addressLine || addr.address || addr.line1 || '') as string
  if (tag && line) {
    return `[${tag}] ${line}`
  }
  return line || tag || addr.id || addr.addressId || 'Saved Address'
}

// ── Restaurant Card ───────────────────────────────────────────────────────────
function RestaurantCard({
  restaurant,
  onViewMenu,
  isLoadingMenu,
}: {
  restaurant: SwiggyRestaurant
  onViewMenu: (id: string) => void
  isLoadingMenu: boolean
}) {
  const id = (restaurant.restaurantId || restaurant.id || '') as string
  const name = restaurant.name || 'Restaurant'
  const rating = restaurant.rating ? String(restaurant.rating) : null
  const deliveryTime = restaurant.deliveryTime || null
  const cuisines = restaurant.cuisines?.join(', ') || null
  const isVeg = restaurant.isVeg === true
  const offer = restaurant.offerText || null

  return (
    <div className="bg-white rounded-2xl border border-gray-100 shadow-xs overflow-hidden hover:shadow-sm transition-all">
      {restaurant.imageUrl && (
        <div className="h-28 overflow-hidden">
          <img
            src={restaurant.imageUrl as string}
            alt={name}
            className="w-full h-full object-cover"
            onError={(e) => {
              ;(e.target as HTMLImageElement).style.display = 'none'
            }}
          />
        </div>
      )}
      <div className="p-3 space-y-2">
        <div className="flex items-start justify-between gap-2">
          <h4 className="font-bold text-gray-900 text-sm leading-tight">{name}</h4>
          {isVeg && (
            <span className="shrink-0 px-1.5 py-0.5 text-[10px] font-bold text-green-800 bg-green-50 border border-green-200 rounded-md flex items-center gap-0.5">
              <Leaf size={9} /> VEG
            </span>
          )}
        </div>

        {cuisines && <p className="text-xs text-gray-400">{cuisines}</p>}

        <div className="flex items-center gap-3 text-xs text-gray-500">
          {rating && (
            <span className="flex items-center gap-1 text-amber-600 font-semibold">
              <Star size={11} fill="currentColor" /> {rating}
            </span>
          )}
          {deliveryTime && (
            <span className="flex items-center gap-1">
              <Clock size={11} /> {deliveryTime}
            </span>
          )}
        </div>

        {offer && (
          <p className="text-[11px] text-orange-600 font-medium">{offer}</p>
        )}

        <div className="flex gap-2 pt-1">
          <button
            onClick={() => onViewMenu(id)}
            disabled={isLoadingMenu || !id}
            className="flex-1 py-1.5 text-xs font-bold text-emerald-700 border border-emerald-200 bg-emerald-50 hover:bg-emerald-100 rounded-xl transition-colors disabled:opacity-50 flex items-center justify-center gap-1"
          >
            {isLoadingMenu ? (
              <RefreshCw size={11} className="animate-spin" />
            ) : (
              <UtensilsCrossed size={11} />
            )}
            View Menu
          </button>
          {id && (
            <a
              href={`https://www.swiggy.com/restaurants/${id}`}
              target="_blank"
              rel="noopener noreferrer"
              className="py-1.5 px-3 text-xs font-bold text-gray-600 border border-gray-200 bg-gray-50 hover:bg-gray-100 rounded-xl transition-colors flex items-center gap-1"
            >
              <ExternalLink size={11} /> Order
            </a>
          )}
        </div>
      </div>
    </div>
  )
}

// ── Menu Item Card ────────────────────────────────────────────────────────────
function MenuItemCard({ item }: { item: SwiggyMenuItem }) {
  const name = item.name || 'Item'
  const price = item.price != null ? `₹${item.price}` : null
  const isVeg = item.isVeg === true
  const description = item.description || null
  const category = item.category || null

  return (
    <div className="flex items-start justify-between bg-gray-50 rounded-xl p-3 border border-gray-100">
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-0.5">
          {isVeg !== undefined && (
            <span
              className={`w-3 h-3 rounded-sm border-2 flex items-center justify-center shrink-0 ${
                isVeg ? 'border-green-600' : 'border-red-500'
              }`}
            >
              <span className={`w-1.5 h-1.5 rounded-full ${isVeg ? 'bg-green-600' : 'bg-red-500'}`} />
            </span>
          )}
          <span className="text-xs font-bold text-gray-900 truncate">{name}</span>
        </div>
        {category && <p className="text-[10px] text-gray-400 ml-5">{category}</p>}
        {description && (
          <p className="text-[11px] text-gray-500 mt-0.5 line-clamp-2 ml-5">{description}</p>
        )}
      </div>
      {price && (
        <span className="text-sm font-bold text-gray-800 shrink-0 ml-2">{price}</span>
      )}
    </div>
  )
}

// ── Main Modal ────────────────────────────────────────────────────────────────
export default function SwiggyModal({ item, dietPreference, onClose }: SwiggyModalProps) {
  const [selectedAddressId, setSelectedAddressId] = useState<string>('')
  const [restaurants, setRestaurants] = useState<SwiggyRestaurant[]>([])
  const [menuItems, setMenuItems] = useState<SwiggyMenuItem[]>([])
  const [menuRestaurantId, setMenuRestaurantId] = useState<string>('')
  const [searchError, setSearchError] = useState<string>('')
  const [menuError, setMenuError] = useState<string>('')
  const [oauthPolling, setOauthPolling] = useState(false)

  // ── Status query ──────────────────────────────────────────────────────────
  const {
    data: status,
    isLoading: statusLoading,
    refetch: refetchStatus,
  } = useQuery({
    queryKey: ['swiggy-status'],
    queryFn: swiggyApi.status,
    retry: false,
  })

  // ── Addresses query ───────────────────────────────────────────────────────
  const {
    data: addressData,
    isLoading: addressesLoading,
    isFetching: addressesFetching,
    isError: addressesError,
    error: addressesErrorObj,
    refetch: refetchAddresses,
  } = useQuery({
    queryKey: ['swiggy-addresses'],
    queryFn: swiggyApi.addresses,
    enabled: status?.connected === true,
    retry: false,
  })

  // Auto-select the first address or keep current if valid
  useEffect(() => {
    if (addressData?.addresses?.length) {
      const exists = addressData.addresses.some((a) => extractAddressId(a) === selectedAddressId)
      if (!exists || !selectedAddressId) {
        setSelectedAddressId(extractAddressId(addressData.addresses[0]))
      }
    } else {
      setSelectedAddressId('')
    }
  }, [addressData])

  // Poll for OAuth completion when user is doing Swiggy login in another tab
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

  // ── OAuth start ───────────────────────────────────────────────────────────
  const handleConnect = async () => {
    try {
      const { authorization_url } = await swiggyApi.authStart()
      window.open(authorization_url, '_blank', 'width=600,height=700')
      setOauthPolling(true)
    } catch (err: any) {
      setSearchError(
        err?.response?.data?.detail?.message ||
          'Failed to start Swiggy authentication. Ensure the backend is running.'
      )
    }
  }

  // ── Restaurant search ────────────────────────────────────────────────────
  const searchMutation = useMutation({
    mutationFn: swiggyApi.searchRestaurants,
    onSuccess: (data) => {
      setRestaurants(data.restaurants)
      setMenuItems([])
      setMenuRestaurantId('')
      setSearchError('')
      if (data.restaurants.length === 0) {
        setSearchError(`No restaurants found for "${item.food_name}" near the selected address. Try a different address.`)
      }
    },
    onError: (err: any) => {
      const detail = err?.response?.data?.detail
      const code = detail?.error
      if (code === 'NOT_CONNECTED') {
        refetchStatus()
      }
      setSearchError(detail?.message || String(err?.message || 'Restaurant search failed'))
    },
  })

  const handleSearch = () => {
    if (!selectedAddressId) {
      setSearchError('Please select a delivery address first.')
      return
    }
    setSearchError('')
    setMenuItems([])
    searchMutation.mutate({
      address_id: selectedAddressId,
      meal_name: item.food_name,
      meal_type: item.meal_type,
      vegetarian: dietPreference === 'vegetarian' || dietPreference === 'vegan',
      diet_preference: dietPreference,
    })
  }

  // ── Menu search ──────────────────────────────────────────────────────────
  const menuMutation = useMutation({
    mutationFn: swiggyApi.searchMenu,
    onSuccess: (data) => {
      setMenuItems(data.items)
      setMenuError(
        data.items.length === 0
          ? `No menu items found for "${item.food_name}" at this restaurant.`
          : ''
      )
    },
    onError: (err: any) => {
      setMenuError(err?.response?.data?.detail?.message || 'Menu search failed')
    },
  })

  const handleViewMenu = (restaurantId: string) => {
    setMenuRestaurantId(restaurantId)
    setMenuError('')
    menuMutation.mutate({
      address_id: selectedAddressId,
      restaurant_id: restaurantId,
      meal_name: item.food_name,
    })
  }

  // ── Render ───────────────────────────────────────────────────────────────
  const isVeg = dietPreference?.toLowerCase() !== 'non-vegetarian'
  const activeAddress = addressData?.addresses?.find(
    (addr) => extractAddressId(addr) === selectedAddressId
  )

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4">
      <div className="bg-white rounded-3xl shadow-2xl w-full max-w-2xl max-h-[90vh] flex flex-col overflow-hidden border border-gray-100">

        {/* ── Header ───────────────────────────────────────────────────── */}
        <div className="px-6 py-4 bg-gradient-to-r from-orange-500 to-red-500 text-white flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="p-2 bg-white/20 rounded-xl">
              <ShoppingBag size={18} className="text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold">Find on Swiggy</h2>
              <p className="text-xs text-orange-100 truncate max-w-xs">{item.food_name}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-white/80 hover:text-white hover:bg-white/10 transition-colors"
          >
            <X size={18} />
          </button>
        </div>

        {/* ── Scrollable body ───────────────────────────────────────────── */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">

          {/* Meal Info Strip */}
          <div className="bg-orange-50 border border-orange-100 rounded-2xl px-4 py-3 flex flex-wrap gap-3 text-xs">
            <span className="font-bold text-orange-900">{item.food_name}</span>
            <span className="text-orange-600">•</span>
            <span className="text-orange-700 capitalize">{item.meal_type}</span>
            {item.calories && (
              <>
                <span className="text-orange-600">•</span>
                <span className="text-orange-700">~{item.calories.toFixed(0)} kcal (AI estimate)</span>
              </>
            )}
            {isVeg && (
              <span className="flex items-center gap-1 text-green-700 font-semibold">
                <Leaf size={11} /> Vegetarian
              </span>
            )}
          </div>

          {/* ── Not Connected State ────────────────────────────────────── */}
          {statusLoading && (
            <div className="flex items-center justify-center py-8 text-gray-400 gap-2">
              <RefreshCw size={18} className="animate-spin" />
              <span className="text-sm">Checking Swiggy connection…</span>
            </div>
          )}

          {!statusLoading && !status?.connected && (
            <div className="bg-gray-50 rounded-2xl p-6 text-center space-y-4 border border-dashed border-gray-200">
              <div className="w-14 h-14 bg-orange-100 rounded-2xl flex items-center justify-center mx-auto">
                <ShoppingBag size={26} className="text-orange-500" />
              </div>
              <div>
                <h3 className="font-bold text-gray-900 text-base">Connect Your Swiggy Account</h3>
                <p className="text-xs text-gray-500 mt-1 max-w-sm mx-auto">
                  HealthMate AI uses Swiggy's official OAuth 2.1 login. You will be redirected
                  to Swiggy's own page to log in with your phone number — no passwords are
                  shared with HealthMate.
                </p>
              </div>
              <button
                onClick={handleConnect}
                className="inline-flex items-center gap-2 px-5 py-2.5 bg-orange-500 hover:bg-orange-600 text-white font-bold rounded-xl text-sm transition-colors"
              >
                <ExternalLink size={14} />
                Connect Swiggy Account
              </button>
              {oauthPolling && (
                <p className="text-xs text-gray-400 flex items-center justify-center gap-1">
                  <RefreshCw size={11} className="animate-spin" />
                  Waiting for you to complete login in the other tab…
                </p>
              )}
              {searchError && (
                <p className="text-xs text-red-600 bg-red-50 p-2.5 rounded-lg">{searchError}</p>
              )}
            </div>
          )}

          {/* ── Connected State ────────────────────────────────────────── */}
          {!statusLoading && status?.connected && (
            <>
              {/* Address Picker */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold text-gray-700 uppercase tracking-wide flex items-center gap-1.5">
                    <MapPin size={13} className="text-orange-500" />
                    Delivery Address
                    {addressData?.addresses && addressData.addresses.length > 0 && (
                      <span className="text-[10px] font-semibold bg-orange-100 text-orange-800 px-2 py-0.5 rounded-full">
                        {addressData.addresses.length} saved
                      </span>
                    )}
                  </label>
                  <button
                    type="button"
                    onClick={() => refetchAddresses()}
                    disabled={addressesLoading || addressesFetching}
                    title="Refresh addresses from Swiggy"
                    className="text-[11px] font-semibold text-gray-500 hover:text-orange-600 flex items-center gap-1 transition-colors disabled:opacity-50"
                  >
                    <RefreshCw size={11} className={addressesFetching ? 'animate-spin' : ''} />
                    Refresh Addresses
                  </button>
                </div>

                {/* State 1: Loading */}
                {(addressesLoading || (addressesFetching && !addressData)) && (
                  <div className="flex items-center gap-2 text-xs text-gray-500 bg-gray-50 border border-gray-200 rounded-xl p-3">
                    <RefreshCw size={13} className="animate-spin text-orange-500" />
                    Loading delivery addresses from Swiggy…
                  </div>
                )}

                {/* State 2: Error */}
                {!addressesLoading && addressesError && (
                  <div className="bg-red-50 border border-red-200 rounded-xl p-3 text-xs text-red-700 space-y-2">
                    <div className="flex items-start gap-2">
                      <AlertCircle size={14} className="shrink-0 mt-0.5 text-red-500" />
                      <div className="flex-1">
                        <p className="font-semibold">Failed to load addresses from Swiggy</p>
                        <p className="text-[11px] text-red-600 mt-0.5">
                          {(addressesErrorObj as any)?.response?.data?.detail?.message ||
                            (addressesErrorObj as any)?.message ||
                            'Unable to retrieve Swiggy delivery addresses.'}
                        </p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => refetchAddresses()}
                      className="inline-flex items-center gap-1 text-xs font-bold text-red-700 underline hover:text-red-900"
                    >
                      <RefreshCw size={11} /> Try again
                    </button>
                  </div>
                )}

                {/* State 3: Empty (0 addresses found) */}
                {!addressesLoading && !addressesError && addressData && addressData.addresses.length === 0 && (
                  <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 space-y-3">
                    <div className="flex items-start gap-2 text-xs text-amber-900">
                      <AlertCircle size={15} className="shrink-0 mt-0.5 text-amber-600" />
                      <div>
                        <p className="font-bold text-amber-900">No saved addresses found in your Swiggy account</p>
                        <p className="text-[11px] text-amber-800 mt-1">
                          Swiggy needs at least one saved delivery address with GPS coordinates to find restaurants delivering to you.
                          Please add an address in your Swiggy account, then click Refresh.
                        </p>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <a
                        href="https://www.swiggy.com/my-account/address"
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-orange-500 hover:bg-orange-600 text-white rounded-xl text-xs font-bold transition-colors shadow-xs"
                      >
                        <ExternalLink size={12} />
                        Add Address on Swiggy
                      </a>
                      <button
                        type="button"
                        onClick={() => refetchAddresses()}
                        disabled={addressesFetching}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white border border-amber-300 hover:bg-amber-100 text-amber-900 rounded-xl text-xs font-semibold transition-colors disabled:opacity-50"
                      >
                        <RefreshCw size={12} className={addressesFetching ? 'animate-spin' : ''} />
                        Refresh Addresses
                      </button>
                    </div>
                  </div>
                )}

                {/* State 4: Success (>0 addresses) */}
                {!addressesLoading && !addressesError && addressData && addressData.addresses.length > 0 && (
                  <div className="space-y-2">
                    <div className="relative">
                      <select
                        value={selectedAddressId}
                        onChange={(e) => setSelectedAddressId(e.target.value)}
                        className="w-full text-xs font-medium border border-gray-200 rounded-xl px-3 py-2.5 bg-gray-50 focus:outline-none focus:border-orange-400 focus:bg-white appearance-none pr-8 transition-colors text-gray-800"
                      >
                        {addressData.addresses.map((addr, idx) => {
                          const id = extractAddressId(addr)
                          return (
                            <option key={id || idx} value={id}>
                              {extractAddressLabel(addr)}
                            </option>
                          )
                        })}
                      </select>
                      <ChevronDown
                        size={14}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none"
                      />
                    </div>

                    {activeAddress && (
                      <div className="flex items-start gap-2 bg-emerald-50 border border-emerald-200/80 rounded-xl p-2.5 text-xs text-emerald-900">
                        <CheckCircle2 size={13} className="text-emerald-600 shrink-0 mt-0.5" />
                        <div className="min-w-0 flex-1">
                          <span className="font-bold text-[10px] uppercase tracking-wide text-emerald-800 bg-emerald-100 px-1.5 py-0.5 rounded mr-1.5">
                            {activeAddress.addressTag || activeAddress.addressCategory || 'Selected'}
                          </span>
                          <span className="text-gray-700 font-medium">
                            {activeAddress.addressLine || activeAddress.address || activeAddress.line1 || 'Saved Address'}
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Search Button */}
              <button
                onClick={handleSearch}
                disabled={searchMutation.isPending || !selectedAddressId}
                className="w-full py-3 bg-orange-500 hover:bg-orange-600 text-white font-bold rounded-xl text-sm transition-colors disabled:opacity-60 flex items-center justify-center gap-2"
              >
                {searchMutation.isPending ? (
                  <>
                    <RefreshCw size={15} className="animate-spin" />
                    Searching Swiggy…
                  </>
                ) : (
                  <>
                    <ShoppingBag size={15} />
                    Find &quot;{item.food_name}&quot; Near Me
                  </>
                )}
              </button>

              {/* Error Messages */}
              {searchError && (
                <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-xl p-3 text-xs text-red-700">
                  <AlertCircle size={14} className="shrink-0 mt-0.5" />
                  <span>{searchError}</span>
                </div>
              )}

              {/* Restaurant Results */}
              {restaurants.length > 0 && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-gray-800">
                      {restaurants.length} Restaurant{restaurants.length !== 1 ? 's' : ''} Found
                    </h3>
                    <span className="text-xs text-gray-400">Click "View Menu" to find the exact item</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {restaurants.map((r, idx) => {
                      const rid = (r.restaurantId || r.id || '') as string
                      return (
                        <RestaurantCard
                          key={rid || idx}
                          restaurant={r}
                          onViewMenu={handleViewMenu}
                          isLoadingMenu={menuMutation.isPending && menuRestaurantId === rid}
                        />
                      )
                    })}
                  </div>
                </div>
              )}

              {/* Menu Items Results */}
              {menuItems.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-sm font-bold text-gray-800">
                    Menu Items Matching &quot;{item.food_name}&quot;
                  </h3>
                  {menuItems.map((mi, idx) => (
                    <MenuItemCard key={(mi.itemId || mi.id || idx) as string} item={mi} />
                  ))}
                </div>
              )}

              {menuError && (
                <p className="text-xs text-orange-600 bg-orange-50 border border-orange-200 rounded-xl p-3">
                  {menuError}
                </p>
              )}

              {/* Disclaimer */}
              <div className="flex items-start gap-2 bg-gray-50 border border-gray-100 rounded-xl p-3 text-[11px] text-gray-500">
                <Info size={12} className="shrink-0 mt-0.5" />
                <span>
                  Restaurant data, ratings, prices, and availability are fetched in real time from
                  Swiggy. HealthMate AI does not verify or guarantee nutritional accuracy of
                  restaurant items. Calorie estimates on meal cards are AI-generated plan targets only.
                </span>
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
            </>
          )}
        </div>
      </div>
    </div>
  )
}
