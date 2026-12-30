import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { PaperBadge } from '../components/PaperBadge'
import { BrandLockup, Logo } from '../components/Brand'
import { useTitle } from '../lib/useTitle'
import { inputClass, linkClass, primaryButtonClass } from '../components/Panel'

const MIN_PASSWORD = 12

/** Sign-in and create-account share one form. */
export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { user, login, register } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const isRegister = mode === 'register'
  useTitle(isRegister ? 'Create account' : 'Sign in')

  if (user) return <Navigate to="/" replace />

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (isRegister && password.length < MIN_PASSWORD) {
      setError(`Password must be at least ${MIN_PASSWORD} characters`)
      return
    }
    setSubmitting(true)
    try {
      await (isRegister ? register(email, password) : login(email, password))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-full flex-col">
      <header className="flex h-11 items-center gap-3 border-b border-line bg-panel-2 px-4">
        <Logo />
        <PaperBadge />
      </header>
      <main className="flex flex-1 flex-col items-center px-4 pt-[9vh]">
        <div className="mb-7">
          <BrandLockup />
        </div>
        <form onSubmit={onSubmit} className="w-full max-w-[360px] border border-line bg-panel">
          <h1 className="border-b border-line bg-panel-2 px-4 py-2.5 text-[15px] font-semibold">
            {isRegister ? 'Create your account' : 'Sign in'}
          </h1>
          <div className="space-y-3 p-4">
            <label className="block text-ink-muted">
              Email
              <input
                className={`${inputClass} mt-1 h-8 w-full`}
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </label>
            <label className="block text-ink-muted">
              Password
              <input
                className={`${inputClass} mt-1 h-8 w-full`}
                type="password"
                autoComplete={isRegister ? 'new-password' : 'current-password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </label>
            {error && (
              <p role="alert" className="text-loss">
                {error}
              </p>
            )}
            <button
              type="submit"
              disabled={submitting}
              className={`${primaryButtonClass} h-8 w-full`}
            >
              {submitting ? 'Please wait…' : isRegister ? 'Create account' : 'Sign in'}
            </button>
          </div>
          <p className="border-t border-line px-4 py-2.5 text-ink-muted">
            {isRegister ? 'Already have an account? ' : 'No account yet? '}
            <Link className={linkClass} to={isRegister ? '/login' : '/register'}>
              {isRegister ? 'Sign in' : 'Create one'}
            </Link>
          </p>
        </form>
      </main>
    </div>
  )
}
