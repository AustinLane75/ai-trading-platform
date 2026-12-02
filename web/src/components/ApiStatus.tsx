import { useEffect, useState } from 'react'
import { api } from '../api/client'

type Status = 'checking' | 'ok' | 'degraded' | 'offline'

const styles: Record<Status, { dot: string; label: string }> = {
  checking: { dot: 'bg-ink-muted', label: 'Checking API' },
  ok: { dot: 'bg-gain', label: 'API online' },
  degraded: { dot: 'bg-paper', label: 'Database unavailable' },
  offline: { dot: 'bg-loss', label: 'API offline' },
}

/** Small indicator that polls /health every 30 seconds. */
export function ApiStatus() {
  const [status, setStatus] = useState<Status>('checking')

  useEffect(() => {
    let active = true
    const check = () =>
      api
        .health()
        .then((h) => active && setStatus(h.status === 'ok' ? 'ok' : 'degraded'))
        .catch(() => active && setStatus('offline'))
    check()
    const timer = setInterval(check, 30_000)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  const { dot, label } = styles[status]
  return (
    <span className="inline-flex items-center gap-2 text-xs text-ink-muted" role="status">
      <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden />
      {label}
    </span>
  )
}
