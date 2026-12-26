/**
 * Zustand auth store – persists JWT token to localStorage.
 */
import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { UserRead } from '@/types'

interface AuthState {
  token: string | null
  user: UserRead | null
  setToken: (token: string) => void
  setUser: (user: UserRead) => void
  logout: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      user: null,
      setToken: (token) => set({ token }),
      setUser: (user) => set({ user }),
      logout: () => set({ token: null, user: null }),
    }),
    {
      name: 'healthmate-auth',
      partialize: (state) => ({ token: state.token, user: state.user }),
    },
  ),
)
