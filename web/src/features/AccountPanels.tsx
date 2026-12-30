import { KeyRound, Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, tokens } from '../api/client'
import type { SecurityEvent } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { ErrorState, Loading } from '../components/ErrorState'
import { Panel, buttonClass, inputClass, primaryButtonClass } from '../components/Panel'
import { Table } from '../components/Table'
import { useApi } from '../hooks/useApi'

const MIN_PASSWORD = 12

const errorText = (err: unknown) => (err instanceof Error ? err.message : 'Something went wrong')

/** Plain-English names for the security log. */
const EVENT_LABEL: Record<string, string> = {
  register: 'Account created',
  login: 'Signed in',
  logout: 'Signed out',
  login_failed: 'Wrong password',
  locked: 'Locked after too many wrong passwords',
  login_blocked: 'Sign-in blocked while locked',
  password_changed: 'Password changed',
  password_change_failed: 'Password change failed',
  token_reuse: 'Old session reused; all sessions ended',
  delete_failed: 'Account deletion failed',
}

const WARN = new Set(['login_failed', 'locked', 'login_blocked', 'token_reuse', 'delete_failed'])

function device(userAgent: string | null): string {
  if (!userAgent) return 'Unknown'
  const browser = /Edg\//.test(userAgent)
    ? 'Edge'
    : /Chrome\//.test(userAgent)
      ? 'Chrome'
      : /Firefox\//.test(userAgent)
        ? 'Firefox'
        : /Safari\//.test(userAgent)
          ? 'Safari'
          : 'Other'
  const os = /iPhone|iPad/.test(userAgent)
    ? 'iOS'
    : /Android/.test(userAgent)
      ? 'Android'
      : /Mac OS X/.test(userAgent)
        ? 'Mac'
        : /Windows/.test(userAgent)
          ? 'Windows'
          : /Linux/.test(userAgent)
            ? 'Linux'
            : ''
  return os ? `${browser} on ${os}` : browser
}

function PasswordField({
  id,
  label,
  value,
  onChange,
  autoComplete,
}: {
  id: string
  label: string
  value: string
  onChange: (v: string) => void
  autoComplete: string
}) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-ink-muted">
        {label}
      </label>
      <input
        id={id}
        type="password"
        autoComplete={autoComplete}
        required
        className={`${inputClass} h-8 w-full`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  )
}

export function ChangePasswordPanel() {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null)

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setResult(null)
    if (next.length < MIN_PASSWORD)
      return setResult({
        ok: false,
        text: `New password must be at least ${MIN_PASSWORD} characters`,
      })
    if (next !== confirm) return setResult({ ok: false, text: 'The new passwords don’t match' })
    setBusy(true)
    try {
      tokens.set(await api.changePassword(current, next))
      setCurrent('')
      setNext('')
      setConfirm('')
      setResult({ ok: true, text: 'Password changed. Every other device has been signed out.' })
    } catch (err) {
      setResult({ ok: false, text: errorText(err) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel title="Change password" description="Changing it signs you out on every other device.">
      <form onSubmit={onSubmit} className="space-y-2.5" aria-label="Change password">
        <PasswordField
          id="pw-current"
          label="Current password"
          value={current}
          onChange={setCurrent}
          autoComplete="current-password"
        />
        <PasswordField
          id="pw-new"
          label={`New password (at least ${MIN_PASSWORD} characters)`}
          value={next}
          onChange={setNext}
          autoComplete="new-password"
        />
        <PasswordField
          id="pw-confirm"
          label="Type the new password again"
          value={confirm}
          onChange={setConfirm}
          autoComplete="new-password"
        />
        {result && (
          <p
            role={result.ok ? 'status' : 'alert'}
            className={result.ok ? 'text-gain' : 'text-loss'}
          >
            {result.text}
          </p>
        )}
        <button
          type="submit"
          disabled={busy}
          className={`${primaryButtonClass} inline-flex items-center gap-1.5`}
        >
          <KeyRound size={13} aria-hidden />
          {busy ? 'Saving…' : 'Change password'}
        </button>
      </form>
    </Panel>
  )
}

export function SignInActivityPanel() {
  const events = useApi(() => api.securityEvents())
  return (
    <Panel
      title="Sign-in activity"
      description="Recent sign-ins and security changes on your account. Anything you don’t recognize? Change your password."
      flush
    >
      {events.error ? (
        <ErrorState error={events.error} onRetry={events.reload} />
      ) : !events.data ? (
        <Loading />
      ) : (
        <Table<SecurityEvent>
          rows={events.data}
          rowKey={(e) => `${e.created_at}-${e.kind}`}
          empty="No activity yet."
          columns={[
            {
              header: 'What happened',
              cell: (e) => (
                <span className={WARN.has(e.kind) ? 'text-loss' : ''}>
                  {EVENT_LABEL[e.kind] ?? e.kind}
                </span>
              ),
            },
            { header: 'Device', cell: (e) => device(e.user_agent) },
            { header: 'Network address', cell: (e) => e.ip ?? 'Unknown' },
            {
              header: 'When',
              align: 'right',
              cell: (e) => new Date(e.created_at).toLocaleString(),
            },
          ]}
        />
      )}
    </Panel>
  )
}

export function DeleteAccountPanel() {
  const { forget } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [sure, setSure] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.deleteAccount(password)
      forget()
      navigate('/', { replace: true })
    } catch (err) {
      setError(errorText(err))
      setBusy(false)
    }
  }

  return (
    <Panel title="Delete account">
      <p className="text-ink-muted">
        Permanently deletes your account, strategies, backtests, decision log, briefings and sign-in
        history from this site. This can’t be undone.
      </p>
      <p className="mt-1.5 text-ink-muted">
        It doesn’t touch your Alpaca paper account: any open positions stay there. Use the kill
        switch above first if you want them sold.
      </p>
      {!open ? (
        <button
          type="button"
          className={`${buttonClass} mt-3 inline-flex items-center gap-1.5 text-loss`}
          onClick={() => setOpen(true)}
        >
          <Trash2 size={13} aria-hidden /> Delete my account…
        </button>
      ) : (
        <form onSubmit={onSubmit} className="mt-3 space-y-2.5" aria-label="Delete account">
          <PasswordField
            id="delete-password"
            label="Your password"
            value={password}
            onChange={setPassword}
            autoComplete="current-password"
          />
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} />I
            understand everything will be deleted for good
          </label>
          {error && (
            <p role="alert" className="text-loss">
              {error}
            </p>
          )}
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy || !sure || !password}
              className="h-7 border border-loss bg-loss px-3 font-medium text-on-fill hover:brightness-110 disabled:opacity-50"
            >
              {busy ? 'Deleting…' : 'Delete account forever'}
            </button>
            <button type="button" className={buttonClass} onClick={() => setOpen(false)}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </Panel>
  )
}
