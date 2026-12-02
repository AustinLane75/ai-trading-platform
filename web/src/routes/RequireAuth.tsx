import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'

export function RequireAuth() {
  const { user, loading } = useAuth()
  if (loading)
    return <div className="grid h-full place-items-center text-sm text-ink-muted">Loading…</div>
  return user ? <Outlet /> : <Navigate to="/login" replace />
}
