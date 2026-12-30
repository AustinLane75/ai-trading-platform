import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { LandingPage } from './LandingPage'

export function RequireAuth() {
  const { user, loading } = useAuth()
  const { pathname } = useLocation()
  if (loading)
    return <div className="grid h-full place-items-center text-sm text-ink-muted">Loading…</div>
  if (user) return <Outlet />
  // Signed-out visitors to the home page see the public front page; anything else asks them to sign in.
  return pathname === '/' ? <LandingPage /> : <Navigate to="/login" replace />
}
