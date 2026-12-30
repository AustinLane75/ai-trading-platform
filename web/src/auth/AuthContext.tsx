import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { api, refreshSession, tokens } from '../api/client'
import type { User } from '../api/client'
import { AuthContext } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  // On first load, try to resume a session from the sign-in cookie.
  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        if (await refreshSession()) {
          const me = await api.me()
          if (!cancelled) setUser(me)
        }
      } catch {
        tokens.clear()
      } finally {
        if (!cancelled) setLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    tokens.set(await api.login(email, password))
    setUser(await api.me())
  }, [])

  const register = useCallback(
    async (email: string, password: string) => {
      await api.register(email, password)
      await login(email, password)
    },
    [login],
  )

  const logout = useCallback(async () => {
    await api.logout().catch(() => undefined)
    tokens.clear()
    setUser(null)
  }, [])

  // After the account is deleted: the API has already cleared the cookie.
  const forget = useCallback(() => {
    tokens.clear()
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, register, logout, forget }),
    [user, loading, login, register, logout, forget],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
